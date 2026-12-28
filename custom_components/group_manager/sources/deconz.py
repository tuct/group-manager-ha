"""deCONZ groups: native Zigbee groups, shown, edited in Phoscon.

The deconz integration keeps its gateway in the config entry's runtime_data
(DeconzHub). Its api.groups hold each group's light ids. A group's entity
has the unique id "<bridge id>-<deconz id>" (deconz/light.py, DeconzGroup);
a member light's entity has the light's own unique id, as a light or, for
power plugs, as a switch.
"""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er

from ..const import MECHANISM_NATIVE, SOURCE_DECONZ
from ..model import Group, area_of, make_member
from . import WARNING_OTHER_MEMBERS, StaticSource

DECONZ_DOMAIN = "deconz"


@callback
def loaded_hubs(hass: HomeAssistant) -> list[Any]:
    """The hub (DeconzHub) of each gateway that is loaded."""
    if DECONZ_DOMAIN not in hass.config.components:
        return []
    return [
        hub
        for entry in hass.config_entries.async_entries(DECONZ_DOMAIN)
        if entry.state is ConfigEntryState.LOADED
        and (hub := getattr(entry, "runtime_data", None)) is not None
    ]


@callback
def group_entity(registry: er.EntityRegistry, hub: Any, group: Any) -> str | None:
    """The entity of a deCONZ group."""
    return registry.async_get_entity_id("light", DECONZ_DOMAIN, f"{hub.bridgeid}-{group.deconz_id}")


@callback
def light_entity(registry: er.EntityRegistry, light: Any) -> str | None:
    """The entity of a deCONZ light, or of a power plug."""
    return registry.async_get_entity_id(
        "light", DECONZ_DOMAIN, light.unique_id
    ) or registry.async_get_entity_id("switch", DECONZ_DOMAIN, light.unique_id)


class DeconzSource(StaticSource):
    """The groups of each deCONZ gateway."""

    name = SOURCE_DECONZ

    @callback
    def groups(self, hass: HomeAssistant) -> list[Group]:
        """One group per deCONZ group that has lights."""
        registry = er.async_get(hass)
        groups = []
        for hub in loaded_hubs(hass):
            lights = hub.api.lights.lights
            for group in hub.api.groups.values():
                if not group.lights:
                    continue
                entity_id = group_entity(registry, hub, group)
                members = []
                for light_id in group.lights:
                    if (light := lights.get(light_id)) is None:
                        continue
                    if member := light_entity(registry, light):
                        members.append(make_member(hass, member))
                groups.append(
                    Group(
                        id=f"{SOURCE_DECONZ}:{hub.bridgeid}:{group.resource_id}",
                        source=SOURCE_DECONZ,
                        name=group.name,
                        domain="light",
                        mechanism=MECHANISM_NATIVE,
                        entity_id=entity_id,
                        area_id=area_of(hass, registry.async_get(entity_id)) if entity_id else None,
                        edit_url=f"/config/integrations/integration/{DECONZ_DOMAIN}",
                        members=members,
                        warnings=[]
                        if len(members) == len(group.lights)
                        else [WARNING_OTHER_MEMBERS],
                    )
                )
        return groups
