"""What controls each light and group: automations, BILRESA, deCONZ, Zigbee2MQTT and ZHA."""

from __future__ import annotations

import json
from types import SimpleNamespace as NS
from typing import Any

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.group_manager import controls
from custom_components.group_manager.controls import AutomationReader
from custom_components.group_manager.diagnostics import async_get_config_entry_diagnostics
from custom_components.group_manager.index import GroupIndex
from custom_components.group_manager.sources import bilresa, deconz as deconz_file, zha as zha_file
from custom_components.group_manager.sources.bilresa import BilresaReader
from custom_components.group_manager.sources.deconz import DeconzReader
from custom_components.group_manager.sources.z2m import Z2mReader, Z2mSource, group_id_prefix
from custom_components.group_manager.sources.zha import ReadError, ZhaReader
from homeassistant.config_entries import ConfigEntryState, ConfigSubentryData
from homeassistant.core import HomeAssistant
from homeassistant.helpers import (
    area_registry as ar,
    device_registry as dr,
    entity_registry as er,
)
from homeassistant.setup import async_setup_component

from .conftest import add_device, add_entity, setup_group_manager


def did(control: Any) -> dict[str, str]:
    """What a control does, short: {"light.a": "Button 1 press: toggle; Button 1 hold: dim"}."""
    return {
        target: "; ".join(
            ": ".join(filter(None, (f"{p['part']} {p['press']}".strip(), " ".join(p["does"]))))
            for p in parts
        )
        for target, parts in control.does.items()
    }


async def automation(hass: HomeAssistant, actions: Any) -> list[Any]:
    """Set up one automation; what it controls."""
    config = {"id": "1", "alias": "Evening", "triggers": [], "actions": actions}
    assert await async_setup_component(hass, "automation", {"automation": [config]})
    await hass.async_block_till_done()
    return AutomationReader().controls(hass)


def light_on(**target: Any) -> dict[str, Any]:
    """A light.turn_on action."""
    return {"action": "light.turn_on", "target": target}


# ---- automations ----


async def test_automation_branches(hass: HomeAssistant) -> None:
    """Every branch counts; a disabled action, other domains and conditions do not."""
    for name in ("a", "b", "c", "d", "e"):
        add_entity(hass, "x", f"light.{name}")
    add_entity(hass, "x", "switch.a")
    condition = {"condition": "state", "entity_id": "light.d", "state": "on"}
    found = await automation(
        hass,
        [
            light_on(entity_id="light.a"),
            {"delay": 1},
            {"if": [condition], "then": [light_on(entity_id="light.b")]},
            {
                "choose": [
                    {"conditions": [condition], "sequence": [light_on(entity_id="light.c")]}
                ],
                "default": {"action": "homeassistant.toggle", "target": {"entity_id": "switch.a"}},
            },
            condition,
            {**light_on(entity_id="light.e"), "enabled": False},
            {"action": "notify.x", "data": {"entity_id": "light.e"}},
        ],
    )
    assert len(found) == 1
    assert did(found[0]) == {
        "light.a": "on",
        "light.b": "on",
        "light.c": "on",
        "switch.a": "toggle",
    }
    assert (found[0].kind, found[0].name, found[0].certain) == ("automation", "Evening", True)
    assert found[0].edit_url == "/config/automation/edit/1"


async def test_automation_area_and_all(hass: HomeAssistant) -> None:
    """An area's lights, and all switches."""
    area = ar.async_get(hass).async_create("Hall")
    add_entity(hass, "x", "light.hall")
    add_entity(hass, "x", "light.other")
    add_entity(hass, "x", "switch.one")
    er.async_get(hass).async_update_entity("light.hall", area_id=area.id)
    found = await automation(
        hass,
        [
            light_on(area_id=area.id),
            {"action": "switch.turn_off", "target": {"entity_id": "all"}},
        ],
    )
    assert did(found[0]) == {"light.hall": "on", "switch.one": "off"}


