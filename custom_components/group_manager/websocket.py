"""WebSocket commands of the sidebar panel (admins only).

* group_manager/groups: subscribe; all groups, suggestions, controls and failed sources
  now, and again after every change (index.py).
* group_manager/helper/create | update | delete: make, change and delete groups. A new light
  group is Group Manager's own (own_groups.py), a switch group is a Group helper
  (helpers_flow.py).
* group_manager/helper/change: a light Group helper to an own group, or back.
* group_manager/suggestion/dismiss: dismiss a suggested group, or bring it back.
* group_manager/show_as/preview | start | finish: show switches as lights, and use the
  lights in their place. With the record of an earlier change: the way back.
* group_manager/show_as/remote: change a binding of a BILRESA remote (show_as.py).
* group_manager/tiles: save the tiles of a Tessera screen, for one of the two (screens.py).
* group_manager/lights: all lights and switches with their uses, and the dead ones (health.py).
* group_manager/lights/keep: an unavailable one is still there: do not ask about it.
* group_manager/lights/change: replace one, swap two or remove dead ones (replacement.py).
* group_manager/link/set: keep a hybrid group together, or stop it (link.py).
* group_manager/zha/read_bindings: ask a ZHA remote what it controls (controls.py).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import probatio

from homeassistant.components import websocket_api
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import (
    area_registry as ar,
    config_validation as cv,
    entity_registry as er,
)

from . import helpers_flow
from .const import DOMAIN, GROUP_DOMAINS, SOURCE_HELPER, SOURCE_OWN
from .replacement import ID, PLACES, READABLE, REMOVE, REPLACE, SWAP, Replacements
from .sources.zha import ReadError, ZhaReader

if TYPE_CHECKING:
    from .index import GroupIndex

ERR_NOT_LOADED = "not_loaded"

# only the uses of one member of the group, without the automations that the group replaces
_PART = {
    probatio.Optional("part"): cv.entity_id,
    probatio.Optional("skip", default=list): [cv.entity_id],
    # the other way: this member in place of the group
    probatio.Optional("to"): cv.entity_id,
    # lights that the group gets: also their cards and tiles
    probatio.Optional("add", default=list): [cv.entity_id],
}


@callback
def async_register(hass: HomeAssistant) -> None:
    """Register the commands (once per Home Assistant run)."""
    websocket_api.async_register_command(hass, ws_groups)
    websocket_api.async_register_command(hass, ws_helper_create)
    websocket_api.async_register_command(hass, ws_helper_update)
    websocket_api.async_register_command(hass, ws_helper_delete)
    websocket_api.async_register_command(hass, ws_helper_change)
    websocket_api.async_register_command(hass, ws_suggestion_dismiss)
    websocket_api.async_register_command(hass, ws_use_group_preview)
    websocket_api.async_register_command(hass, ws_use_group_start)
    websocket_api.async_register_command(hass, ws_use_group_remote)
    websocket_api.async_register_command(hass, ws_tiles)
    websocket_api.async_register_command(hass, ws_show_as_preview)
    websocket_api.async_register_command(hass, ws_show_as_start)
    websocket_api.async_register_command(hass, ws_show_as_finish)
    websocket_api.async_register_command(hass, ws_show_as_remote)
    websocket_api.async_register_command(hass, ws_scene)
    websocket_api.async_register_command(hass, ws_lights)
    websocket_api.async_register_command(hass, ws_lights_keep)
    websocket_api.async_register_command(hass, ws_lights_change)
    websocket_api.async_register_command(hass, ws_link_set)
    websocket_api.async_register_command(hass, ws_zha_read_bindings)


@callback
def _index(hass: HomeAssistant) -> GroupIndex | None:
    """The loaded entry's group index."""
    for entry in hass.config_entries.async_entries(DOMAIN):
        if entry.state is ConfigEntryState.LOADED:
            return getattr(entry, "runtime_data", None)
    return None


