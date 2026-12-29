"""Create, change and delete light and switch Group helpers, through the group integration's flows.

The same flows as Settings > Helpers > Group run here, so the helper is the
one Home Assistant makes itself:
* create: the config flow's menu step picks light or switch, the form takes
  name, entities, hide_members and all;
* change: the options flow's form takes entities, hide_members and all; a
  new name renames the config entry, which the group entity shows;
* delete: the config entry is removed (the group integration unhides the members).
Before that, the members are checked: all of the group's domain, all known,
and no group that holds the new group itself.
"""

from __future__ import annotations

import contextlib
from typing import Any

from homeassistant.config_entries import SOURCE_USER, ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.data_entry_flow import FlowResultType, UnknownFlow
from homeassistant.helpers import entity_registry as er
from homeassistant.util import slugify

from .const import GROUP_DOMAINS
from .sources.helper import GROUP_DOMAIN

ERR_INVALID = "invalid"
ERR_NOT_FOUND = "not_found"
ERR_FLOW = "flow_failed"


class HelperError(Exception):
    """A Group helper could not be made or changed; code is for the panel."""

    def __init__(self, code: str, message: str) -> None:
        """An error code (invalid, not_found, flow_failed) and what went wrong."""
        super().__init__(message)
        self.code = code


def id_name(name: str) -> str:
    """What the entity id of a new group comes from: light.group_kitchen, not light.kitchen.

    In an automation or a template, only the id shows that this is a group.
    """
    name = name.strip()
    return name if slugify(name).split("_", 1)[0] == "group" else f"Group {name}"


async def async_create(
    hass: HomeAssistant,
    *,
    domain: str,
    name: str,
    entities: list[str],
    hide_members: bool = False,
    all_on: bool = False,
) -> str:
    """Make a Group helper; its config entry id."""
    name = name.strip()
    if not name:
        raise HelperError(ERR_INVALID, "The group needs a name")
    _check_members(hass, domain, entities, own_entity=None)
    flow = hass.config_entries.flow
    result = await flow.async_init(GROUP_DOMAIN, context={"source": SOURCE_USER})
    try:
        if result["type"] is FlowResultType.MENU:
            result = await flow.async_configure(result["flow_id"], {"next_step_id": domain})
        result = await flow.async_configure(
            result["flow_id"],
            {
                "name": id_name(name),
                "entities": entities,
                "hide_members": hide_members,
                "all": all_on,
            },
        )
    except Exception as err:
        _abort(flow, result)
        raise HelperError(ERR_FLOW, f"The group flow failed: {err}") from err
    if result["type"] is not FlowResultType.CREATE_ENTRY:
        _abort(flow, result)
        raise HelperError(ERR_FLOW, f"The group flow did not make a group: {result.get('errors')}")
    entry = result["result"]
    if entry.title != name:
        # the entity has its id now; its name comes from the title
        hass.config_entries.async_update_entry(entry, title=name)
        await hass.config_entries.async_reload(entry.entry_id)
    return entry.entry_id


async def async_update(
    hass: HomeAssistant,
    entry_id: str,
    *,
    name: str | None = None,
    entities: list[str],
    hide_members: bool = False,
    all_on: bool = False,
) -> None:
    """Change a Group helper's members and options, and its name if one is given."""
    entry = _helper_entry(hass, entry_id)
    domain = entry.options["group_type"]
    own = next(
        (
            e.entity_id
            for e in er.async_entries_for_config_entry(er.async_get(hass), entry_id)
            if e.domain == domain
        ),
        None,
    )
    _check_members(hass, domain, entities, own_entity=own)
    if name is not None and not name.strip():
        raise HelperError(ERR_INVALID, "The group needs a name")
    options = hass.config_entries.options
    result = await options.async_init(entry_id)
    try:
        result = await options.async_configure(
            result["flow_id"],
            {"entities": entities, "hide_members": hide_members, "all": all_on},
        )
    except Exception as err:
        _abort(options, result)
        raise HelperError(ERR_FLOW, f"The group flow failed: {err}") from err
    if result["type"] is not FlowResultType.CREATE_ENTRY:
        _abort(options, result)
        raise HelperError(ERR_FLOW, f"The group flow did not save: {result.get('errors')}")
    if name is not None and name.strip() != entry.title:
        hass.config_entries.async_update_entry(entry, title=name.strip())
        # the group entity takes its name from the entry's title when it is set up
        await hass.config_entries.async_reload(entry_id)


async def async_delete(hass: HomeAssistant, entry_id: str) -> None:
    """Delete a Group helper."""
    _helper_entry(hass, entry_id)
    await hass.config_entries.async_remove(entry_id)


@callback
def _helper_entry(hass: HomeAssistant, entry_id: str) -> ConfigEntry:
    """A light or switch Group helper's config entry."""
    entry = hass.config_entries.async_get_entry(entry_id)
    if (
        entry is None
        or entry.domain != GROUP_DOMAIN
        or entry.options.get("group_type") not in GROUP_DOMAINS
    ):
        raise HelperError(ERR_NOT_FOUND, f"No light or switch Group helper {entry_id}")
    return entry


@callback
def _check_members(
    hass: HomeAssistant, domain: str, entities: list[str], *, own_entity: str | None
) -> None:
    """All members in the group's domain and known; the group not in itself, at any depth."""
    if domain not in GROUP_DOMAINS:
        raise HelperError(ERR_INVALID, f"A group is a light or a switch group, not {domain}")
    if not entities:
        raise HelperError(ERR_INVALID, "The group needs at least one member")
    if len(set(entities)) != len(entities):
        raise HelperError(ERR_INVALID, "A member is in the list twice")
    registry = er.async_get(hass)
    for entity_id in entities:
        if entity_id.split(".", 1)[0] != domain:
            raise HelperError(ERR_INVALID, f"{entity_id} is not a {domain}")
        if hass.states.get(entity_id) is None and registry.async_get(entity_id) is None:
            raise HelperError(ERR_INVALID, f"{entity_id} does not exist")
    if own_entity is not None and own_entity in _all_members(hass, entities):
        raise HelperError(ERR_INVALID, "A group cannot contain itself")


@callback
def _all_members(hass: HomeAssistant, entities: list[str]) -> set[str]:
    """The entities and, through any groups among them, their members, at any depth."""
    seen: set[str] = set()
    todo = list(entities)
    while todo:
        entity_id = todo.pop()
        if entity_id in seen:
            continue
        seen.add(entity_id)
        if (state := hass.states.get(entity_id)) is not None:
            members = state.attributes.get("entity_id")
            if isinstance(members, (list, tuple)):
                todo += [str(m) for m in members]
    return seen


def _abort(manager: Any, result: Any) -> None:
    """Close a flow that did not finish, so it does not stay in progress."""
    flow_id = result.get("flow_id") if isinstance(result, dict) else None
    if flow_id and result.get("type") not in (FlowResultType.CREATE_ENTRY, FlowResultType.ABORT):
        with contextlib.suppress(UnknownFlow):  # already gone
            manager.async_abort(flow_id)