async def test_automation_template(hass: HomeAssistant) -> None:
    """The devices and entities a template names are possible targets, not certain ones."""
    entry, device = add_device(hass, "x", "Counter")
    add_entity(hass, "x", "light.counter", device=device, entry=entry)
    add_entity(hass, "x", "light.table")
    add_entity(hass, "x", "light.sink")
    template = "{% if x == 'one' %}" + device.id + "{% endif %}"
    found = await automation(
        hass,
        [
            light_on(device_id=template),
            light_on(entity_id="{{ 'light.table' if x else 'light.sink' }}"),
            light_on(entity_id="light.sink"),
        ],
    )
    assert [(c.certain, list(c.does)) for c in found] == [
        (True, ["light.sink"]),
        (False, ["light.counter", "light.table"]),
    ]


async def test_automation_words(hass: HomeAssistant) -> None:
    """Dimming and colors have their own words; on and off together is a toggle for one button."""
    for name in ("a", "b", "c"):
        add_entity(hass, "x", f"light.{name}")
    found = await automation(
        hass,
        [
            {**light_on(entity_id="light.a"), "data": {"brightness_pct": "{{ x }}"}},
            {**light_on(entity_id="light.b"), "data": {"rgb_color": [1, 2, 3], "transition": 1}},
            {**light_on(entity_id="light.b"), "action": "light.turn_off"},
            {**light_on(entity_id="light.c"), "data": {"color_temp_kelvin": 3000}},
        ],
    )
    assert did(found[0]) == {"light.a": "dim", "light.b": "off color", "light.c": "white"}


async def test_automation_trigger(hass: HomeAssistant) -> None:
    """The devices that start it: through an event entity, and an event's device."""
    entry, wheel = add_device(hass, "x", "Wheel")
    add_entity(hass, "x", "event.wheel_button", device=wheel, entry=entry)
    _, remote = add_device(hass, "y", "Remote")
    config = {
        "triggers": [
            {"trigger": "state", "entity_id": "event.wheel_button"},
            {
                "trigger": "event",
                "event_type": "zha_event",
                "event_data": {"device_id": remote.id},
            },
            {"trigger": "event", "event_type": "panel_pressed"},
        ]
    }
    config["triggers"].append(
        {
            "trigger": "device",
            "device_id": remote.id,
            "type": "remote_button_long_press",
            "subtype": "turn_off",
        }
    )
    config["triggers"].append({"trigger": "device", "device_id": wheel.id, "type": "opened"})

    remote_id = remote.id

    def item(name: str, part: str = "", press: str = "", remote: bool = True) -> dict[str, Any]:
        device_id = {"Wheel": wheel.id, "Remote": remote_id}[name]
        return {
            "name": name,
            "part": part,
            "press": press,
            "remote": remote,
            "device_id": device_id,
        }

    assert controls._triggers(hass, config) == [
        item("Wheel"),
        item("Remote"),
        item("Remote", "Off button", "hold"),
        item("Wheel", remote=False),
    ]


async def test_scripts(hass: HomeAssistant) -> None:
    """A script counts too; one that controls nothing does not."""
    add_entity(hass, "x", "light.a")
    assert await async_setup_component(
        hass,
        "script",
        {
            "script": {
                "alarm": {"sequence": [light_on(entity_id="light.a")]},
                "wait": {"sequence": [{"delay": 1}]},
            }
        },
    )
    await hass.async_block_till_done()
    found = AutomationReader().controls(hass)
    assert [(c.kind, c.entity_id, list(c.does)) for c in found] == [
        ("script", "script.alarm", ["light.a"])
    ]


# ---- BILRESA ----


def binding(title: str, **data: Any) -> ConfigSubentryData:
    """A binding as the BILRESA integration stores it."""
    return ConfigSubentryData(
        data=data, subentry_type="binding", title=title, unique_id=f"{title}{data}"
    )


