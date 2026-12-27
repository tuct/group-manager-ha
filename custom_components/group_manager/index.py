"""All groups from all sources, and when they change.

The index asks each source for its groups. A source that fails is logged and
reported as a warning; the other sources still count. Open panels follow a
change: entity or device registry updates, a group's members (the entity_id
attribute of a group entity), a config entry of the group or deconz
integrations, a source's own event (Zigbee2MQTT's MQTT topic), and the
Group helpers that Group Manager writes itself.
"""

from __future__ import annotations

from collections.abc import Callable
import logging
from typing import Any

from homeassistant.config_entries import SIGNAL_CONFIG_ENTRY_CHANGED, ConfigEntry, ConfigEntryChange
from homeassistant.const import EVENT_STATE_CHANGED
from homeassistant.core import CALLBACK_TYPE, Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.helpers.debounce import Debouncer
from homeassistant.helpers.dispatcher import async_dispatcher_connect

from .const import GROUP_DOMAINS, REFRESH_DELAY
from .model import Group
from .sources import Source

_LOGGER = logging.getLogger(__name__)

# config entries whose changes change groups
_WATCHED_ENTRY_DOMAINS = frozenset({"group", "deconz", "zha", "mqtt"})


class GroupIndex:
    """The groups of every source, for the panel."""

    def __init__(self, hass: HomeAssistant, sources: list[Source]) -> None:
        """Ask these sources."""
        self.hass = hass
        self.sources = sources
        self._listeners: list[Callable[[], None]] = []
        self._unsubs: list[CALLBACK_TYPE] = []
        self._debouncer = Debouncer(
            hass, _LOGGER, cooldown=REFRESH_DELAY, immediate=False, function=self._notify
        )

    @callback
    def snapshot(self) -> dict[str, Any]:
        """All groups, sorted by name, and the sources that failed."""
        groups: list[Group] = []
        errors: list[dict[str, str]] = []
        for source in self.sources:
            try:
                groups += source.groups(self.hass)
            except Exception as err:
                _LOGGER.exception("Group source %s failed", source.name)
                errors.append({"source": source.name, "error": str(err) or type(err).__name__})
        groups.sort(key=lambda g: (g.name.casefold(), g.id))
        return {"groups": [g.as_dict() for g in groups], "errors": errors}

    async def async_start(self) -> None:
        """Follow the sources and the registries."""
        for source in self.sources:
            try:
                if (unsub := await source.async_start(self.hass, self.async_schedule)) is not None:
                    self._unsubs.append(unsub)
            except Exception:
                _LOGGER.exception("Group source %s could not start", source.name)
        bus = self.hass.bus
        self._unsubs += [
            bus.async_listen(er.EVENT_ENTITY_REGISTRY_UPDATED, self._on_event),
            bus.async_listen(dr.EVENT_DEVICE_REGISTRY_UPDATED, self._on_event),
            bus.async_listen(
                EVENT_STATE_CHANGED, self._on_state, event_filter=self._members_changed
            ),
            async_dispatcher_connect(self.hass, SIGNAL_CONFIG_ENTRY_CHANGED, self._on_entry),
        ]

    @callback
    def async_stop(self) -> None:
        """Stop following."""
        while self._unsubs:
            self._unsubs.pop()()
        self._debouncer.async_cancel()

    @callback
    def async_add_listener(self, listener: Callable[[], None]) -> CALLBACK_TYPE:
        """Call listener after a change; returns the function that stops it."""
        self._listeners.append(listener)

        @callback
        def remove() -> None:
            self._listeners.remove(listener)

        return remove

    @callback
    def async_schedule(self) -> None:
        """Something changed: tell the listeners, once per burst."""
        self._debouncer.async_schedule_call()

    @callback
    def _notify(self) -> None:
        for listener in list(self._listeners):
            listener()

    @callback
    def _on_event(self, _event: Event) -> None:
        self.async_schedule()

    @callback
    def _on_state(self, _event: Event[EventStateChangedData]) -> None:
        self.async_schedule()

    @staticmethod
    @callback
    def _members_changed(data: EventStateChangedData) -> bool:
        """A group entity came, went, or got other members (its entity_id attribute)."""
        entity_id = data["entity_id"]
        if entity_id.split(".", 1)[0] not in GROUP_DOMAINS:
            return False
        old, new = data["old_state"], data["new_state"]
        old_members = old.attributes.get("entity_id") if old else None
        new_members = new.attributes.get("entity_id") if new else None
        return old_members != new_members

    @callback
    def _on_entry(self, change: ConfigEntryChange, entry: ConfigEntry) -> None:
        if entry.domain in _WATCHED_ENTRY_DOMAINS:
            self.async_schedule()
