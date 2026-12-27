"""Group helpers (Settings > Devices & services > Helpers > Group): the editable ones.

A light or switch Group helper is a config entry of the group integration;
its options hold the group type, the members, hide_members and all.
"""

from __future__ import annotations

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er

from ..const import GROUP_DOMAINS, MECHANISM_PER_MEMBER, SOURCE_HELPER
from ..model import Group, area_of, make_member
from . import StaticSource

GROUP_DOMAIN = "group"


class HelperSource(StaticSource):
    """The light and switch Group helpers."""

    name = SOURCE_HELPER

    @callback
    def groups(self, hass: HomeAssistant) -> list[Group]:
        """One group per light or switch Group helper."""
        registry = er.async_get(hass)
        groups = []
        for entry in hass.config_entries.async_entries(GROUP_DOMAIN):
            domain = entry.options.get("group_type")
            if domain not in GROUP_DOMAINS:
                continue
            entities = [
                e
                for e in er.async_entries_for_config_entry(registry, entry.entry_id)
                if e.domain == domain
            ]
            entity = entities[0] if entities else None
            members = [
                make_member(hass, eid)
                for member in entry.options.get("entities", [])
                if (eid := er.async_resolve_entity_id(registry, member))
            ]
            groups.append(
                Group(
                    id=f"{SOURCE_HELPER}:{entry.entry_id}",
                    source=SOURCE_HELPER,
                    name=entry.title,
                    domain=domain,
                    mechanism=MECHANISM_PER_MEMBER,
                    entity_id=entity.entity_id if entity else None,
                    area_id=area_of(hass, entity),
                    editable=True,
                    entry_id=entry.entry_id,
                    options={
                        "hide_members": bool(entry.options.get("hide_members", False)),
                        "all": bool(entry.options.get("all", False)),
                    },
                    members=members,
                )
            )
        return groups


@callback
def helper_entity_ids(hass: HomeAssistant) -> set[str]:
    """The entity ids of all Group helpers (any type), so other sources skip them."""
    registry = er.async_get(hass)
    return {
        e.entity_id
        for entry in hass.config_entries.async_entries(GROUP_DOMAIN)
        for e in er.async_entries_for_config_entry(registry, entry.entry_id)
    }
