"""Config flow, options, and the panel's WebSocket commands."""

from __future__ import annotations

from datetime import timedelta

from pytest_homeassistant_custom_component.common import async_fire_time_changed

from custom_components.group_manager.const import CONF_Z2M_BASE_TOPIC, DOMAIN
from homeassistant.config_entries import SOURCE_USER
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import area_registry as ar, entity_registry as er
from homeassistant.util import dt as dt_util

from .conftest import INTEGRATIONS_JSON, add_entity, setup_group_manager


async def test_config_flow(hass: HomeAssistant) -> None:
    """One entry, after a confirmation; a second one is refused."""
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["type"] is FlowResultType.ABORT


async def test_options_base_topic(hass: HomeAssistant) -> None:
    """The Zigbee2MQTT base topic is stored without slashes; the index follows it."""
    entry = await setup_group_manager(hass)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_Z2M_BASE_TOPIC: " /z2m/ "}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert entry.options[CONF_Z2M_BASE_TOPIC] == "z2m"
    topics = [getattr(s, "topic", None) for s in entry.runtime_data.sources]
    assert "z2m/bridge/groups" in topics


async def test_websocket(hass: HomeAssistant, hass_ws_client, group_setup: None) -> None:
    """The groups now and after a change; a Group helper made, changed, deleted over the socket."""
    add_entity(hass, "zha", "light.hall")
    add_entity(hass, "matter", "light.desk")
    await setup_group_manager(hass)
    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": "group_manager/groups"})
    assert (await client.receive_json())["success"]
    first = (await client.receive_json())["event"]
    assert first == {
        "groups": [],
        "suggestions": [],
        "dismissed": [],
        "controls": [],
        "screens": [],
        "networks": {},
        "links": {},
        "show_as": {"switches": [], "lights": []},
        "integrations": INTEGRATIONS_JSON,
        "errors": [],
    }

    await client.send_json_auto_id(
        {
            "type": "group_manager/helper/create",
            "domain": "light",
            "name": "Hall and desk",
            "entities": ["light.hall", "light.desk"],
        }
    )
    created = await client.receive_json()
    assert created["success"], created
    entry_id = created["result"]["entry_id"]
    await hass.async_block_till_done()
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=5))
    await hass.async_block_till_done()
    event = (await client.receive_json())["event"]
    assert [g["name"] for g in event["groups"]] == ["Hall and desk"]

    await client.send_json_auto_id(
        {"type": "group_manager/helper/update", "entry_id": entry_id, "entities": ["switch.x"]}
    )
    refused = await client.receive_json()
    assert not refused["success"]
    assert refused["error"]["code"] == "invalid"

    await client.send_json_auto_id({"type": "group_manager/helper/delete", "entry_id": entry_id})
    assert (await client.receive_json())["success"]
    assert hass.config_entries.async_get_entry(entry_id) is None


async def test_websocket_create_like(hass: HomeAssistant, hass_ws_client) -> None:
    """A group around another group gets the area of that group."""
    add_entity(hass, "deconz", "light.sofa")
    add_entity(hass, "matter", "light.desk")
    registry = er.async_get(hass)
    area = ar.async_get(hass).async_create("Living room")
    registry.async_update_entity("light.sofa", area_id=area.id)
    await setup_group_manager(hass)
    client = await hass_ws_client(hass)
    for name, like, expected in (
        ("Sofa all", "light.sofa", area.id),
        ("Desk all", "light.desk", None),
    ):
        await client.send_json_auto_id(
            {
                "type": "group_manager/helper/create",
                "domain": "light",
                "name": name,
                "entities": ["light.sofa", "light.desk"],
                "like": like,
            }
        )
        created = await client.receive_json()
        assert created["success"], created
        key = created["result"]["entry_id"]
        assert created["result"]["id"] == f"own:{key}"
        entity_id = registry.async_get_entity_id("light", DOMAIN, key)
        assert registry.async_get(entity_id).area_id == expected


async def test_websocket_not_loaded(hass: HomeAssistant, hass_ws_client) -> None:
    """Before setup: a clear error, not a hang."""
    await setup_group_manager(hass)
    entry = hass.config_entries.async_entries(DOMAIN)[0]
    await hass.config_entries.async_unload(entry.entry_id)
    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": "group_manager/groups"})
    msg = await client.receive_json()
    assert msg["error"]["code"] == "not_loaded"
