"""Group helpers: found, made, changed and deleted through the group integration's own flows."""

from __future__ import annotations

import pytest

from custom_components.group_manager import helpers_flow
from custom_components.group_manager.helpers_flow import HelperError
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from .conftest import add_device, add_entity, by_name, setup_group_manager


@pytest.fixture
def lights(hass: HomeAssistant) -> dict[str, str]:
    """A ZHA light, a Matter light, a Zigbee2MQTT light and a plain MQTT switch."""
    zha_entry, zha_dev = add_device(hass, "zha", "Hall bulb", connections={("zigbee", "00:11")})
    matter_entry, matter_dev = add_device(hass, "matter", "Desk bulb")
    mqtt_entry, z2m_dev = add_device(
        hass, "mqtt", "Shelf bulb", identifiers={("mqtt", "zigbee2mqtt_0x0011")}
    )
    _, plain_dev = add_device(hass, "mqtt", "Fan plug", identifiers={("mqtt", "tasmota_1")})
    return {
        "zha": add_entity(hass, "zha", "light.hall", device=zha_dev, entry=zha_entry),
        "matter": add_entity(hass, "matter", "light.desk", device=matter_dev, entry=matter_entry),
        "z2m": add_entity(hass, "mqtt", "light.shelf", device=z2m_dev, entry=mqtt_entry),
        "plug": add_entity(hass, "mqtt", "switch.fan_plug", device=plain_dev),
    }


async def test_create_change_delete(hass: HomeAssistant, group_setup: None, lights) -> None:
    """A Group helper made here is one Home Assistant knows; changing and deleting it works too."""
    entry = await setup_group_manager(hass)
    entry_id = await helpers_flow.async_create(
        hass,
        domain="light",
        name="Living room",
        entities=[lights["zha"], lights["matter"]],
        hide_members=True,
    )
    await hass.async_block_till_done()
    assert hass.states.get("light.group_living_room").attributes["entity_id"] == [
        "light.hall",
        "light.desk",
    ]
    group = by_name(entry.runtime_data.snapshot())["Living room"]
    assert group["source"] == "helper"
    assert group["editable"] is True
    assert group["mechanism"] == "per_member"
    assert group["entity_id"] == "light.group_living_room"
    assert group["options"] == {"hide_members": True, "all": False}
    assert [(m["entity_id"], m["protocol"]) for m in group["members"]] == [
        ("light.hall", "zigbee"),
        ("light.desk", "matter"),
    ]
    assert group["protocols"] == ["matter", "zigbee"]

    await helpers_flow.async_update(
        hass, entry_id, name="Lounge", entities=[lights["z2m"]], hide_members=False, all_on=True
    )
    await hass.async_block_till_done()
    group = by_name(entry.runtime_data.snapshot())["Lounge"]
    assert [(m["entity_id"], m["protocol"]) for m in group["members"]] == [
        ("light.shelf", "zigbee")
    ]
    assert group["options"] == {"hide_members": False, "all": True}
    assert hass.states.get("light.group_living_room").attributes["friendly_name"] == "Lounge"

    await helpers_flow.async_delete(hass, entry_id)
    await hass.async_block_till_done()
    assert "Lounge" not in by_name(entry.runtime_data.snapshot())
    assert er.async_get(hass).async_get("light.group_living_room") is None


async def test_switch_group(hass: HomeAssistant, group_setup: None, lights) -> None:
    """A switch group: a plain MQTT member keeps its integration as its protocol."""
    entry = await setup_group_manager(hass)
    await helpers_flow.async_create(hass, domain="switch", name="Plugs", entities=[lights["plug"]])
    await hass.async_block_till_done()
    group = by_name(entry.runtime_data.snapshot())["Plugs"]
    assert group["domain"] == "switch"
    assert group["members"][0]["protocol"] == "mqtt"


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"domain": "light", "name": " ", "entities": ["light.hall"]}, "needs a name"),
        ({"domain": "light", "name": "A", "entities": []}, "at least one member"),
        ({"domain": "light", "name": "A", "entities": ["switch.fan_plug"]}, "is not a light"),
        ({"domain": "light", "name": "A", "entities": ["light.nowhere"]}, "does not exist"),
        ({"domain": "fan", "name": "A", "entities": ["light.hall"]}, "not fan"),
        ({"domain": "light", "name": "A", "entities": ["light.hall", "light.hall"]}, "twice"),
    ],
)
async def test_refused(
    hass: HomeAssistant, group_setup: None, lights, kwargs: dict, message: str
) -> None:
    """Wrong members are refused before the flow runs; no helper is made."""
    with pytest.raises(HelperError, match=message) as err:
        await helpers_flow.async_create(hass, **kwargs)
    assert err.value.code == "invalid"
    assert hass.config_entries.async_entries("group") == []
    assert hass.config_entries.flow.async_progress() == []


async def test_no_group_in_itself(hass: HomeAssistant, group_setup: None, lights) -> None:
    """A group cannot hold itself, also not through another group."""
    inner = await helpers_flow.async_create(
        hass, domain="light", name="Inner", entities=[lights["zha"]]
    )
    await hass.async_block_till_done()
    await helpers_flow.async_create(
        hass, domain="light", name="Outer", entities=["light.group_inner", lights["matter"]]
    )
    await hass.async_block_till_done()
    with pytest.raises(HelperError, match="contain itself"):
        await helpers_flow.async_update(hass, inner, entities=["light.group_outer"])
    with pytest.raises(HelperError, match="contain itself"):
        await helpers_flow.async_update(hass, inner, entities=["light.group_inner"])


async def test_not_a_helper(hass: HomeAssistant, group_setup: None) -> None:
    """Only light and switch Group helpers can be changed or deleted here."""
    with pytest.raises(HelperError) as err:
        await helpers_flow.async_delete(hass, "nope")
    assert err.value.code == "not_found"