async def test_bilresa(hass: HomeAssistant) -> None:
    """Channels and buttons, a remote that is gone, and targets that are no lights."""
    add_device(
        hass,
        "matter",
        "Hall wheel",
        identifiers={
            ("matter", "deviceid_00000000000000AB-0000000000000024-MatterNodeDevice"),
            ("matter", "serial_1"),
        },
    )
    for name in ("a", "b"):
        add_entity(hass, "x", f"light.{name}")
    hass.states.async_set("media_player.tv", "on")
    entry = MockConfigEntry(
        domain="ikea_bilresa",
        state=ConfigEntryState.LOADED,
        subentries_data=[
            binding(
                "Wheel · CH 1",
                node_id="36",
                channel="1",
                target="light.a",
                mode="brightness",
                click_action="toggle",
                hold_action="toggle",
            ),
            binding(
                "Wheel · BTN 2",
                node_id="36",
                endpoint="2",
                click_action="on",
                click_target="light.a",
                hold_action="ramp",
                hold_target="light.b",
                ramp_direction="up",
            ),
            binding("Old wheel · CH 1", node_id="6", channel="1", target="light.b"),
            binding("Wheel · CH 2", node_id="36", channel="2", target="media_player.tv"),
            binding("Wheel · CH 3", node_id="36", channel="3", target="light.gone"),
            ConfigSubentryData(
                data={"node_id": "36"}, subentry_type="wheel_settings", title="S", unique_id="s"
            ),
        ],
    )
    entry.add_to_hass(hass)
    found = BilresaReader().controls(hass)
    entry.mock_state(hass, ConfigEntryState.NOT_LOADED)
    assert [(c.name, did(c), c.warning) for c in found] == [
        (
            "Hall wheel",
            {
                "light.a": "Button 2 press: on; Channel 1 turn: dim; Channel 1 press: toggle",
                "light.b": "Button 2 hold: brighter",
            },
            None,
        ),
        ("Old wheel", {"light.b": "Channel 1 press: toggle"}, "remote_missing"),
    ]
    assert found[1].buttons == ["Channel 1", "Channel 2", "Channel 3"]
    assert BilresaReader().controls(hass) == []


def test_button_names() -> None:
    """The names from the device triggers, for people."""
    assert controls.button_name("turn_on", ["turn_on", "left"]) == "On/off button"
    assert controls.button_name("turn_on", ["turn_on", "turn_off"]) == "On button"
    assert controls.button_name("button_3") == "Button 3"
    assert controls.button_name("") == "Button"  # the TRADFRI shortcut button


def test_bilresa_options() -> None:
    """Every kind of binding: colors, scenes in place of the press, double, triple, hold."""
    does = bilresa._bilresa_does
    wheel = {"channel": "1", "target": "light.a"}
    assert does({**wheel, "mode": "color_temp", "click_action": "none"}) == [
        ("light.a", "turn", "white")
    ]
    assert does({**wheel, "mode": "color", "scenes": ["scene.x"], "click_action": "toggle"}) == [
        ("light.a", "turn", "color"),
        ("light.a", "press", "next_scene"),
    ]
    button = {"endpoint": "1", "click_action": "off", "click_target": "light.a"}
    more = {"double_press_target": "light.b", "triple_press_target": "light.c"}
    assert does({**button, **more, "hold_action": "ramp", "hold_target": "light.d"}) == [
        ("light.a", "press", "off"),
        ("light.b", "double", "toggle"),
        ("light.c", "triple", "toggle"),
        ("light.d", "hold", "dim"),
    ]


# ---- deCONZ ----


def press(sensor: str, value: int) -> list[dict[str, Any]]:
    """The conditions of a rule for a button, as Phoscon writes them."""
    return [
        {"address": f"/sensors/{sensor}/state/buttonevent", "operator": "eq", "value": str(value)},
        {"address": f"/sensors/{sensor}/state/lastupdated", "operator": "dx"},
        {"address": "/sensors/1/state/dark", "operator": "eq", "value": "true"},
    ]


def act(address: str, **body: Any) -> list[dict[str, Any]]:
    """One action of a rule."""
    return [{"address": address, "method": "PUT", "body": body or {"on": True}}]


GROUP_5 = "/groups/5/action"