@websocket_api.require_admin
@websocket_api.websocket_command({probatio.Required("type"): "group_manager/groups"})
@callback
def ws_groups(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Send the groups now and after each change."""
    if (index := _index(hass)) is None:
        connection.send_error(msg["id"], ERR_NOT_LOADED, "Group Manager is not set up")
        return

    @callback
    def send() -> None:
        connection.send_event(msg["id"], index.snapshot())

    connection.subscriptions[msg["id"]] = index.async_add_listener(send)
    connection.send_result(msg["id"])
    send()
    # deCONZ does not tell when its rules change: read them for each panel that opens
    hass.async_create_background_task(
        index.async_refresh(connection.user.id), "group_manager_refresh"
    )


_MEMBERS = probatio.All(cv.ensure_list, [cv.entity_id])


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        probatio.Required("type"): "group_manager/helper/create",
        probatio.Required("domain"): probatio.In(GROUP_DOMAINS),
        probatio.Required("name"): str,
        probatio.Required("entities"): _MEMBERS,
        probatio.Optional("hide_members", default=False): bool,
        probatio.Optional("all", default=False): bool,
        probatio.Optional("area_id"): str,
    }
)
@websocket_api.async_response
async def ws_helper_create(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Make a group: an own one for lights, a Group helper for switches."""
    index = _index(hass)
    own = msg["domain"] == "light"
    if own and index is None:
        connection.send_error(msg["id"], ERR_NOT_LOADED, "Group Manager is not set up")
        return
    area = msg.get("area_id")
    if area and ar.async_get(hass).async_get_area(area) is None:
        connection.send_error(msg["id"], websocket_api.ERR_NOT_FOUND, "This area does not exist")
        return
    group = {k: msg[k] for k in ("name", "entities", "hide_members")} | {"all_on": msg["all"]}
    try:
        if own:
            entry_id = await index.own.async_create(**group)
        else:
            entry_id = await helpers_flow.async_create(hass, domain=msg["domain"], **group)
    except helpers_flow.HelperError as err:
        connection.send_error(msg["id"], err.code, str(err))
        return
    registry = er.async_get(hass)
    if area:
        if own:
            entity_ids = [registry.async_get_entity_id("light", DOMAIN, entry_id)]
        else:
            entries = er.async_entries_for_config_entry(registry, entry_id)
            entity_ids = [e.entity_id for e in entries]
        for entity_id in filter(None, entity_ids):
            registry.async_update_entity(entity_id, area_id=area)
    group_id = f"{SOURCE_OWN if own else SOURCE_HELPER}:{entry_id}"
    _refresh(hass)
    connection.send_result(msg["id"], {"entry_id": entry_id, "id": group_id})


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        probatio.Required("type"): "group_manager/helper/update",
        probatio.Required("entry_id"): str,
        probatio.Optional("name"): str,
        probatio.Required("entities"): _MEMBERS,
        probatio.Optional("hide_members", default=False): bool,
        probatio.Optional("all", default=False): bool,
    }
)
@websocket_api.async_response
async def ws_helper_update(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Change a group."""
    index, entry_id = _index(hass), msg["entry_id"]
    group = {k: msg[k] for k in ("entities", "hide_members")}
    group |= {"name": msg.get("name"), "all_on": msg["all"]}
    try:
        if index is not None and index.own.has(entry_id):
            await index.own.async_update_group(entry_id, **group)
        else:
            await helpers_flow.async_update(hass, entry_id, **group)
    except helpers_flow.HelperError as err:
        connection.send_error(msg["id"], err.code, str(err))
        return
    _refresh(hass)
    connection.send_result(msg["id"])


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        probatio.Required("type"): "group_manager/helper/delete",
        probatio.Required("entry_id"): str,
    }
)
@websocket_api.async_response
async def ws_helper_delete(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Delete a group."""
    index, entry_id = _index(hass), msg["entry_id"]
    try:
        if index is not None and index.own.has(entry_id):
            await index.own.async_delete(entry_id)
        else:
            await helpers_flow.async_delete(hass, entry_id)
    except helpers_flow.HelperError as err:
        connection.send_error(msg["id"], err.code, str(err))
        return
    _refresh(hass)
    connection.send_result(msg["id"])


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        probatio.Required("type"): "group_manager/helper/change",
        probatio.Required("entry_id"): str,
    }
)
@websocket_api.async_response
async def ws_helper_change(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Change a light Group helper to an own group, or back. Its entity stays the same."""
    if (index := _index(hass)) is None:
        connection.send_error(msg["id"], ERR_NOT_LOADED, "Group Manager is not set up")
        return
    try:
        group_id = await index.async_change_group(msg["entry_id"])
    except helpers_flow.HelperError as err:
        connection.send_error(msg["id"], err.code, str(err))
        return
    index.async_schedule()
    connection.send_result(msg["id"], {"entry_id": group_id.split(":", 1)[1], "id": group_id})


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        probatio.Required("type"): "group_manager/suggestion/dismiss",
        probatio.Required("suggestion_id"): str,
        probatio.Required("dismissed"): bool,
    }
)
@websocket_api.async_response
async def ws_suggestion_dismiss(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Dismiss a suggestion, or bring it back."""
    if (index := _index(hass)) is None:
        connection.send_error(msg["id"], ERR_NOT_LOADED, "Group Manager is not set up")
        return
    await index.async_dismiss(msg["suggestion_id"], msg["dismissed"])
    connection.send_result(msg["id"])


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        probatio.Required("type"): "group_manager/link/set",
        probatio.Required("group"): str,
        probatio.Required("enabled"): bool,
        probatio.Optional("leaders"): [cv.entity_id],
    }
)
@websocket_api.async_response
async def ws_link_set(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Keep a hybrid group together when a remote controls a part of it, or stop it."""
    if (index := _index(hass)) is None:
        connection.send_error(msg["id"], ERR_NOT_LOADED, "Group Manager is not set up")
        return
    try:
        await index.links.async_set(msg["group"], msg["enabled"], msg.get("leaders"))
    except helpers_flow.HelperError as err:
        connection.send_error(msg["id"], err.code, str(err))
        return
    index.async_schedule()
    connection.send_result(msg["id"])


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        probatio.Required("type"): "group_manager/zha/read_bindings",
        probatio.Required("device_id"): str,
    }
)
@websocket_api.async_response
async def ws_zha_read_bindings(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Ask a ZHA remote for its bindings; it must be awake."""
    index = _index(hass)
    reader = next((r for r in index.readers if isinstance(r, ZhaReader)), None) if index else None
    if reader is None:
        connection.send_error(msg["id"], ERR_NOT_LOADED, "Group Manager is not set up")
        return
    try:
        count = await reader.async_read(hass, msg["device_id"])
    except ReadError as err:
        connection.send_error(msg["id"], err.code, str(err))
        return
    index.async_schedule()
    connection.send_result(msg["id"], {"targets": count})


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        probatio.Required("type"): "group_manager/use_group/preview",
        # empty with a part and a name: the group does not exist yet
        probatio.Required("group"): str,
        probatio.Optional("selected"): [str],
        probatio.Optional("name", default=""): str,
        probatio.Optional("domain"): probatio.In(GROUP_DOMAINS),
        **_PART,
    }
)
@websocket_api.async_response
async def ws_use_group_preview(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Each place that uses the members of a group, and what changes there. Changes nothing."""
    await _use_group(hass, connection, msg, "preview")


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        probatio.Required("type"): "group_manager/use_group/start",
        probatio.Required("group"): str,
        probatio.Required("selected"): [str],
        **_PART,
    }
)
@websocket_api.async_response
async def ws_use_group_start(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Remember the places as they are now; the panel saves what comes back."""
    await _use_group(hass, connection, msg, "start")


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        probatio.Required("type"): "group_manager/use_group/remote",
        probatio.Required("group"): str,
        probatio.Required("subentry_id"): str,
        probatio.Optional("back", default=False): bool,
    }
)
@websocket_api.async_response
async def ws_use_group_remote(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Change the binding of a BILRESA remote to what the start gave, or back."""
    await _use_group(hass, connection, msg, "remote")


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        probatio.Required("type"): "group_manager/scene",
        # preview changes nothing. start and revert give what the panel must save
        probatio.Required("step"): probatio.In(("preview", "start", "revert")),
        probatio.Required("scene"): cv.entity_id,
        # by entity in the scene: the one in its place; empty: none
        probatio.Optional("choices", default={}): {str: str},
        probatio.Optional("split", default=[]): [str],  # groups, to set each lamp separately
    }
)
@websocket_api.async_response
async def ws_scene(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Repair a scene, or go back."""
    if (index := _index(hass)) is None:
        connection.send_error(msg["id"], ERR_NOT_LOADED, "Group Manager is not set up")
        return
    change, scene = index.scene_repair, msg["scene"]
    try:
        if msg["step"] == "revert":
            result = await change.async_revert(scene)
        elif msg["step"] == "start":
            result = await change.async_start(scene, msg["choices"], msg["split"])
        else:
            result = await change.async_preview(scene, msg["choices"], msg["split"])
    except helpers_flow.HelperError as err:
        connection.send_error(msg["id"], err.code, str(err))
        return
    connection.send_result(msg["id"], result)


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        probatio.Required("type"): "group_manager/tiles",
        probatio.Exclusive("group", "for"): str,
        probatio.Exclusive("record", "for"): str,
        probatio.Exclusive("change", "for"): str,
        probatio.Required("screen"): cv.entity_id,
        probatio.Optional("back", default=False): bool,
    }
)
@websocket_api.async_response
async def ws_tiles(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Save the tiles of a Tessera screen as a start of use_group or show_as gave them, or back."""
    if (index := _index(hass)) is None:
        connection.send_error(msg["id"], ERR_NOT_LOADED, "Group Manager is not set up")
        return
    change = index.show_as if "record" in msg else index.group_usage
    if "change" in msg:
        change = index.replacements
    key = msg.get("change") or msg.get("record") or msg.get("group", "")
    try:
        await change.async_tiles(key, msg["screen"], connection.user.id, back=msg["back"])
    except helpers_flow.HelperError as err:
        connection.send_error(msg["id"], err.code, str(err))
        return
    index.async_schedule()
    connection.send_result(msg["id"])


@websocket_api.require_admin
@websocket_api.websocket_command({probatio.Required("type"): "group_manager/lights"})
@websocket_api.async_response
async def ws_lights(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """All lights and switches."""
    if (index := _index(hass)) is None:
        connection.send_error(msg["id"], ERR_NOT_LOADED, "Group Manager is not set up")
        return
    connection.send_result(msg["id"], await index.async_lights())


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        probatio.Required("type"): "group_manager/lights/keep",
        probatio.Required("entities"): _MEMBERS,
        probatio.Required("keep"): bool,
    }
)
@websocket_api.async_response
async def ws_lights_keep(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """They are still there."""
    if (index := _index(hass)) is None:
        connection.send_error(msg["id"], ERR_NOT_LOADED, "Group Manager is not set up")
        return
    await index.health.async_keep(msg["entities"], msg["keep"])
    connection.send_result(msg["id"], await index.async_lights())


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        probatio.Required("type"): "group_manager/lights/change",
        # preview changes nothing. start and revert give what the panel must save; then finish
        probatio.Required("step"): probatio.In(
            ("preview", "start", "remote", "revert_preview", "revert", "forget")
        ),
        probatio.Optional("kind"): probatio.In((REPLACE, SWAP, REMOVE, READABLE)),
        probatio.Optional("entities", default=list): _MEMBERS,  # the old one and the new one
        probatio.Optional("how"): probatio.In((PLACES, ID)),
        probatio.Optional("take"): [str],
        probatio.Optional("parts"): {str: str},  # other entities of the device, and the new ones
        probatio.Optional("skip", default=list): [str],
        probatio.Optional("record", default=""): str,
        probatio.Optional("subentry_id", default=""): str,
        probatio.Optional("back", default=False): bool,
    }
)
@websocket_api.async_response
async def ws_lights_change(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Replace, swap or remove lights and switches, or go back."""
    if (index := _index(hass)) is None:
        connection.send_error(msg["id"], ERR_NOT_LOADED, "Group Manager is not set up")
        return
    try:
        result = await _lights_change(index.replacements, msg)
    except helpers_flow.HelperError as err:
        connection.send_error(msg["id"], err.code, str(err))
        return
    if not msg["step"].endswith("preview"):
        index.async_schedule()
    connection.send_result(msg["id"], result)


async def _lights_change(change: Replacements, msg: dict[str, Any]) -> Any:
    step, kind, entities, record = msg["step"], msg.get("kind"), msg["entities"], msg["record"]
    if step == "remote":
        return await change.async_remote(record, msg["subentry_id"], back=msg["back"])
    if step == "revert_preview":
        return await change.async_revert_preview(record)
    if step == "revert":
        return await change.async_revert(record)
    if step == "forget":
        return await change.async_forget(record)
    if kind == READABLE:
        if step == "preview":
            return await change.async_readable_preview()
        return await change.async_readable(msg["skip"])
    if kind == REMOVE and entities:
        act = change.async_remove_preview if step == "preview" else change.async_remove
        return await act(entities)
    if len(entities) != 2:
        raise helpers_flow.HelperError(helpers_flow.ERR_INVALID, "Select two lights or switches")
    if kind == SWAP:
        act = change.async_swap_preview if step == "preview" else change.async_swap
        return await act(*entities)
    if step == "preview":
        return await change.async_preview(
            *entities, msg.get("how"), msg.get("take"), parts=msg.get("parts")
        )
    return await change.async_start(
        *entities,
        msg.get("how") or PLACES,
        msg.get("take") or [],
        msg["skip"],
        parts=msg.get("parts"),
    )


async def _use_group(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any], step: str
) -> None:
    if (index := _index(hass)) is None:
        connection.send_error(msg["id"], ERR_NOT_LOADED, "Group Manager is not set up")
        return
    usage, result = index.group_usage, None
    try:
        if step == "preview":
            result = await usage.async_preview(
                msg["group"],
                msg.get("selected"),
                part=msg.get("part"),
                name=msg["name"],
                domain=msg.get("domain"),
                skip=msg["skip"],
                to=msg.get("to"),
                add=msg["add"],
            )
        elif step == "start":
            result = await usage.async_start(
                msg["group"],
                msg["selected"],
                part=msg.get("part"),
                skip=msg["skip"],
                to=msg.get("to"),
                add=msg["add"],
            )
        else:
            await usage.async_remote(msg["group"], msg["subentry_id"], back=msg["back"])
            index.async_schedule()
    except helpers_flow.HelperError as err:
        connection.send_error(msg["id"], err.code, str(err))
        return
    connection.send_result(msg["id"], result)


