"""Does Group Manager still work with the real integrations?

The tests in tests/ use stand-ins for deCONZ, ZHA, Philips Hue, Matter and
Zigbee2MQTT. This check uses the real code of the installed Home Assistant and
of the libraries it needs, and the newest source of what is not in Home
Assistant. A change there shows here, before users find it.

    pip install --pre homeassistant
    pip install $(python compat/check.py --requirements)
    python compat/check.py
    python compat/check.py --json result.json    also saves the results, for the docs site

It does not use pytest-homeassistant-custom-component, because that can be
weeks behind Home Assistant. No device or network of a home is necessary.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
import importlib
import inspect
import json
from pathlib import Path
import re
import shutil
import sys
import tempfile
from types import MappingProxyType, SimpleNamespace as NS
from typing import Any
from unittest.mock import AsyncMock, MagicMock
import urllib.request

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

import homeassistant
from homeassistant import bootstrap, config_entries, const, core, loader
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.setup import async_setup_component

DOMAINS = ("deconz", "zha", "hue", "matter", "mqtt", "zwave_js")
RAW = "https://raw.githubusercontent.com/"
CHECKS: dict[str, Callable[[core.HomeAssistant], Awaitable[None]]] = {}


def check(name: str) -> Callable[[Any], Any]:
    """Add a check; the name is what the report shows."""

    def add(function: Any) -> Any:
        CHECKS[name] = function
        return function

    return add


def same(found: Any, wanted: Any, what: str) -> None:
    """Fail with both values."""
    if found != wanted:
        raise AssertionError(f"{what}: expected {wanted!r}, found {found!r}")


# ---- helpers ----


def add_entry(hass: core.HomeAssistant, domain: str, **data: Any) -> config_entries.ConfigEntry:
    """A loaded config entry; the arguments of ConfigEntry change between versions."""
    wanted: dict[str, Any] = {
        "data": {},
        "discovery_keys": MappingProxyType({}),
        "domain": domain,
        "entry_id": f"{domain}_entry",
        "minor_version": 1,
        "options": {},
        "source": "user",
        "state": config_entries.ConfigEntryState.LOADED,
        "subentries_data": (),
        "title": domain,
        "unique_id": None,
        "version": 1,
        **data,
    }
    known = inspect.signature(config_entries.ConfigEntry).parameters
    entry = config_entries.ConfigEntry(**{k: v for k, v in wanted.items() if k in known})
    hass.config_entries._entries[entry.entry_id] = entry
    hass.config.components.add(domain)
    return entry


def add_entity(
    hass: core.HomeAssistant,
    entry: config_entries.ConfigEntry,
    entity_id: str,
    unique_id: str,
    device: dr.DeviceEntry | None = None,
) -> None:
    """An entity of that entry, which is on."""
    domain, name = entity_id.split(".")
    er.async_get(hass).async_get_or_create(
        domain,
        entry.domain,
        unique_id,
        suggested_object_id=name,
        config_entry=entry,
        device_id=device.id if device else None,
    )
    hass.states.async_set(entity_id, "on")


def add_device(hass: core.HomeAssistant, entry: Any, **data: Any) -> dr.DeviceEntry:
    """A device of that entry."""
    return dr.async_get(hass).async_get_or_create(config_entry_id=entry.entry_id, **data)


def members(group: Any) -> list[str]:
    """The entities in a group."""
    return [m.entity_id for m in group.members]


async def source_of(url: str) -> str:
    """A file of another project."""

    def read() -> str:
        with urllib.request.urlopen(RAW + url, timeout=30) as answer:
            return answer.read().decode()

    return await asyncio.get_running_loop().run_in_executor(None, read)


def has(text: str, *patterns: str) -> None:
    """The source of another project still has these lines."""
    if missing := [p for p in patterns if not re.search(p, text)]:
        raise AssertionError(f"not in the source any more: {missing}")


# ---- the integrations in Home Assistant ----


_SCENE = {"id": "1", "name": "S", "lightcount": 2, "transitiontime": 0}


@check("deCONZ: groups, rules and button names (sources/deconz.py)")
async def deconz(hass: core.HomeAssistant) -> None:
    """The real gateway object and library, with the answers of a gateway."""
    from pydeconz import DeconzSession

    from custom_components.group_manager.sources.deconz import (
        DeconzReader,
        DeconzScenes,
        DeconzSource,
    )
    from homeassistant.components.deconz.const import CONF_MASTER_GATEWAY
    from homeassistant.components.deconz.hub import DeconzHub
    from homeassistant.components.deconz.light import DeconzGroup, DeconzLight
    from homeassistant.components.deconz.scene import DeconzScene

    state = {"on": True, "reachable": True, "bri": 100}
    light = {"etag": "x", "manufacturername": "m", "modelid": "m", "swversion": "1"}
    group = {
        "action": {},
        "devicemembership": [],
        "etag": "x",
        "scenes": [_SCENE],
        "type": "LightGroup",
    }
    rule = {
        "status": "enabled",
        "conditions": [
            {"address": "/sensors/3/state/buttonevent", "operator": "eq", "value": "1002"}
        ],
        "actions": [{"address": "/groups/5/action", "body": {"on": True}, "method": "PUT"}],
    }
    answers: dict[str, Any] = {
        "": {
            "config": {"bridgeid": "BRIDGE", "name": "x"},
            "groups": {
                "5": group
                | {"id": "5", "name": "Den", "lights": ["1", "2"], "state": {"any_on": True}}
            },
            "lights": {
                key: light
                | {
                    "name": key,
                    "state": state,
                    "type": "Dimmable light",
                    "uniqueid": f"00:0{key}-01",
                }
                for key in ("1", "2")
            },
            "sensors": {
                "3": {
                    "config": {"on": True, "reachable": True},
                    "ep": 1,
                    "etag": "x",
                    "manufacturername": "IKEA of Sweden",
                    "modelid": "TRADFRI remote control",
                    "name": "Remote",
                    "state": {"buttonevent": 1002},
                    "type": "ZHASwitch",
                    "uniqueid": "00:03-01-1000",
                }
            },
        },
        "/rules": {"1": rule},
    }
    answers["/groups"] = answers[""]["groups"]
    api = DeconzSession(MagicMock(), "host", 80, "key")

    async def request(method: str, path: str, *_args: Any, **_data: Any) -> Any:
        return answers[path]

    api.request = request  # type: ignore[method-assign]
    await api.refresh_state()
    entry = add_entry(
        hass,
        "deconz",
        data={"host": "host", "port": 80, "api_key": "key"},
        options={CONF_MASTER_GATEWAY: True},
        unique_id="BRIDGE",
    )
    hub = DeconzHub(hass, entry, api)
    # the platforms do this when they start
    hub.entities |= {"light": set(), "scene": set()}
    entry.runtime_data = hub
    add_entity(hass, entry, "light.den", DeconzGroup(api.groups["5"], hub).unique_id)
    for key, name in (("1", "light.one"), ("2", "light.two")):
        add_entity(hass, entry, name, DeconzLight(api.lights.lights[key], hub).unique_id)

    source = DeconzSource()
    await source.async_refresh(hass)
    (found,) = source.groups(hass)
    same(found.entity_id, "light.den", "the light of the group")
    same(members(found), ["light.one", "light.two"], "its lights")
    reader = DeconzReader()
    await reader.async_refresh(hass)
    (control,) = reader.controls(hass)
    same(control.name, "Remote", "the remote")
    wanted = {"light.den": [{"part": "On/off button", "press": "press", "does": ["on"]}]}
    same(control.does, wanted, "what the remote does")

    (scene,) = api.scenes.values()
    add_entity(hass, entry, "scene.den", unique_id := DeconzScene(scene, hub).unique_id)
    found_scene = DeconzScenes().scene(hass, er.async_get(hass).async_get("scene.den"))
    same(found_scene, ("light.den", None), f"the group of the scene {unique_id}")


@check("ZHA: groups (sources/zha.py)")
async def zha_groups(hass: core.HomeAssistant) -> None:
    """The real proxies of ZHA."""
    from zha.application import platforms
    from zha.zigbee.group import Group, GroupMember

    from custom_components.group_manager.sources.zha import ZhaSource, _zha_group
    from homeassistant.components.zha import helpers

    entry = add_entry(hass, "zha")
    gateway = helpers.ZHAGatewayProxy(hass, entry, MagicMock())
    helpers.get_zha_data(hass).gateway_proxy = gateway
    lamps = []
    for number in (1, 2):
        address = f"00:00:00:00:00:00:00:0{number}"
        device = add_device(
            hass,
            entry,
            connections={("zigbee", address)},
            identifiers={("zha", address)},
            name=address,
        )
        add_entity(hass, entry, f"light.lamp_{number}", address, device)
        lamps.append(MagicMock(spec=GroupMember, device=NS(ieee=address)))
    group = MagicMock(spec=Group, group_id=5, members=lamps)
    group.name = "Den"
    proxy = helpers.ZHAGroupProxy(group, gateway)
    gateway.group_proxies[5] = proxy
    device = add_device(hass, entry, identifiers={("zha", proxy.device_identifier)}, name="Den")
    add_entity(hass, entry, "light.den", "light_zha_group_0x0005", device)
    (found,) = ZhaSource().groups(hass)
    same(found.entity_id, "light.den", "the light of the group")
    same(members(found), ["light.lamp_1", "light.lamp_2"], "its lights")
    same(found.warnings, [], "its warnings")
    same(list(_zha_group(hass, 5)), ["light.den"], "the group of a binding")
    has(inspect.getsource(platforms), r"\{self\.PLATFORM\}_zha_group_0x\{group\.group_id:04x\}")


@check("ZHA: bindings of a remote (sources/zha.py)")
async def zha_bindings(hass: core.HomeAssistant) -> None:
    """The path to the remote, and the answer to a binding table request, from zigpy."""
    from zha.zigbee.device import Device
    import zigpy.device
    from zigpy.zdo import types as zdo

    from custom_components.group_manager.sources.zha import ZhaReader
    from homeassistant.components.zha import helpers

    entry = add_entry(hass, "zha")
    remote, lamp = "00:00:00:00:00:00:00:01", "00:00:00:00:00:00:00:02"
    devices = {}
    for address in (remote, lamp):
        devices[address] = add_device(
            hass,
            entry,
            connections={("zigbee", address)},
            identifiers={("zha", address)},
            name=address,
        )
    add_entity(hass, entry, "light.lamp", lamp, devices[lamp])
    eui = zdo.t.EUI64.convert(lamp)
    target = zdo.MultiAddress(addrmode=3, ieee=eui, endpoint=1)
    row = zdo.Binding(SrcAddress=eui, SrcEndpoint=1, ClusterId=6, DstAddress=target)
    answer = zdo.CLUSTERS[zdo.ZDOCmd.Mgmt_Bind_rsp]
    same(len(answer[0]), 4, "the parts of the answer: status, total, start, list")
    has(inspect.getsource(zigpy.device), r"self\.zdo\b")
    if not hasattr(Device, "device"):
        raise AssertionError("a ZHA device has no .device any more")
    ask = AsyncMock(return_value=(zdo.Status.SUCCESS, 1, 0, [row]))
    gateway = helpers.ZHAGatewayProxy(hass, entry, MagicMock())
    helpers.get_zha_data(hass).gateway_proxy = gateway
    real = MagicMock(spec=Device)
    real.device = NS(zdo=NS(Mgmt_Bind_req=ask))
    proxy = MagicMock(spec=helpers.ZHADeviceProxy)
    proxy.device = real
    gateway.device_proxies[zdo.t.EUI64.convert(remote)] = proxy
    reader = ZhaReader(hass)
    same(await reader.async_read(hass, devices[remote].id), 1, "the targets of the remote")
    (control,) = reader.controls(hass)
    same(list(control.does), ["light.lamp"], "what the remote controls")


@check("Philips Hue: rooms and zones (sources/hue.py)")
async def hue(hass: core.HomeAssistant) -> None:
    """The attributes of the real light of a room."""
    from aiohue.v2.models.resource import ResourceTypes

    from custom_components.group_manager.sources.hue import HueSource
    from homeassistant.components.hue.v2.group import GroupedHueLight

    entry = add_entry(hass, "hue")
    for name in ("one", "two"):
        add_entity(hass, entry, f"light.{name}", name)
    api = MagicMock(scenes=[])
    grouped = api.groups.grouped_light
    grouped.get_lights.return_value = [NS(id="one"), NS(id="two")]
    grouped.get_device.side_effect = lambda key: NS(metadata=NS(name=key))
    room = NS(id="room", type=ResourceTypes.ROOM, metadata=NS(name="Den"))
    # without its start: only the attributes count here
    light = GroupedHueLight.__new__(GroupedHueLight)
    light.hass = hass
    light.api, light.controller, light.hue_group = api, grouped, room
    light.resource = NS(id="g1")
    light._dynamic_mode_active = False
    light.platform = NS(domain="light")
    add_entity(hass, entry, "light.den", "g1")
    attributes = dict(light.extra_state_attributes or {})
    hass.states.async_set("light.den", "on", attributes | {"friendly_name": "Den"})
    (found,) = HueSource().groups(hass)
    same((found.name, members(found)), ("Den", ["light.one", "light.two"]), "the room")
    same(found.warnings, [], "its warnings")


@check("Philips Hue: remotes (sources/hue.py)")
async def hue_remotes(hass: core.HomeAssistant) -> None:
    """The real library, with the data of a bridge that it uses for its own tests."""
    from aiohue.v2 import HueBridgeV2

    from custom_components.group_manager.sources.hue import HueReader
    from homeassistant.components.hue.bridge import HueBridge

    url = "home-assistant-libs/aiohue/main/tests/fixtures/v2_resources.json"
    data = json.loads(await source_of(url))
    # the names and places in this data are removed: put the dials in a room with a light
    room = next(
        i
        for i in data
        if i["type"] == "room" and any(s["rtype"] == "grouped_light" for s in i["services"])
    )
    for item in data:
        if item["type"] == "behavior_instance":
            for part in item["configuration"].values():
                if isinstance(part, dict) and "where" in part:
                    part["where"] = [{"group": {"rid": room["id"], "rtype": "room"}}]
    api = HueBridgeV2("host", "key")
    for part in (api.config, api.devices, api.lights, api.scenes, api.sensors, api.groups):
        await part.initialize(data)
    if not hasattr(HueBridge, "api_version"):
        raise AssertionError("the bridge object has no api_version any more")
    has(inspect.getsource(HueBridge), r"\.runtime_data = self\b", r"self\.api = HueBridgeV2")
    entry = add_entry(hass, "hue")
    entry.runtime_data = NS(api_version=2, api=api)
    for item in data:
        if item["type"] in ("grouped_light", "light"):
            add_entity(hass, entry, f"light.{item['id'].replace('-', '_')}", item["id"])
    wanted = [
        i["configuration"]["device"]["rid"]
        for i in data
        if i["type"] == "behavior_instance" and "button1" in i["configuration"]
    ]
    found = {c.id: c for c in HueReader().controls(hass)}
    if not wanted or not {f"hue:{remote}" for remote in wanted} <= found.keys():
        raise AssertionError(f"expected the remotes {wanted}, found {list(found)}")
    for remote in wanted:
        control = found[f"hue:{remote}"]
        if "Dial" not in control.buttons or not control.does:
            raise AssertionError(f"a tap dial with no dial or no lights: {control}")

    _hue_scenes(hass, entry, data)


def _hue_scenes(hass: core.HomeAssistant, entry: Any, data: list[dict[str, Any]]) -> None:
    from custom_components.group_manager.scenes import async_scenes
    from custom_components.group_manager.sources.hue import HueScenes

    for item in data:
        if item["type"] in ("scene", "smart_scene"):
            add_entity(hass, entry, f"scene.{item['id'].replace('-', '_')}", item["id"])
    scenes = async_scenes(hass, [], [HueScenes()])
    lit = [light for scene in scenes for light in scene.lights if light.brightness and light.rgb]
    if not lit:
        raise AssertionError(f"no scene with a brightness and a color: {scenes}")


@check("Z-Wave: associations (sources/zwave.py)")
async def zwave(hass: core.HomeAssistant) -> None:
    """The real controller of the library, with the answers of Z-Wave JS."""
    from zwave_js_server.model.controller import Controller

    from custom_components.group_manager.sources.zwave import ZwaveReader
    from homeassistant.components.zwave_js.helpers import get_device_id, get_unique_id
    from homeassistant.components.zwave_js.models import ZwaveJSData

    group = {"maxNodes": 5, "multiChannel": True}
    answers = {
        "controller.get_associations": {
            "associations": {"1": [{"nodeId": 1}], "2": [{"nodeId": 3, "endpoint": 0}]}
        },
        "controller.get_association_groups": {
            "groups": {
                "1": group | {"isLifeline": True, "label": "Lifeline"},
                "2": group | {"isLifeline": False, "label": "On", "issuedCommands": {"37": [1]}},
            }
        },
    }

    async def send(message: dict[str, Any], **_data: Any) -> Any:
        if message["nodeId"] != 2:
            return {"associations": {}}
        return answers[message["command"]]

    client = MagicMock(async_send_command=send)
    controller = Controller(client, {"controller": {"homeId": 99, "ownNodeId": 1}, "nodes": []})
    for number, name in ((1, "Stick"), (2, "Remote"), (3, "Plug")):
        controller.nodes[number] = NS(node_id=number, name=name, is_controller_node=number == 1)
    client.driver = NS(controller=controller)
    entry = add_entry(hass, "zwave_js")
    entry.runtime_data = ZwaveJSData(client=client, driver_events=MagicMock())
    identifier = get_device_id(client.driver, controller.nodes[2])
    device = add_device(hass, entry, identifiers={identifier}, name="Remote")
    unique_id = get_unique_id(client.driver, "3-37-0-currentValue")
    add_entity(hass, entry, "switch.plug", unique_id)
    reader = ZwaveReader()
    await reader.async_refresh(hass)
    (control,) = reader.controls(hass)
    same((control.name, control.device_id), ("Remote", device.id), "the remote")
    wanted = {"switch.plug": [{"part": "On", "press": "", "does": ["on", "off"]}]}
    same(control.does, wanted, "what the remote does")


@check("Matter: the network of a device (networks.py)")
async def matter(hass: core.HomeAssistant) -> None:
    """A real node, and the identifier that the integration gives its device."""
    from matter_server.client.models.node import MatterNode
    from matter_server.common.models import MatterNodeData

    from custom_components.group_manager.networks import matter_networks
    from homeassistant.components.matter.adapter import MatterAdapter
    from homeassistant.components.matter.const import DOMAIN, ID_TYPE_DEVICE_ID
    from homeassistant.components.matter.helpers import MatterEntryData, get_device_id

    now = datetime.now(UTC)
    # endpoint 0 is a root node (device type 22) with Thread
    attributes = {
        "0/29/0": [{"0": 22, "1": 1}],
        "0/29/1": [29, 49],
        "0/29/2": [],
        "0/29/3": [],
        "0/49/65532": 2,
    }
    node = MatterNode(MatterNodeData(7, now, now, 1, available=True, attributes=attributes))
    entry = add_entry(hass, DOMAIN)
    client = MagicMock()
    client.get_nodes.return_value = [node]
    adapter = MatterAdapter(hass, client, entry)
    entry.runtime_data = MatterEntryData(adapter, MagicMock())
    key = get_device_id(NS(compressed_fabric_id=1), node.endpoints[0])
    device = add_device(
        hass, entry, identifiers={(DOMAIN, f"{ID_TYPE_DEVICE_ID}_{key}")}, name="Lamp"
    )
    same(matter_networks(hass), {device.id: "thread"}, "the network")


# ---- Home Assistant itself ----


@check("Home Assistant: groups of Group Manager, Group helpers, and Show as")
async def core_parts(hass: core.HomeAssistant) -> None:
    """Group Manager runs, makes both kinds of group, and changes one into the other."""
    from custom_components import group_manager

    async def nothing(*_args: Any, **_data: Any) -> None:
        """No page: it needs the frontend."""

    group_manager.async_register_panel = nothing
    group_manager.async_remove_panel = lambda *_args, **_data: None
    for name in ("homeassistant", "group"):
        assert await async_setup_component(hass, name, {}), name
    for entity_id in ("light.one", "light.two", "switch.plug"):
        domain, name = entity_id.split(".")
        er.async_get(hass).async_get_or_create(domain, "demo", name, suggested_object_id=name)
        hass.states.async_set(entity_id, "on", {"supported_color_modes": ["onoff"]})
    entry = add_entry(hass, "group_manager", state=config_entries.ConfigEntryState.NOT_LOADED)
    hass.config.components.remove("group_manager")
    assert await async_setup_component(hass, "group_manager", {})
    if entry.state is config_entries.ConfigEntryState.NOT_LOADED:
        await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    same(entry.state, config_entries.ConfigEntryState.LOADED, "the state of Group Manager")
    index = entry.runtime_data
    same(index.snapshot()["errors"], [], "the errors")

    key = await index.own.async_create(name="Den", entities=["light.one", "switch.plug"])
    await hass.async_block_till_done()
    (group,) = index.groups()[0]
    same(members(group), ["light.one", "switch.plug"], "the members of a Group Manager group")
    same(hass.states.get(group.entity_id).state, "on", "its state")
    await index.own.async_update_group(key, name="Den", entities=["light.one", "light.two"])
    await hass.async_block_till_done()
    await index.own.async_to_helper(key)
    await hass.async_block_till_done()
    (helper,) = index.groups()[0]
    same(
        (helper.source, helper.entity_id), ("helper", group.entity_id), "changed to a Group helper"
    )
    same(members(helper), ["light.one", "light.two"], "the members of the Group helper")
    await index.own.async_from_helper(helper.entry_id)
    await hass.async_block_till_done()
    same(index.groups()[0][0].source, "own", "changed back")

    await index.show_as.async_start(["switch.plug"], [])
    await hass.async_block_till_done()
    same(
        len(index.show_as.snapshot([], [], set())["lights"]), 1, "a switch that is shown as a light"
    )
    await hass.config_entries.async_unload(entry.entry_id)


# ---- what is not in Home Assistant ----


@check("Home Assistant: the settings of a scene (scenes.py)")
async def scenes(hass: core.HomeAssistant) -> None:
    """A real scene, its id, and how Home Assistant sets its lights."""
    from custom_components.group_manager.scenes import async_scenes
    from homeassistant.components.config import scene as editor
    from homeassistant.components.light import reproduce_state
    from homeassistant.setup import async_setup_component

    white = {"state": "on", "brightness": 255, "color_mode": "color_temp"}
    states = [
        {"id": "1", "name": "A", "entities": {"light.a": white | {"color_temp_kelvin": 3000}}}
    ]
    config = {"scene": [{"platform": "homeassistant", "states": states}]}
    if not await async_setup_component(hass, "scene", config):
        raise AssertionError("the scenes do not load")
    await hass.async_block_till_done()
    (scene,) = async_scenes(hass, [])
    light = scene.lights[0]
    same((scene.key, light.brightness, light.kelvin), ("1", 100, 3000), "the scene")
    has(inspect.getsource(reproduce_state), r"COLOR_TEMP_KELVIN", r"COLOR_MODE")
    found = inspect.getsource(editor)
    if "async_get_config_editor" in found:  # since 2027.1 the scene integration has the editor
        from homeassistant.components.scene import config as editor

        found = inspect.getsource(editor)
    has(found, r"SCENE_CONFIG_PATH", r"(SERVICE_|SceneService\.)RELOAD")


@check("Zigbee2MQTT: names and topics in its newest source (sources/z2m.py)")
async def zigbee2mqtt(_hass: core.HomeAssistant) -> None:
    """The identifiers of its devices and groups, and what it publishes."""
    found = await source_of("Koenkk/zigbee2mqtt/master/lib/extension/homeassistant.ts")
    has(
        found,
        r"entity\.isGroup\(\) \? `zigbee2mqtt_\$\{this\.getEncodedBaseTopic\(\)\}`",
        r"identifiers: \[`\$\{identifierPostfix\}_\$\{entity\.options\.ID\}`\]",
        r"charCodeAt\(0\)\.toString\(\)",
        r"publishDeviceTriggerDiscover\(entity, \"action\"",
    )
    api = await source_of("Koenkk/zigbee2mqtt/master/lib/types/api.ts")
    has(
        api, r'"bridge/devices"', r'"bridge/groups"', r"ieee_address", r"friendly_name", r"bindings"
    )


@check("IKEA BILRESA: the settings of a binding (sources/bilresa.py)")
async def bilresa(_hass: core.HomeAssistant) -> None:
    """The names in its constants."""
    text = await source_of("Vituhlos/ha-ikea-bilresa/HEAD/custom_components/ikea_bilresa/const.py")
    names = (
        "node_id endpoint channel target mode scenes click_action click_target "
        "double_press_target triple_press_target hold_action hold_target ramp_direction"
    )
    has(text, r'DOMAIN = "ikea_bilresa"', *(rf'= "{name}"' for name in names.split()))


@check("Tessera: the sensor with the layout of a screen (screens.py)")
async def tessera(_hass: core.HomeAssistant) -> None:
    """Its name, and the names of what is in it."""
    app = "MaxGramser/homeassistant_espscreen/HEAD/screen_manager/"
    has(
        await source_of(f"{app}app/manager/layouts.py"),
        r"'sensor\.esp_screens_'",
        r"layout_snapshot",
    )
    snapshot = await source_of(f"{app}app/core/snapshot.py")
    has(
        snapshot,
        *(rf"'{name}':" for name in ["screen", "tiles", "entity", "page", "number", "title"]),
    )
    has(snapshot, r"'page_list'")
    has(await source_of(f"{app}config.yaml"), r"slug: esp_screen_manager")


@check("Matter Binding Helper: the attributes of a group (sources/matter_helper.py)")
async def matter_helper(_hass: core.HomeAssistant) -> None:
    """matter_group_id marks the group, and entity_id has the members."""
    text = await source_of(
        "cedricziel/ha-matter-binding-helper/HEAD/"
        "custom_components/matter_binding_helper/group_entity.py"
    )
    has(text, r'"entity_id": ', r'"matter_group_id": ')


# ---- run ----


def requirements() -> list[str]:
    """What the integrations need, in the versions of the installed Home Assistant."""
    components = Path(homeassistant.__file__).parent / "components"
    found: dict[str, None] = {}
    seen: set[str] = set()
    todo = [*DOMAINS, "stream"]  # Matter also loads its cameras
    while todo:
        if (domain := todo.pop()) in seen or domain == "frontend":  # no page here
            continue
        seen.add(domain)
        manifest = json.loads((components / domain / "manifest.json").read_text("utf-8"))
        found |= dict.fromkeys(manifest.get("requirements", []))
        todo += manifest.get("dependencies", []) + manifest.get("after_dependencies", [])
    return sorted(found)


async def new_home(folder: str) -> core.HomeAssistant:
    """An empty Home Assistant that runs."""
    hass = core.HomeAssistant(folder)
    loader.async_setup(hass)
    hass.config_entries = config_entries.ConfigEntries(hass, {})
    await bootstrap.async_load_base_functionality(hass)
    hass.set_state(core.CoreState.running)
    return hass


async def run(name: str) -> str:
    """One check, in a Home Assistant of its own; the problem, or nothing."""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        shutil.copytree(REPO / "custom_components", Path(folder) / "custom_components")
        hass = await new_home(folder)
        try:
            async with asyncio.timeout(60):
                await CHECKS[name](hass)
        except Exception as err:
            return f"{type(err).__name__}: {err}"
        finally:
            for entry in hass.config_entries.async_entries():
                # nothing to unload: the integrations did not start
                object.__setattr__(entry, "state", config_entries.ConfigEntryState.NOT_LOADED)
            await hass.async_stop(force=True)
    return ""


def save(path: Path, results: dict[str, str]) -> None:
    """The results as site/prepare.py reads them; a name without its file."""
    checks = [{"name": n.split(" (")[0], "problem": p} for n, p in results.items()]
    result = {
        "version": const.__version__,
        "time": datetime.now(UTC).isoformat(timespec="minutes"),
        "checks": checks,
    }
    path.write_text(json.dumps(result, indent=1), encoding="utf-8")


def main() -> int:
    """Run all checks; 1 if one failed."""
    if "--requirements" in sys.argv:
        print(*requirements())
        return 0
    print(f"Home Assistant {const.__version__}")
    importlib.import_module("custom_components.group_manager")
    results = {}
    for name in CHECKS:
        results[name] = problem = asyncio.run(run(name))
        print(
            f"{'FAILED' if problem else 'ok    '}  {name}"
            + (f"\n        {problem}" if problem else "")
        )
    if "--json" in sys.argv:
        save(Path(sys.argv[sys.argv.index("--json") + 1]), results)
    return 1 if any(results.values()) else 0


if __name__ == "__main__":
    sys.exit(main())