RULES = {
    # button 1 toggles with two rules, button 2 dims up, button 3 switches a light off
    "1": {"status": "enabled", "conditions": press("7", 1002), "actions": act(GROUP_5, on=True)},
    "11": {"status": "enabled", "conditions": press("7", 1002), "actions": act(GROUP_5, on=False)},
    "2": {"status": "enabled", "conditions": press("7", 2001), "actions": act(GROUP_5, bri_inc=9)},
    "12": {"status": "enabled", "conditions": press("7", 2003), "actions": act(GROUP_5, bri_inc=0)},
    "3": {
        "status": "enabled",
        "conditions": press("7", 3002),
        "actions": act("/lights/1/state", on=False),
    },
    "4": {"status": "disabled", "conditions": press("8", 1002), "actions": act("/lights/1/state")},
    "5": {
        "conditions": [{"address": "/sensors/8/state/presence", "operator": "eq", "value": "true"}],
        "actions": act("/groups/5/scenes/1/recall"),
    },
    "6": {"name": "Night", "conditions": [], "actions": act("/lights/1/state")},
    "7": {"conditions": press("7", 4002), "actions": act("/groups/99/action")},
    "8": {"conditions": press("44", 1002), "actions": act("/lights/1/state")},
    "9": {"conditions": press("44", 2002), "actions": act("/lights/1/state")},
    "10": {
        "conditions": press("00:11:22:FF-01-1000", 1002),
        "actions": act("/groups/5/action"),
    },
}


@pytest.fixture
def deconz(hass: HomeAssistant):
    """A gateway with a group, a light, a remote and a motion sensor."""
    hass.config.components.add("deconz")
    answers: list[Any] = [RULES]

    async def request(method: str, path: str) -> Any:
        assert method == "get"
        if path == "/groups":
            return {"5": {}}
        assert path == "/rules"
        if isinstance(answers[-1], Exception):
            raise answers[-1]
        return answers[-1]

    hub = NS(
        bridgeid="BRIDGE",
        answers=answers,
        api=NS(
            request=request,
            groups={"5": NS(deconz_id="/groups/5", resource_id="5", name="Living", lights=[])},
            lights=NS(lights={"1": NS(unique_id="00:aa-01")}),
            sensors={
                "1": NS(name="Daylight", type="Daylight", resource_id="1"),
                "7": NS(name="Hall remote", type="ZHASwitch", resource_id="7", model_id="REMOTE"),
                "10": NS(name="Unused remote", type="ZHASwitch", resource_id="10"),
                "8": NS(name="Hall motion", type="ZHAPresence", resource_id="8"),
                "9": NS(
                    name="Desk remote",
                    type="ZHASwitch",
                    unique_id="00:11:22:ff-01-1000",
                    resource_id="9",
                ),
            },
        ),
    )
    entry = MockConfigEntry(domain="deconz", state=ConfigEntryState.LOADED)
    entry.add_to_hass(hass)
    entry.runtime_data = hub
    add_entity(hass, "deconz", "light.living", unique_id="BRIDGE-/groups/5", entry=entry)
    add_entity(hass, "deconz", "light.sofa", unique_id="00:aa-01", entry=entry)
    yield hub
    entry.mock_state(hass, ConfigEntryState.NOT_LOADED)


async def test_deconz_rules(hass: HomeAssistant, deconz: Any) -> None:
    """Remotes by id or unique id, a removed one, a motion sensor and a schedule."""
    reader = DeconzReader()
    assert reader.controls(hass) == []
    assert await reader.async_refresh(hass) is True
    assert await reader.async_refresh(hass) is False
    # the names that the deCONZ integration has for the buttons of this model
    reader._models = {
        "REMOTE": {
            ("remote_button_short_press", "turn_on"): {"event": 1002},
            ("remote_button_long_press", "dim_up"): {"event": 2001},
            ("remote_button_short_press", "left"): {"event": 3002},
            ("remote_button_short_press", "right"): {"event": 4002},
        }
    }
    found = {c.name: c for c in reader.controls(hass)}
    assert {name: did(c) for name, c in found.items()} == {
        "Hall remote": {
            "light.living": "On/off button press: toggle; Brighter button hold: brighter",
            "light.sofa": "Left button press: off",
        },
        "Desk remote": {"light.living": "Button 1 press: on"},
        "Hall motion": {"light.living": "scene"},
        "Automation in deCONZ": {"light.sofa": "on"},
        "Old remote": {"light.sofa": "Button 1 press: on; Button 2 press: on"},
        "Unused remote": {},
    }
    assert found["Hall remote"].buttons == [
        "On/off button",
        "Brighter button",
        "Left button",
        "Right button",
    ]
    assert [c.name for c in reader.controls(hass) if c.warning] == ["Old remote"]
    # deCONZ numbers remotes and groups separately: remote 7 is not group 7
    assert found["Hall remote"].id == "deconz:BRIDGE:sensor:7"
    # the device tells if the remote is available
    _, device = add_device(hass, "deconz", "Desk", identifiers={("deconz", "00:11:22:ff")})
    found = {c.name: c for c in reader.controls(hass)}
    assert found["Desk remote"].device_id == device.id
    assert found["Hall remote"].device_id is None


