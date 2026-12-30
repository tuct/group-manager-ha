"""The lights of Group Manager's own groups (own_groups.py).

The state comes from core's light group. The commands do not: a native group gets one
command for all its lights, and a switch gets switch.turn_on.

The attribute entity_id lists each lamp, so Home Assistant shows them below the light.
Do not set `group` to core's GenericGroup: Home Assistant then sends the commands to the
lamps, and not to this light.
"""

from __future__ import annotations

import asyncio
from typing import Any

from homeassistant.components.group.light import FORWARDED_ATTRIBUTES, LightGroup
from homeassistant.components.light import ColorMode
from homeassistant.config_entries import ConfigEntry, ConfigSubentry
from homeassistant.const import ATTR_ENTITY_ID, SERVICE_TURN_OFF, SERVICE_TURN_ON
from homeassistant.core import CALLBACK_TYPE, Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.helpers import entity_registry as er, start
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.event import async_track_state_change_event

from .const import GROUP_DOMAINS
from .own_groups import Layout

# a group can call another group
PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Start the light of each group."""

    @callback
    def add(key: str, light: OwnLight) -> None:
        async_add_entities([light], config_subentry_id=key)

    entry.runtime_data.own.async_setup(add)


class OwnLight(LightGroup):
    """One light for all members of a group."""

    def __init__(self, subentry: ConfigSubentry, layout: Layout, entity_id: str | None) -> None:
        """entity_id: the one that a new group gets, if it is free."""
        super().__init__(
            subentry.subentry_id, subentry.title, list(layout.leaves), subentry.data.get("all")
        )
        if entity_id:
            self.entity_id = entity_id
        self.hidden: list[str] = list(subentry.data.get("hidden", []))
        self.started = asyncio.Event()
        self._layout = layout
        self._unfollow: CALLBACK_TYPE | None = None

    async def async_added_to_hass(self) -> None:
        """Follow the lights."""
        self._follow()
        self.async_on_remove(self._stop)
        self.async_on_remove(start.async_at_start(self.hass, self._update_at_start))
        self.started.set()

    @callback
    def async_change(self, subentry: ConfigSubentry, layout: Layout) -> None:
        """The group has another name, other options or other lights now."""
        mode = all if subentry.data.get("all") else any
        self.hidden = list(subentry.data.get("hidden", []))
        if (subentry.title, mode, layout) == (self._attr_name, self.mode, self._layout):
            return
        renamed = subentry.title != self._attr_name
        self._attr_name, self.mode, self._layout = subentry.title, mode, layout
        self._entity_ids = list(layout.leaves)
        self._attr_extra_state_attributes = {ATTR_ENTITY_ID: self._entity_ids}
        if not self.started.is_set():
            return
        if renamed:
            er.async_get(self.hass).async_update_entity(
                self.entity_id, original_name=subentry.title
            )
        self._follow()
        self.async_defer_or_update_ha_state()

    @callback
    def _follow(self) -> None:
        self._stop()
        self._unfollow = async_track_state_change_event(
            self.hass, self._entity_ids, self._on_member
        )

    @callback
    def _stop(self) -> None:
        if self._unfollow:
            self._unfollow()
            self._unfollow = None

    @callback
    def _on_member(self, event: Event[EventStateChangedData]) -> None:
        self.async_set_context(event.context)
        self.async_defer_or_update_ha_state()

    @callback
    def async_update_group_state(self) -> None:
        """As core's light group; a switch that is on has no color mode."""
        super().async_update_group_state()
        if self._attr_is_on and self._attr_color_mode == ColorMode.UNKNOWN:
            self._attr_color_mode = sorted(self._attr_supported_color_modes)[0]

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn on all members."""
        await self._send(
            SERVICE_TURN_ON, {k: v for k, v in kwargs.items() if k in FORWARDED_ATTRIBUTES}
        )

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn off all members."""
        await self._send(SERVICE_TURN_OFF, {k: v for k, v in kwargs.items() if k == "transition"})

    async def _send(self, service: str, data: dict[str, Any]) -> None:
        """One command for each part, all at the same time."""
        targets = self._layout.targets(self.hass)
        calls = []
        for domain in GROUP_DOMAINS:
            if entity_ids := [t for t in targets if t.startswith(f"{domain}.")]:
                more = data if domain == "light" else {}
                calls.append(
                    self.hass.services.async_call(
                        domain,
                        service,
                        {ATTR_ENTITY_ID: entity_ids, **more},
                        blocking=True,
                        context=self._context,
                    )
                )
        # a member that fails does not stop the others
        results = await asyncio.gather(*calls, return_exceptions=True)
        for result in results:
            if isinstance(result, BaseException):
                raise result
