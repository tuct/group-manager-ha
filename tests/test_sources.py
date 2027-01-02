"""The read-only sources: YAML, Matter Binding Helper, deCONZ, ZHA, Zigbee2MQTT and Hue groups."""

from __future__ import annotations

from collections.abc import Iterator
import json
from types import SimpleNamespace as NS

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.group_manager.index import GroupIndex
from custom_components.group_manager.networks import matter_networks
from custom_components.group_manager.sources.deconz import DeconzSource
from custom_components.group_manager.sources.hue import HueSource
from custom_components.group_manager.sources.matter_helper import MatterHelperSource
from custom_components.group_manager.sources.yaml_group import YamlGroupSource
from custom_components.group_manager.sources.z2m import Z2mSource, group_id_prefix
from custom_components.group_manager.sources.zha import ZhaSource
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar, device_registry as dr
from homeassistant.setup import async_setup_component

from .conftest import INTEGRATIONS_JSON, add_device, add_entity, by_name


def snapshot(hass: HomeAssistant, *sources) -> dict:
    return GroupIndex(hass, list(sources)).snapshot()


async def test_yaml_group(hass: HomeAssistant) -> None:
    """A YAML light group: shown, not editable, one command per member."""
    hass.states.async_set("light.a", "on")
    hass.states.async_set("light.b", "off")
    assert await async_setup_component(
        hass,
        "light",
        {
            "light": [
                {"platform": "group", "name": "Yaml lights", "entities": ["light.a", "light.b"]}
            ]
        },
    )
    await hass.async_block_till_done()
    group = by_name(snapshot(hass, YamlGroupSource()))["Yaml lights"]
    assert group["source"] == "yaml_group"
    assert group["editable"] is False
    assert group["mechanism"] == "per_member"
    assert [m["entity_id"] for m in group["members"]] == ["light.a", "light.b"]
    assert group["members"][0]["protocol"] == "unknown"


async def test_matter_helper_groups(hass: HomeAssistant) -> None:
    """A Matter Binding Helper group: its own source, not a YAML group too."""
    entry, device = add_device(hass, "matter", "Bulb")
    add_entity(hass, "matter", "light.bulb_1", device=device, entry=entry)
    hass.states.async_set(
        "light.matter_kitchen",
        "on",
        {"friendly_name": "Kitchen (Matter)", "matter_group_id": 3, "entity_id": ["light.bulb_1"]},
    )
    data = snapshot(hass, YamlGroupSource(), MatterHelperSource())
    assert [g["source"] for g in data["groups"]] == ["matter_helper"]
    group = data["groups"][0]
    assert group["name"] == "Kitchen (Matter)"
    assert group["mechanism"] == "per_member"
    assert group["edit_url"] == "/matter-binding-helper-panel"
    assert group["members"][0]["protocol"] == "matter"


async def test_deconz(hass: HomeAssistant) -> None:
    """A deCONZ group: its entity and its lights (a power plug as a switch), sent at once."""
    hass.config.components.add("deconz")
    hub = NS(
        bridgeid="BRIDGE",
        api=NS(
            lights=NS(lights={"1": NS(unique_id="00:aa-01"), "2": NS(unique_id="00:bb-01")}),
            groups={
                "5": NS(
                    name="Living", lights=["1", "2", "9"], deconz_id="/groups/5", resource_id="5"
                ),
                "6": NS(name="Empty", lights=[], deconz_id="/groups/6", resource_id="6"),
                "7": NS(
                    name="Phoscon_All_Off", lights=["1"], deconz_id="/groups/7", resource_id="7"
                ),
            },
        ),
    )
    entry = MockConfigEntry(domain="deconz", state=ConfigEntryState.LOADED)
    entry.add_to_hass(hass)
    entry.runtime_data = hub
    add_entity(hass, "deconz", "light.living", unique_id="BRIDGE-/groups/5", entry=entry)
    add_entity(hass, "deconz", "light.sofa", unique_id="00:aa-01", entry=entry)
    add_entity(hass, "deconz", "switch.lamp_plug", unique_id="00:bb-01", entry=entry)
    data = snapshot(hass, DeconzSource())
    # not loaded again, so the teardown does not unload a deCONZ that never ran
    entry.mock_state(hass, ConfigEntryState.NOT_LOADED)
    assert list(by_name(data)) == ["Living"]
    group = by_name(data)["Living"]
    assert group["entity_id"] == "light.living"
    assert group["mechanism"] == "native_multicast"
    assert [(m["entity_id"], m["protocol"]) for m in group["members"]] == [
        ("light.sofa", "zigbee"),
        ("switch.lamp_plug", "zigbee"),
    ]
    # light 9 has no entity: the group controls more than the page shows
    assert group["warnings"] == ["other_members"]