@pytest.mark.parametrize(
    ("body", "words"),
    [
        ({"bri": 254, "transitiontime": 40}, {"brighter"}),
        ({"bri": 2, "transitiontime": 40}, {"darker"}),
        ({"on": True, "bri": 100}, {"on", "dim"}),
        ({"bri_inc": -56}, {"darker"}),
        ({"ct_inc": 20}, {"white"}),
        ({"xy": [0.1, 0.2]}, {"color"}),
        ({"toggle": True}, {"toggle"}),
        ({"stop": True}, set()),
        (None, set()),
    ],
)
def test_deconz_words(body: Any, words: set[str]) -> None:
    """What a deCONZ command does."""
    assert deconz_file._body_words(body) == words


async def test_diagnostics(hass: HomeAssistant, deconz: Any) -> None:
    """The page's data and the rules, without what the rules send."""
    entry = await setup_group_manager(hass)
    data = await async_get_config_entry_diagnostics(hass, entry)
    assert len(data["snapshot"]["controls"]) == 6
    (gateway,) = data["readers"]["controls_deconz"]
    assert gateway["sensors"] == ["1", "10", "7", "8", "9"]
    assert gateway["rules"]["1"]["conditions"][0] == ["/sensors/7/state/buttonevent", "eq", "1002"]
    assert gateway["rules"]["1"]["actions"] == ["/groups/5/action"]
    json.dumps(data)


async def test_deconz_no_answer(
    hass: HomeAssistant, deconz: Any, caplog: pytest.LogCaptureFixture
) -> None:
    """An error is reported without the address; rules that were read before stay."""
    deconz.answers.append(OSError("http://host/api/SECRETKEY/rules"))
    index = GroupIndex(hass, [], [DeconzReader()])
    await index.async_refresh()
    errors = index.snapshot()["errors"]
    index.async_stop()
    assert [e["source"] for e in errors] == ["controls_deconz"]
    assert "SECRETKEY" not in caplog.text + str(errors)

    reader = DeconzReader()
    deconz.answers.append(RULES)
    await reader.async_refresh(hass)
    deconz.answers.append(OSError())
    await reader.async_refresh(hass)
    assert len(reader.controls(hass)) == 6


# ---- Zigbee2MQTT ----


