"""Philips Hue rooms and zones: native Zigbee groups, shown, edited in the Hue app.

The hue integration makes one light for each room and zone of a bridge. Its
attributes have all that is necessary, so nothing here depends on the inside of
the integration: is_hue_group, entity_id (the lights) and lights (their names,
also of the ones with no entity).

An unavailable light has no attributes. The group then keeps the lights that it
had before, so a bridge that is away for a short time does not change the page.

A bridge of the first generation (square, API v1) does not tell the lights of a
group. Its groups are not shown.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er

from ..const import MECHANISM_NATIVE, PROTOCOL_ZIGBEE
from ..integration import Integration, register
from ..model import Group, area_of, make_member
from . import WARNING_OTHER_MEMBERS, Parts, StaticSource

HUE_DOMAIN = "hue"
SOURCE_HUE = "hue"
HUE_GROUP_ATTR = "is_hue_group"


class HueSource(StaticSource):
    """The rooms and zones of each Hue bridge."""

    name = SOURCE_HUE

    def __init__(self) -> None:
        """No group is known yet."""
        # by registry id: the name, the lights, and if all lights have an entity
        self._known: dict[str, tuple[str, list[str], bool]] = {}

    @callback
    def groups(self, hass: HomeAssistant) -> list[Group]:
        """One group per room or zone that has lights."""
        registry = er.async_get(hass)
        known: dict[str, tuple[str, list[str], bool]] = {}
        groups = []
        for state in hass.states.async_all("light"):
            entry = registry.async_get(state.entity_id)
            if entry is None or entry.platform != HUE_DOMAIN:
                continue
            attributes = state.attributes
            members = attributes.get("entity_id")
            if attributes.get(HUE_GROUP_ATTR) and isinstance(members, (list, tuple, set)):
                found = (
                    str(attributes.get("friendly_name", state.entity_id)),
                    sorted(members),
                    len(attributes.get("lights") or ()) <= len(members),
                )
            elif state.state == STATE_UNAVAILABLE and entry.id in self._known:
                found = self._known[entry.id]
            else:
                continue
            known[entry.id] = found
            name, lights, exact = found
            if not lights:
                continue
            groups.append(
                Group(
                    id=f"{SOURCE_HUE}:{entry.unique_id}",
                    source=SOURCE_HUE,
                    name=name,
                    domain="light",
                    mechanism=MECHANISM_NATIVE,
                    entity_id=state.entity_id,
                    area_id=area_of(hass, entry),
                    members=[make_member(hass, light) for light in lights],
                    warnings=[] if exact else [WARNING_OTHER_MEMBERS],
                )
            )
        self._known = known
        return groups


HUE = register(
    Integration(
        key=SOURCE_HUE,
        label="Philips Hue",
        where="the Hue app",
        domain=HUE_DOMAIN,
        platform=HUE_DOMAIN,
        protocol=PROTOCOL_ZIGBEE,
        native_groups=True,
        # the switches of a bridge turn its automations on and off; they are not devices
        group_domains=("light",),
        group_attribute=HUE_GROUP_ATTR,
        group_is_device=True,
    )
)


def make(hass: HomeAssistant, options: Mapping[str, Any]) -> Parts:
    """The rooms and zones."""
    return Parts(sources=[HueSource()])
