"""Light and switch groups from configuration.yaml (platform: group): shown, not edited.

They have no config entry. Their state lists the members in its entity_id
attribute. Groups that other sources show (Group helpers, Matter Binding
Helper groups, which also list an entity_id attribute) are left out here.
"""

from __future__ import annotations

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er

from ..const import GROUP_DOMAINS, MECHANISM_PER_MEMBER, SOURCE_YAML
from ..model import Group, area_of, make_member
from . import StaticSource
from .helper import helper_entity_ids
from .matter_helper import MATTER_GROUP_ATTR

# attributes that mark another integration's group entity
_OTHER_GROUP_ATTRS = (MATTER_GROUP_ATTR, "is_deconz_group", "is_hue_group")


class YamlGroupSource(StaticSource):
    """Light and switch groups defined in YAML."""

    name = SOURCE_YAML

    @callback
    def groups(self, hass: HomeAssistant) -> list[Group]:
        """One group per YAML light or switch group."""
        registry = er.async_get(hass)
        helpers = helper_entity_ids(hass)
        groups = []
        for domain in GROUP_DOMAINS:
            for state in hass.states.async_all(domain):
                members = state.attributes.get("entity_id")
                if not isinstance(members, (list, tuple)) or state.entity_id in helpers:
                    continue
                if any(attr in state.attributes for attr in _OTHER_GROUP_ATTRS):
                    continue
                entry = registry.async_get(state.entity_id)
                if entry is not None and (entry.platform != "group" or entry.config_entry_id):
                    continue
                groups.append(
                    Group(
                        id=f"{SOURCE_YAML}:{state.entity_id}",
                        source=SOURCE_YAML,
                        name=str(state.attributes.get("friendly_name", state.entity_id)),
                        domain=domain,
                        mechanism=MECHANISM_PER_MEMBER,
                        entity_id=state.entity_id,
                        area_id=area_of(hass, entry),
                        members=[make_member(hass, str(eid)) for eid in members],
                    )
                )
        return groups
