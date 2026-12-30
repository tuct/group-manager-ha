"""Matter groups from the Matter Binding Helper integration (HACS): shown, not edited.

Home Assistant has no Matter groups of its own yet. The Matter Binding
Helper (github.com/cedricziel/ha-matter-binding-helper) makes Matter groups
and shows each one as a light or switch entity, with the attributes
matter_group_id and entity_id (the members). Its entity forwards a command
to each member's entity, so the members switch one after another.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er

from ..const import GROUP_DOMAINS, MECHANISM_PER_MEMBER
from ..integration import Integration, register
from ..model import Group, area_of, make_member
from . import Parts, StaticSource

SOURCE_MATTER = "matter_helper"
MATTER_GROUP_ATTR = "matter_group_id"
# the helper's sidebar page
PANEL_PATH = "/matter-binding-helper-panel"


class MatterHelperSource(StaticSource):
    """The Matter Binding Helper's group entities."""

    name = SOURCE_MATTER

    @callback
    def groups(self, hass: HomeAssistant) -> list[Group]:
        """One group per entity with a matter_group_id attribute."""
        registry = er.async_get(hass)
        groups = []
        for domain in GROUP_DOMAINS:
            for state in hass.states.async_all(domain):
                if MATTER_GROUP_ATTR not in state.attributes:
                    continue
                members = state.attributes.get("entity_id") or []
                entry = registry.async_get(state.entity_id)
                groups.append(
                    Group(
                        id=f"{SOURCE_MATTER}:{state.entity_id}",
                        source=SOURCE_MATTER,
                        name=str(state.attributes.get("friendly_name", state.entity_id)),
                        domain=domain,
                        mechanism=MECHANISM_PER_MEMBER,
                        entity_id=state.entity_id,
                        area_id=area_of(hass, entry),
                        edit_url=PANEL_PATH,
                        members=[make_member(hass, str(eid)) for eid in members],
                    )
                )
        return groups


MATTER_HELPER = register(
    Integration(
        key=SOURCE_MATTER,
        label="Matter Binding Helper",
        where="Matter Binding Helper",
        group_attribute=MATTER_GROUP_ATTR,
    )
)


def make(hass: HomeAssistant, options: Mapping[str, Any]) -> Parts:
    """The Matter groups."""
    return Parts(sources=[MatterHelperSource()])