async def test_deconz_deleted_group(hass: HomeAssistant, caplog: pytest.LogCaptureFixture) -> None:
    """The integration keeps a deleted group; the page hides it, also with no answer later."""
    hass.config.components.add("deconz")
    answers: list = [{"5": {}, "7": {}}]

    async def request(method: str, path: str) -> dict:
        assert (method, path) == ("get", "/groups")
        if isinstance(answers[-1], Exception):
            raise answers[-1]
        return answers[-1]

    def group(name: str, key: str) -> NS:
        return NS(name=name, lights=["1"], deconz_id=f"/groups/{key}", resource_id=key)

    lights = NS(lights={"1": NS(unique_id="00:aa-01")})
    groups = {"5": group("Living", "5"), "7": group("Hall", "7")}
    hub = NS(bridgeid="BRIDGE", api=NS(lights=lights, groups=groups, request=request))
    entry = MockConfigEntry(domain="deconz", state=ConfigEntryState.LOADED)
    entry.add_to_hass(hass)
    entry.runtime_data = hub
    add_entity(hass, "deconz", "light.sofa", unique_id="00:aa-01", entry=entry)
    source = DeconzSource()

    def names() -> list[str]:
        return [g.name for g in source.groups(hass)]

    assert await source.async_refresh(hass) is False
    assert names() == ["Living", "Hall"]
    answers.append({"5": {}})
    assert await source.async_refresh(hass) is True
    assert names() == ["Living"]
    # a group that is new since then shows at once
    groups["8"] = group("New", "8")
    assert names() == ["Living", "New"]
    answers.append(OSError("http://host/api/SECRETKEY/groups"))
    assert await source.async_refresh(hass) is False
    assert names() == ["Living", "New"]
    entry.mock_state(hass, ConfigEntryState.NOT_LOADED)
    assert "SECRETKEY" not in caplog.text


async def test_matter_networks(hass: HomeAssistant) -> None:
    """Thread or Wi-Fi from the node; nothing for a node that does not say it, or without Matter."""
    assert matter_networks(hass) == {}

    def node(node_id: int, feature_map: int | None) -> NS:
        attributes = {} if feature_map is None else {"0/49/65532": feature_map}
        return NS(node_id=node_id, node_data=NS(attributes=attributes))

    def device(name: str, node_id: int) -> str:
        identifier = f"deviceid_00000000000000AB-{node_id:016X}-MatterNodeDevice"
        registry = dr.async_get(hass)
        return registry.async_get_or_create(
            config_entry_id=entry.entry_id, identifiers={("matter", identifier)}, name=name
        ).id

    entry = MockConfigEntry(domain="matter", state=ConfigEntryState.LOADED)
    entry.add_to_hass(hass)
    bulb, plug, _ = device("Bulb", 36), device("Plug", 7), device("Bridge", 8)
    assert matter_networks(hass) == {}  # not ready
    client = NS(get_nodes=lambda: [node(36, 2), node(7, 1), node(8, None)])
    entry.runtime_data = NS(adapter=NS(matter_client=client))
    assert matter_networks(hass) == {bulb: "thread", plug: "wifi"}
    entry.mock_state(hass, ConfigEntryState.NOT_LOADED)