def _show_as_command(step: str) -> dict[Any, Any]:
    """The switches and groups, or the record of an earlier change for the way back."""
    return {
        probatio.Required("type"): f"group_manager/show_as/{step}",
        probatio.Optional("switches", default=list): probatio.All(cv.ensure_list, [cv.entity_id]),
        probatio.Optional("groups", default=list): [str],
        probatio.Optional("record"): str,
    }


@websocket_api.require_admin
@websocket_api.websocket_command(_show_as_command("preview"))
@websocket_api.async_response
async def ws_show_as_preview(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """What showing switches as lights changes."""
    await _show_as(hass, connection, msg, "preview")


@websocket_api.require_admin
@websocket_api.websocket_command(_show_as_command("start"))
@websocket_api.async_response
async def ws_show_as_start(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Make the lights; the panel saves what comes back."""
    await _show_as(hass, connection, msg, "start")


async def _show_as(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any], step: str
) -> None:
    if (index := _index(hass)) is None:
        connection.send_error(msg["id"], ERR_NOT_LOADED, "Group Manager is not set up")
        return
    show_as = index.show_as
    record, switches, groups = msg.get("record"), msg["switches"], msg["groups"]
    try:
        if record is None and not (switches or groups):
            raise helpers_flow.HelperError(helpers_flow.ERR_INVALID, "Select a switch")
        if step == "preview":
            result = await (
                show_as.async_revert_preview(record)
                if record
                else show_as.async_preview(switches, groups)
            )
        else:
            result = await (
                show_as.async_revert(record) if record else show_as.async_start(switches, groups)
            )
    except helpers_flow.HelperError as err:
        connection.send_error(msg["id"], err.code, str(err))
        return
    if step != "preview":
        index.async_schedule()
    connection.send_result(msg["id"], result)


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        probatio.Required("type"): "group_manager/show_as/finish",
        probatio.Required("record"): str,
        probatio.Optional("back", default=False): bool,
    }
)
@websocket_api.async_response
async def ws_show_as_finish(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """The panel saved everything: remove what nothing uses now."""
    if (index := _index(hass)) is None:
        connection.send_error(msg["id"], ERR_NOT_LOADED, "Group Manager is not set up")
        return
    show_as = index.show_as
    finish = show_as.async_revert_finish if msg["back"] else show_as.async_finish
    try:
        result = await finish(msg["record"])
    except helpers_flow.HelperError as err:
        connection.send_error(msg["id"], err.code, str(err))
        return
    index.async_schedule()
    connection.send_result(msg["id"], result)


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        probatio.Required("type"): "group_manager/show_as/remote",
        probatio.Required("record"): str,
        probatio.Required("subentry_id"): str,
        probatio.Optional("back", default=False): bool,
    }
)
@websocket_api.async_response
async def ws_show_as_remote(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Change the binding of a BILRESA remote."""
    if (index := _index(hass)) is None:
        connection.send_error(msg["id"], ERR_NOT_LOADED, "Group Manager is not set up")
        return
    try:
        await index.show_as.async_remote(msg["record"], msg["subentry_id"], back=msg["back"])
    except helpers_flow.HelperError as err:
        connection.send_error(msg["id"], err.code, str(err))
        return
    index.async_schedule()
    connection.send_result(msg["id"])


@callback
def _refresh(hass: HomeAssistant) -> None:
    """Open panels follow a change made here."""
    if (index := _index(hass)) is not None:
        index.async_schedule()