async def test_z2m_bindings(hass: HomeAssistant) -> None:
    """A binding to a group and to a light; reports to the coordinator do not count."""
    prefix = group_id_prefix("zigbee2mqtt")
    _, lamp = add_device(hass, "mqtt", "Lamp", identifiers={("mqtt", "zigbee2mqtt_0xaa")})
    _, group = add_device(hass, "mqtt", "Hall", identifiers={("mqtt", f"{prefix}3")})
    add_entity(hass, "mqtt", "light.lamp", device=lamp)
    add_entity(hass, "mqtt", "light.hall", device=group)

    def device(ieee: str, name: str, *bindings: tuple[str, dict[str, Any]]) -> dict[str, Any]:
        bound = [{"cluster": cluster, "target": target} for cluster, target in bindings]
        return {
            "ieee_address": ieee,
            "friendly_name": name,
            "endpoints": {"1": {"bindings": bound}},
        }

    def to(ieee: str) -> dict[str, Any]:
        return {"type": "endpoint", "ieee_address": ieee, "endpoint": 1}

    source = Z2mSource("zigbee2mqtt")
    assert source.devices_topic == "zigbee2mqtt/bridge/devices"
    source.update_devices(
        json.dumps(
            [
                {"ieee_address": "0x00", "type": "Coordinator", "endpoints": {}},
                device(
                    "0x01",
                    "Remote",
                    ("genOnOff", {"type": "group", "id": 3}),
                    ("genLevelCtrl", to("0xaa")),
                ),
                device("0x02", "Sensor", ("genOnOff", to("0x00"))),
                device("0x03", "Meter", ("genPowerCfg", to("0xaa"))),
            ]
        )
    )
    found = Z2mReader(source).controls(hass)
    assert [(c.name, did(c)) for c in found] == [
        ("Remote", {"light.hall": "on off", "light.lamp": "dim"})
    ]
    source.update_devices("no json")
    source.update_devices("{}")
    assert len(Z2mReader(source).controls(hass)) == 1


async def test_z2m_remote_starts_automation(hass: HomeAssistant) -> None:
    """An automation on the topic or the action sensor of a remote shows the remote."""
    _, remote = add_device(hass, "mqtt", "Remote", identifiers={("mqtt", "zigbee2mqtt_0x01")})
    _, motion = add_device(hass, "mqtt", "Motion", identifiers={("mqtt", "zigbee2mqtt_0x02")})
    add_entity(
        hass, "mqtt", "sensor.remote_action", unique_id="0x01_action_zigbee2mqtt", device=remote
    )
    add_entity(
        hass, "mqtt", "sensor.remote_battery", unique_id="0x01_battery_zigbee2mqtt", device=remote
    )
    source = Z2mSource("zigbee2mqtt/")
    reader = Z2mReader(source)

    def found(**trigger: Any) -> list[tuple[Any, ...]]:
        starts = controls._triggers(hass, {"triggers": [trigger]}, [reader])
        return [(t["device_id"], t["part"], t["remote"]) for t in starts]

    topic = "zigbee2mqtt/hall/remote"
    assert found(trigger="mqtt", topic=f"{topic}/action") == []  # no names yet
    source.update_devices(
        json.dumps(
            [
                {"ieee_address": "0x01", "friendly_name": "hall/remote"},
                {"ieee_address": "0x02", "friendly_name": "Motion"},
                {"ieee_address": "0x03", "friendly_name": "Not in Home Assistant"},
            ]
        )
    )
    on = (remote.id, "On press", True)
    assert found(trigger="mqtt", topic=f"{topic}/action", payload="on_press") == [on]
    assert found(platform="mqtt", topic=f"{topic}/action") == [(remote.id, "", True)]
    template = "{{ value_json.action }}"
    assert found(trigger="mqtt", topic=topic, payload="on_press", value_template=template) == [on]
    assert found(trigger="mqtt", topic=f"{topic}/action", payload="{{ x }}")[0][1] == ""
    # all values of a device: not a button
    assert found(trigger="mqtt", topic="zigbee2mqtt/Motion") == [(motion.id, "", False)]
    for other in (
        "other/hall/remote/action",
        "zigbee2mqtt/hall",
        "zigbee2mqtt/+/action",
        "zigbee2mqtt/Not in Home Assistant/action",
    ):
        assert found(trigger="mqtt", topic=other) == []
    assert found(trigger="state", entity_id=["sensor.remote_action"], to="on_press") == [on]
    assert found(trigger="state", entity_id="sensor.remote_action", to=["a", "b"])[0][1] == ""
    assert found(trigger="state", entity_id="sensor.remote_battery") == []


# ---- ZHA ----

GROUP, DEVICE = 1, 3


def bound(cluster: int, mode: int, target: Any) -> Any:
    """A row of a binding table."""
    return NS(ClusterId=cluster, DstAddress=NS(addrmode=mode, nwk=target, ieee=target))


TABLE = [
    bound(0x0006, GROUP, 2),
    bound(0x0008, DEVICE, "aa:01"),
    bound(0x0006, DEVICE, "00:00"),  # the coordinator
    bound(0x0001, DEVICE, "aa:02"),  # battery reports
]