async def test_hue(hass: HomeAssistant) -> None:
    """A Hue room, as the integration shows it; it stays while the bridge is unavailable."""
    entry, room = add_device(hass, "hue", "Den")
    room = dr.async_get(hass).async_update_device(
        room.id, area_id=ar.async_get(hass).async_create("Den").id
    )
    for name in ("one", "two"):
        add_entity(hass, "hue", f"light.{name}", entry=entry)
    attributes = {
        "friendly_name": "Den",
        "is_hue_group": True,
        "hue_type": "room",
        "lights": {"One", "Two"},
        "entity_id": {"light.two", "light.one"},
    }
    add_entity(
        hass, "hue", "light.den", unique_id="g1", device=room, entry=entry, attributes=attributes
    )
    index = GroupIndex(hass, [YamlGroupSource(), HueSource()])

    def groups() -> list[dict]:
        return index.snapshot()["groups"]

    (group,) = groups()
    assert (group["id"], group["source"], group["name"]) == ("hue:g1", "hue", "Den")
    assert group["mechanism"] == "native_multicast"
    assert group["area_id"] == "den"
    assert not group["editable"]
    assert [m["entity_id"] for m in group["members"]] == ["light.one", "light.two"]
    assert group["protocols"] == ["zigbee"]
    assert group["warnings"] == []

    hass.states.async_set("light.den", "unavailable", {"friendly_name": "Den"})
    assert groups() == [group]
    # one light has no entity
    more = attributes | {"lights": {"One", "Two", "Three"}}
    hass.states.async_set("light.den", "on", more)
    assert groups()[0]["warnings"] == ["other_members"]
    # no lights, then no group
    hass.states.async_set("light.den", "off", attributes | {"lights": set(), "entity_id": set()})
    assert groups() == []
    hass.states.async_remove("light.den")
    assert groups() == []


async def test_hue_without_lights(hass: HomeAssistant) -> None:
    """A first generation bridge does not tell the lights; other platforms do not count."""
    add_entity(hass, "hue", "light.old", attributes={"is_hue_group": True})
    add_entity(hass, "x", "light.x", attributes={"is_hue_group": True, "entity_id": ["light.old"]})
    # never seen before it became unavailable
    add_entity(hass, "hue", "light.away", state="unavailable")
    assert snapshot(hass, HueSource())["groups"] == []


async def test_deconz_not_loaded(hass: HomeAssistant) -> None:
    """No deCONZ: no deCONZ groups, no error."""
    assert snapshot(hass, DeconzSource()) == {
        "groups": [],
        "suggestions": [],
        "dismissed": [],
        "controls": [],
        "screens": [],
        "scenes": [],
        "networks": {},
        "links": {},
        "show_as": {"switches": [], "lights": []},
        "integrations": INTEGRATIONS_JSON,
        "problems": None,
        "errors": [],
    }


@pytest.fixture
def zha_loaded(hass: HomeAssistant) -> Iterator[None]:
    """ZHA is set up; not loaded again after the test, so the teardown does not unload it."""
    entry = MockConfigEntry(domain="zha", state=ConfigEntryState.LOADED)
    entry.add_to_hass(hass)
    yield
    entry.mock_state(hass, ConfigEntryState.NOT_LOADED)


async def test_zha_component_without_setup(hass: HomeAssistant) -> None:
    """The zha component is loaded, but ZHA is not set up: no groups, no error."""
    hass.config.components.add("zha")

    def no_gateway(_hass):
        raise ValueError("No gateway object exists")

    assert snapshot(hass, ZhaSource(no_gateway)) == {
        "groups": [],
        "suggestions": [],
        "dismissed": [],
        "controls": [],
        "screens": [],
        "scenes": [],
        "networks": {},
        "links": {},
        "show_as": {"switches": [], "lights": []},
        "integrations": INTEGRATIONS_JSON,
        "problems": None,
        "errors": [],
    }


def zha_proxy(groups: dict) -> object:
    return lambda _hass: NS(group_proxies=groups)


async def test_zha(hass: HomeAssistant, zha_loaded: None) -> None:
    """A ZHA group: its group entity and the members' lights; an empty one gets a warning."""
    entry, group_dev = add_device(hass, "zha", "Kitchen group", identifiers={("zha", "grp_2")})
    add_entity(hass, "zha", "light.kitchen_group", device=group_dev, entry=entry)
    members = []
    for n, ieee in enumerate(("00:0d:01", "00:0d:02"), start=1):
        _, dev = add_device(hass, "zha", f"Spot {n}", connections={("zigbee", ieee)})
        add_entity(hass, "zha", f"light.spot_{n}", device=dev, entry=entry)
        members.append(NS(device=NS(ieee=ieee)))
    source = ZhaSource(
        zha_proxy(
            {
                2: NS(
                    group=NS(group_id=2, name="Kitchen", members=members), device_id=group_dev.id
                ),
                3: NS(group=NS(group_id=3, name="Unused", members=[]), device_id=None),
            }
        )
    )
    data = by_name(snapshot(hass, source))
    kitchen = data["Kitchen"]
    assert kitchen["id"] == "zha:2:light"
    assert kitchen["entity_id"] == "light.kitchen_group"
    assert kitchen["edit_url"] == "/config/zha/group/2"
    assert kitchen["mechanism"] == "native_multicast"
    assert [m["entity_id"] for m in kitchen["members"]] == ["light.spot_1", "light.spot_2"]
    assert kitchen["warnings"] == []
    assert data["Unused"]["warnings"] == ["no_entity"]
    assert data["Unused"]["entity_id"] is None


