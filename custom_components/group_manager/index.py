"""All groups from all sources, and when they change.

The index asks each source for its groups. A source that fails is logged and
reported as a warning; the other sources still count. Open panels follow a
change: entity or device registry updates, a group's members (the entity_id
attribute of a group entity), a config entry of the group or deconz
integrations, a source's own event (Zigbee2MQTT's MQTT topic), and the
Group helpers that Group Manager writes itself.

The snapshot also has the groups to suggest (suggestions.py). They follow the
automations and scripts; the index keeps the ones the user dismissed. It has
what controls each light and group (controls.py), the dashboards and Tessera
screens they are on (screens.py), the network of each Matter device
(networks.py), the scenes (scenes.py), and the switches that can be lights
(show_as.py). The index also runs the link that keeps hybrid groups together
(link.py).
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Sequence
import contextlib
from dataclasses import asdict
import logging
from typing import Any

from homeassistant.config_entries import SIGNAL_CONFIG_ENTRY_CHANGED, ConfigEntry, ConfigEntryChange
from homeassistant.const import EVENT_STATE_CHANGED, STATE_UNAVAILABLE
from homeassistant.core import CALLBACK_TYPE, Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.helpers.debounce import Debouncer
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.storage import Store

from .const import DOMAIN, GROUP_DOMAINS, REFRESH_DELAY
from .controls import Reader
from .follow import async_followers
from .group_usage import GroupUsage
from .health import Health
from .helpers_flow import ERR_NOT_FOUND, HelperError
from .integration import INTEGRATIONS, for_page
from .link import GroupLinks
from .model import Control, Group
from .networks import matter_networks
from .own_groups import OwnGroups
from .replacement import Replacements
from .scene_repair import SceneRepair
from .scenes import SceneInfo, SceneReader, async_scenes
from .screens import KIND_TESSERA, Screen, ScreenReader, TesseraReader
from .show_as import ShowAs
from .sources import Source
from .suggestions import async_on_screens, async_suggestions

_LOGGER = logging.getLogger(__name__)

# config entries whose changes change groups, or what controls them
# (and the ones of the integrations)
_WATCHED_ENTRY_DOMAINS = frozenset({DOMAIN, "group", "matter", "switch_as_x"})
# what the suggestions come from; a reload of scripts has no event, and the one of
# scenes can come before the new scenes, but the state goes, or is unavailable for a moment
_SUGGESTION_DOMAINS = frozenset({"automation", "script", "scene"})
_EVENT_AUTOMATION_RELOADED = "automation_reloaded"
_STORAGE_VERSION = 1


class GroupIndex:
    """The groups of every source, for the panel."""

    def __init__(
        self,
        hass: HomeAssistant,
        sources: list[Source],
        readers: Sequence[Reader] = (),
        screen_readers: Sequence[ScreenReader] = (),
        entry: ConfigEntry | None = None,
        *,
        scene_readers: Sequence[SceneReader] = (),
    ) -> None:
        """Ask the sources for groups, and the readers for what controls them and shows them."""
        self.hass = hass
        self.own = OwnGroups(hass, entry, lambda: self.groups()[0])
        self.sources = [*sources, self.own]
        self.readers = readers
        self.screen_readers = screen_readers
        self.scene_readers = scene_readers
        self.scene_repair = SceneRepair(hass, lambda: self.groups()[0])
        self.show_as = ShowAs(hass, self._tessera_screens, self._async_save_screen)
        self.group_usage = GroupUsage(
            hass,
            groups=lambda: self.groups()[0],
            controls=lambda: self.controls()[0],
            screens=self._tessera_screens,
            save_screen=self._async_save_screen,
        )
        self.links = GroupLinks(
            hass, groups=lambda: self.groups()[0], controls=lambda: self.controls()[0]
        )
        self.health = Health(
            hass,
            groups=lambda: self.groups()[0],
            controls=lambda: self.controls()[0],
            screens=self._tessera_screens,
        )
        self.replacements = Replacements(
            hass,
            health=self.health,
            own=self.own,
            links=self.links,
            groups=lambda: self.groups()[0],
            screens=self._tessera_screens,
            save_screen=self._async_save_screen,
        )
        self._dismissed: set[str] = set()
        self._store: Store[dict[str, list[str]]] = Store(
            hass, _STORAGE_VERSION, f"{DOMAIN}.dismissed"
        )
        self._listeners: list[Callable[[], None]] = []
        self._unsubs: list[CALLBACK_TYPE] = []
        self._debouncer = Debouncer(
            hass, _LOGGER, cooldown=REFRESH_DELAY, immediate=False, function=self._notify
        )

    @callback
    def groups(self) -> tuple[list[Group], list[dict[str, str]]]:
        """All groups, and the sources that failed."""
        groups: list[Group] = []
        errors: list[dict[str, str]] = []
        for source in self.sources:
            try:
                groups += source.groups(self.hass)
            except Exception as err:
                _LOGGER.exception("Group source %s failed", source.name)
                errors.append({"source": source.name, "error": str(err) or type(err).__name__})
        groups.sort(key=lambda g: (g.name.casefold(), g.id))
        return groups, errors

    @callback
    def controls(self) -> tuple[list[Control], list[dict[str, str]]]:
        """What controls the groups and lights, and the readers that failed."""
        controls: list[Control] = []
        errors: list[dict[str, str]] = []
        for reader in self.readers:
            try:
                controls += reader.controls(self.hass)
            except Exception as err:
                _LOGGER.exception("Could not read what controls the lights: %s", reader.name)
                errors.append({"source": reader.name, "error": str(err) or type(err).__name__})
        controls.sort(key=lambda c: (c.name.casefold(), c.id))
        return controls, errors

    @callback
    def snapshot(self) -> dict[str, Any]:
        """All groups, the groups to suggest, what controls them, and what failed."""
        groups, errors = self.groups()
        suggestions: list[dict[str, Any]] = []
        try:
            suggestions, known = async_followers(self.hass, groups, self._dismissed)
            suggestions += async_suggestions(self.hass, groups, self._dismissed, known)
            suggestions += async_on_screens(
                self.hass, groups, self._dismissed, self._tessera_screens(), suggestions
            )
        except Exception as err:
            _LOGGER.exception("Could not look for groups to suggest")
            errors.append({"source": "suggestions", "error": str(err) or type(err).__name__})
        controls, failed = self.controls()
        errors += failed
        screens: list[Screen] = []
        for screen_reader in self.screen_readers:
            try:
                screens += screen_reader.screens(self.hass)
            except Exception as err:
                # the reader logged it
                errors.append({"source": screen_reader.name, "error": str(err)})
        screens.sort(key=lambda s: (s.name.casefold(), s.id))
        show_as: dict[str, Any] = {"switches": [], "lights": []}
        try:
            show_as = self.show_as.snapshot(controls, groups, self._dismissed)
        except Exception as err:
            _LOGGER.exception("Could not look for switches that can be lights")
            errors.append({"source": "show_as", "error": str(err) or type(err).__name__})
        scenes: list[SceneInfo] = []
        try:
            scenes = async_scenes(self.hass, groups, self.scene_readers)
            can_undo = self.scene_repair.can_undo()
            for scene in scenes:
                scene.undo = scene.id in can_undo
        except Exception as err:
            _LOGGER.exception("Could not read the scenes")
            errors.append({"source": "scenes", "error": str(err) or type(err).__name__})
        return {
            "groups": [g.as_dict() for g in groups],
            "scenes": [asdict(s) for s in scenes],
            "links": self.links.snapshot(groups, controls),
            "suggestions": suggestions,
            "dismissed": sorted(self._dismissed),
            "controls": [asdict(c) for c in controls],
            "screens": [s.as_dict() for s in screens],
            "networks": matter_networks(self.hass),
            "show_as": show_as,
            "problems": self.health.problems,
            "integrations": for_page(),
            "errors": errors,
        }

    @callback
    def _tessera_screens(self) -> list[Screen]:
        """What is known about the Tessera screens; none if the app does not answer."""
        found: list[Screen] = []
        for reader in self.screen_readers:
            with contextlib.suppress(Exception):  # the snapshot tells about it
                found += [s for s in reader.screens(self.hass) if s.kind == KIND_TESSERA]
        return found

    async def _async_save_screen(
        self, user_id: str, entity_id: str, expected: list[Any], layout: dict[str, Any]
    ) -> None:
        for reader in self.screen_readers:
            if isinstance(reader, TesseraReader):
                await reader.async_save(self.hass, user_id, entity_id, expected, layout)
                return
        raise HelperError(ERR_NOT_FOUND, "The Tessera app does not run")

    async def async_refresh(self, user_id: str | None = None) -> None:
        """Ask what nothing tells about changes; the panels follow if there are any.

        user_id: the administrator who opened the page, if it is for a page.
        """
        await asyncio.gather(
            *(self._async_refresh_part(part) for part in (*self.sources, *self.readers)),
            *(self._async_refresh_screens(reader, user_id) for reader in self.screen_readers),
        )
        before = self.health.problems
        try:
            await self.health.async_lights()
        except Exception:
            _LOGGER.exception("Could not look for lights and switches with a problem")
        if self.health.problems != before and self._unsubs:  # not stopped in the meantime
            self.async_schedule()

    async def async_lights(self) -> dict[str, Any]:
        """The page Lights and switches."""
        before = self.health.problems
        lights = await self.health.async_lights()
        if self.health.problems != before:
            self.async_schedule()
        internal = {(u["kind"], u["key"]) for uses in self.health.internal.values() for u in uses}
        return {
            "lights": lights,
            "undo": self.replacements.snapshot(),
            # places that name an entity by an id that nobody can read
            "internal": len(internal),
            # other entities of devices that are replaced, which something still uses
            "rest": self.replacements.rest(),
        }

    async def _async_refresh_part(self, part: Source | Reader) -> None:
        if (refresh := getattr(part, "async_refresh", None)) and await refresh(self.hass):
            self.async_schedule()

    async def _async_refresh_screens(self, reader: ScreenReader, user_id: str | None) -> None:
        if await reader.async_refresh(self.hass, user_id):
            self.async_schedule()

    async def async_load(self) -> None:
        """Read which suggestions the user dismissed, and what the readers saved."""
        for reader in self.readers:
            if load := getattr(reader, "async_load", None):
                await load()
        await self.show_as.async_load()
        await self.group_usage.async_load()
        await self.links.async_load()
        await self.scene_repair.async_load()
        await self.health.async_load()
        await self.replacements.async_load()
        self._dismissed = set((await self._store.async_load() or {}).get("ids", []))

    async def async_dismiss(self, suggestion_id: str, dismissed: bool) -> None:
        """Dismiss a suggestion, or bring it back."""
        if dismissed:
            self._dismissed.add(suggestion_id)
        else:
            self._dismissed.discard(suggestion_id)
        await self._store.async_save({"ids": sorted(self._dismissed)})
        self._notify()

    async def async_change_group(self, entry_id: str) -> str:
        """Change a Group helper to an own group, or back; the new id on the page.

        What Group Manager knows about the group goes with it.
        """
        if self.own.has(entry_id):
            new, old_source, source = await self.own.async_to_helper(entry_id), "own", "helper"
        else:
            new, old_source, source = await self.own.async_from_helper(entry_id), "helper", "own"
        await self.links.async_move(entry_id, new)
        group_id = f"{source}:{new}"
        await self.group_usage.async_move(f"{old_source}:{entry_id}", group_id)
        return group_id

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
            bus.async_listen(
                EVENT_STATE_CHANGED, self.health.on_event, event_filter=self.health.changes
            ),
            bus.async_listen(_EVENT_AUTOMATION_RELOADED, self._on_event),
            async_dispatcher_connect(self.hass, SIGNAL_CONFIG_ENTRY_CHANGED, self._on_entry),
        ]
        for reader in self.screen_readers:
            if reader.event:
                self._unsubs.append(bus.async_listen(reader.event, self._on_layout(reader)))
        self._unsubs.append(self.links.async_stop)
        self.health.async_start()
        await self.replacements.async_resume()
        self.own.async_update()
        self.links.async_update()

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
        self.own.async_update()
        self.links.async_update()
        for listener in list(self._listeners):
            listener()

    def _on_layout(self, reader: ScreenReader) -> Callable[[Event], Awaitable[None]]:
        async def refresh(_event: Event) -> None:
            await self._async_refresh_screens(reader, None)

        return refresh

    @callback
    def _on_event(self, _event: Event) -> None:
        self.async_schedule()

    @callback
    def _on_state(self, _event: Event[EventStateChangedData]) -> None:
        self.async_schedule()

    @staticmethod
    @callback
    def _members_changed(data: EventStateChangedData) -> bool:
        """A group got other members, or an automation came or went, or was turned on or off."""
        domain = data["entity_id"].split(".", 1)[0]
        old, new = data["old_state"], data["new_state"]
        if domain in _SUGGESTION_DOMAINS:
            on_off = data["entity_id"].startswith("automation.")
            if old is None or new is None or (on_off and old.state != new.state):
                return True
            # one with an id stays, and is unavailable while it loads again
            return STATE_UNAVAILABLE in (old.state, new.state) and old.state != new.state
        if domain not in GROUP_DOMAINS:
            return False
        old_members = old.attributes.get("entity_id") if old else None
        new_members = new.attributes.get("entity_id") if new else None
        return old_members != new_members

    @callback
    def _on_entry(self, change: ConfigEntryChange, entry: ConfigEntry) -> None:
        others = {integration.domain for integration in INTEGRATIONS.values()}
        if entry.domain in _WATCHED_ENTRY_DOMAINS or entry.domain in others:
            self.async_schedule()
