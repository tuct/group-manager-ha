"""WebSocket commands of the sidebar panel (admins only).

* group_manager/groups: subscribe; all groups, suggestions and failed sources now, and
  again after every change (index.py).
* group_manager/helper/create | update | delete: make, change and delete
  light and switch Group helpers (helpers_flow.py).
* group_manager/suggestion/dismiss: dismiss a suggested group, or bring it back.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import probatio

from homeassistant.components import websocket_api
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import config_validation as cv

from . import helpers_flow
from .const import DOMAIN, GROUP_DOMAINS

if TYPE_CHECKING:
    from .index import GroupIndex

ERR_NOT_LOADED = "not_loaded"


@callback
def async_register(hass: HomeAssistant) -> None:
    """Register the commands (once per Home Assistant run)."""
    websocket_api.async_register_command(hass, ws_groups)
    websocket_api.async_register_command(hass, ws_helper_create)
    websocket_api.async_register_command(hass, ws_helper_update)
    websocket_api.async_register_command(hass, ws_helper_delete)
    websocket_api.async_register_command(hass, ws_suggestion_dismiss)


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
    }
)
@websocket_api.async_response
async def ws_helper_create(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Make a Group helper."""
    try:
        entry_id = await helpers_flow.async_create(
            hass,
            domain=msg["domain"],
            name=msg["name"],
            entities=msg["entities"],
            hide_members=msg["hide_members"],
            all_on=msg["all"],
        )
    except helpers_flow.HelperError as err:
        connection.send_error(msg["id"], err.code, str(err))
        return
    _refresh(hass)
    connection.send_result(msg["id"], {"entry_id": entry_id})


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
    """Change a Group helper."""
    try:
        await helpers_flow.async_update(
            hass,
            msg["entry_id"],
            name=msg.get("name"),
            entities=msg["entities"],
            hide_members=msg["hide_members"],
            all_on=msg["all"],
        )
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
    """Delete a Group helper."""
    try:
        await helpers_flow.async_delete(hass, msg["entry_id"])
    except helpers_flow.HelperError as err:
        connection.send_error(msg["id"], err.code, str(err))
        return
    _refresh(hass)
    connection.send_result(msg["id"])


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


@callback
def _refresh(hass: HomeAssistant) -> None:
    """Open panels follow a change made here."""
    if (index := _index(hass)) is not None:
        index.async_schedule()