async def test_native_group_with_other_members(hass: HomeAssistant, zha_loaded: None) -> None:
    """A light group that also has a plug says so; two endpoints of a lamp show it once."""
    entry, group_dev = add_device(hass, "zha", "Desk group", identifiers={("zha", "grp_4")})
    add_entity(hass, "zha", "light.desk_group", device=group_dev, entry=entry)
    _, lamp = add_device(hass, "zha", "Lamp", connections={("zigbee", "00:0d:01")})
    add_entity(hass, "zha", "light.lamp", device=lamp, entry=entry)
    _, plug = add_device(hass, "zha", "Plug", connections={("zigbee", "00:0d:02")})
    add_entity(hass, "zha", "switch.plug", device=plug, entry=entry)

    def desk(*ieees: str) -> dict:
        members = [NS(device=NS(ieee=ieee)) for ieee in ieees]
        group = NS(group=NS(group_id=4, name="Desk", members=members), device_id=group_dev.id)
        return by_name(snapshot(hass, ZhaSource(zha_proxy({4: group}))))["Desk"]

    assert desk("00:0d:01")["warnings"] == []
    for ieees in (("00:0d:01", "00:0d:02"), ("00:0d:01", "00:0d:01"), ("00:0d:01", "00:0d:99")):
        group = desk(*ieees)
        assert group["warnings"] == ["other_members"]
        assert [m["entity_id"] for m in group["members"]] == ["light.lamp"]


@pytest.mark.parametrize(
    ("base", "code"),
    [("zigbee2mqtt", "1221051039810110150109113116116"), ("z2m/up", "1225010947117112")],
)
async def test_z2m(hass: HomeAssistant, base: str, code: str) -> None:
    """Zigbee2MQTT's groups payload: group entity by its device, members by IEEE address."""
    entry, group_dev = add_device(
        hass, "mqtt", "Office group", identifiers={("mqtt", f"zigbee2mqtt_{code}_7")}
    )
    add_entity(hass, "mqtt", "light.office", device=group_dev, entry=entry)
    _, bulb = add_device(hass, "mqtt", "Office bulb", identifiers={("mqtt", "zigbee2mqtt_0xabc")})
    add_entity(hass, "mqtt", "light.office_bulb", device=bulb, entry=entry)
    source = Z2mSource(base)
    assert source.topic == f"{base}/bridge/groups"
    # another base topic is another code
    assert group_id_prefix(base) == f"zigbee2mqtt_{code}_"
    source.update(
        json.dumps(
            [
                {
                    "id": 7,
                    "friendly_name": "Office",
                    "members": [{"ieee_address": "0xabc", "endpoint": 1}],
                },
                {"id": 8, "friendly_name": "Gone", "members": []},
            ]
        )
    )
    data = by_name(snapshot(hass, source))
    office = data["Office"]
    assert office["entity_id"] == "light.office"
    assert office["mechanism"] == "native_multicast"
    assert [(m["entity_id"], m["protocol"]) for m in office["members"]] == [
        ("light.office_bulb", "zigbee")
    ]
    assert data["Gone"]["warnings"] == ["no_entity"]
    # rubbish on the topic keeps the last groups
    source.update("not json")
    source.update(json.dumps({"id": 1}))
    assert "Office" in by_name(snapshot(hass, source))


class Broken:
    name = "broken"

    def groups(self, hass):
        raise RuntimeError("boom")

    async def async_start(self, hass, notify):
        return None


async def test_failing_source(hass: HomeAssistant) -> None:
    """A failing source is reported; the others still show their groups."""
    hass.states.async_set(
        "light.m", "on", {"friendly_name": "M", "matter_group_id": 1, "entity_id": []}
    )
    data = snapshot(hass, Broken(), MatterHelperSource())
    assert data["errors"] == [{"source": "broken", "error": "boom"}]
    assert list(by_name(data)) == ["M"]