@pytest.fixture
def zha(hass: HomeAssistant):
    """ZHA with a remote, a lamp, a plug and a group."""
    devices = {}
    for name, ieee in (("Remote", "aa:00"), ("Lamp", "aa:01"), ("Plug", "aa:02")):
        _, devices[name] = add_device(hass, "zha", name, connections={("zigbee", ieee)})
    add_entity(hass, "zha", "light.lamp", device=devices["Lamp"])
    add_entity(hass, "zha", "switch.plug", device=devices["Plug"])
    add_entity(hass, "zha", "light.hall", unique_id="light_zha_group_0x0002")
    entry = MockConfigEntry(domain="zha", state=ConfigEntryState.LOADED)
    entry.add_to_hass(hass)
    yield devices["Remote"]
    entry.mock_state(hass, ConfigEntryState.NOT_LOADED)


def zdo(*answers: Any):
    """A device proxy whose device gives these answers, one after another."""
    queue = list(answers)
    asked: list[int] = []

    async def request(start: int) -> Any:
        asked.append(start)
        answer = queue.pop(0) if queue else TimeoutError()
        if isinstance(answer, Exception):
            raise answer
        return answer

    proxy = NS(device=NS(device=NS(zdo=NS(Mgmt_Bind_req=request))))
    return asked, lambda _hass, _device_id: proxy


async def test_zha_read(
    hass: HomeAssistant, zha: dr.DeviceEntry, monkeypatch: pytest.MonkeyPatch
) -> None:
    """All pages, after the remote woke up; the result is there after a restart."""
    monkeypatch.setattr(zha_file, "_RETRY", 0)
    asked, proxy = zdo(TimeoutError(), (0, 4, 0, TABLE[:3]), (0, 4, 3, TABLE[3:]))
    assert await ZhaReader(hass, proxy).async_read(hass, zha.id) == 2
    assert asked == [0, 0, 3]
    again = ZhaReader(hass, proxy)
    await again.async_load()
    found = again.controls(hass)
    assert [(c.name, did(c)) for c in found] == [
        ("Remote", {"light.hall": "on off", "light.lamp": "dim"})
    ]
    assert found[0].read_at


@pytest.mark.parametrize(
    ("answers", "code"), [((), "no_answer"), (((0x84, 0, 0, []),), "not_supported")]
)
async def test_zha_errors(
    hass: HomeAssistant,
    zha: dr.DeviceEntry,
    monkeypatch: pytest.MonkeyPatch,
    answers: tuple[Any, ...],
    code: str,
) -> None:
    """A remote that sleeps, and one that does not know the request."""
    monkeypatch.setattr(zha_file, "_TIMEOUT", 0.05)
    monkeypatch.setattr(zha_file, "_RETRY", 0.01)
    reader = ZhaReader(hass, zdo(*answers)[1])
    with pytest.raises(ReadError) as err:
        await reader.async_read(hass, zha.id)
    assert err.value.code == code
    assert reader.controls(hass) == []


async def test_zha_command(hass: HomeAssistant, hass_ws_client) -> None:
    """The command answers with a clear error for a device ZHA does not have."""
    await setup_group_manager(hass)
    client = await hass_ws_client(hass)
    await client.send_json_auto_id(
        {"type": "group_manager/zha/read_bindings", "device_id": "unknown"}
    )
    msg = await client.receive_json()
    assert msg["error"]["code"] == "not_found"


async def test_failing_reader(hass: HomeAssistant) -> None:
    """One reader fails: an error, and the others still count."""

    def fail(_hass: HomeAssistant) -> list[Any]:
        raise ValueError("broken")

    add_entity(hass, "x", "light.a")
    await automation(hass, [light_on(entity_id="light.a")])
    data = GroupIndex(hass, [], [NS(name="bad", controls=fail), AutomationReader()]).snapshot()
    assert data["errors"] == [{"source": "bad", "error": "broken"}]
    assert [c["name"] for c in data["controls"]] == ["Evening"]
