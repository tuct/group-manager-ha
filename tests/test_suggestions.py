"""Groups to suggest: what automations and scripts switch together."""

from __future__ import annotations

from datetime import timedelta
from typing import Any
from unittest.mock import patch

import pytest
from pytest_homeassistant_custom_component.common import async_fire_time_changed

from custom_components.group_manager.const import DOMAIN
from custom_components.group_manager.model import Group, Member
from custom_components.group_manager.screens import Page, Screen
from custom_components.group_manager.suggestions import (
    Resolver,
    async_on_screens,
    candidates,
    common_name,
    switched_together,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar, entity_registry as er
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util
from homeassistant.util.yaml import Input

from .conftest import add_device, add_entity, setup_group_manager

RESOLVER = Resolver(
    entity=lambda e: {"reg_a": "light.a", "reg_b": "light.b"}.get(e, e if "." in e else None),
    device=lambda d: {"dev_a": ["light.a", "switch.a"]}.get(d, []),
)


def on(*entities: str, **data: Any) -> dict[str, Any]:
    """A light.turn_on action."""
    return {"action": "light.turn_on", "target": {"entity_id": list(entities)}, "data": data}


def device_on(entity: str, **data: Any) -> dict[str, Any]:
    """A device action, as the automation editor writes it."""
    return {"type": "turn_on", "device_id": "x", "entity_id": entity, "domain": "light", **data}


A, B, C = on("light.a"), on("light.b"), on("light.c")
AB = {"light.a", "light.b"}
DELAY = {"delay": "00:00:05"}
NOTIFY = {"action": "notify.phone", "data": {"message": "x"}}


@pytest.mark.parametrize(
    ("actions", "expected"),
    [
        pytest.param([A, B], [AB], id="separate actions"),
        pytest.param([on("light.a", "light.b")], [AB], id="one action"),
        pytest.param(on("light.a", "light.b"), [AB], id="no list"),
        pytest.param([A, NOTIFY, B], [AB], id="notification between"),
        pytest.param([device_on("reg_a"), device_on("reg_b")], [AB], id="registry ids"),
        pytest.param([device_on("reg_a"), B], [AB], id="device action and action"),
        pytest.param(
            [{"service": "light.turn_on", "entity_id": "light.a, light.b"}], [AB], id="old"
        ),
        pytest.param(
            [{"action": "light.turn_on", "data": {"entity_id": ["light.a", "light.b"]}}],
            [AB],
            id="entities in data",
        ),
        pytest.param(
            [{"action": "light.turn_on", "target": {"device_id": "dev_a"}}, B], [AB], id="device"
        ),
        pytest.param(
            [
                {
                    "action": "homeassistant.turn_off",
                    "target": {
                        "entity_id": ["light.a", "light.b", "switch.a", "switch.b", "fan.x"]
                    },
                }
            ],
            [AB, {"switch.a", "switch.b"}],
            id="one set for each domain",
        ),
        pytest.param(
            [on("light.a", brightness_pct=5), on("light.b", brightness_pct=5)], [AB], id="="
        ),
        pytest.param([on("light.a", brightness_pct=5), B], [AB], id="one with brightness"),
        pytest.param(
            [device_on("reg_a", brightness_pct=5), device_on("reg_b")], [AB], id="the same, device"
        ),
        pytest.param(
            [on("light.a", brightness_pct=5), on("light.b", brightness_pct=9)], [], id="two levels"
        ),
        pytest.param(
            [on("light.a", brightness_pct=5), on("light.b", brightness_pct=9), C, on("light.d")],
            [{"light.c", "light.d"}],
            id="two levels, and two lights with none",
        ),
        pytest.param([on("light.a", brightness_pct=0), B], [], id="off by brightness"),
        pytest.param([on("light.a", color_name="red"), B], [], id="other data"),
        pytest.param([A, {**B, "action": "light.turn_off"}], [], id="other command"),
        pytest.param([A, DELAY, B], [], id="delay"),
        pytest.param([A, {"wait_template": "{{ x }}"}, B], [], id="wait"),
        pytest.param([A, {"condition": "device", "device_id": "x"}, B], [], id="condition"),
        pytest.param([A, "{{ x }}", B], [], id="template condition"),
        pytest.param([A, {**B, "enabled": False}], [], id="disabled action"),
        pytest.param([A, {**DELAY, "enabled": False}, B], [AB], id="disabled delay"),
        pytest.param([A, on("light.{{ x }}")], [], id="template"),
        pytest.param([on("light.a", "light.{{ x }}", "light.b")], [], id="partly a template"),
        pytest.param([on("all")], [], id="all"),
        pytest.param(
            [
                {
                    "action": "light.turn_on",
                    "target": {"area_id": "x", "entity_id": ["light.a", "light.b"]},
                }
            ],
            [],
            id="area",
        ),
        pytest.param([A, {"scene": "scene.x"}], [], id="scene"),
        pytest.param([A, {"parallel": [B, C]}], [{*AB, "light.c"}], id="parallel"),
        pytest.param([{"parallel": [{"sequence": [A]}, {"sequence": [B]}]}], [AB], id="parallel 2"),
        pytest.param([{"parallel": [{"sequence": [A, B]}, C]}], [AB], id="parallel sequence"),
        pytest.param(
            [{"choose": [{"conditions": [], "sequence": [A, B]}], "default": [A, C]}],
            [AB, {"light.a", "light.c"}],
            id="choose",
        ),
        pytest.param([{"if": [], "then": [A], "else": [B]}], [], id="branches are apart"),
        pytest.param([{"if": [], "then": [A, B]}], [AB], id="if"),
        pytest.param([A, {"if": [], "then": [NOTIFY]}, B], [AB], id="if between"),
        pytest.param([A, {"if": [], "then": [DELAY]}, B], [], id="delay in an if between"),
        pytest.param([{"repeat": {"count": 2, "sequence": [A, B, DELAY]}}], [AB], id="repeat"),
        pytest.param(None, [], id="nothing"),
    ],
)
def test_switched_together(actions: Any, expected: list[set[str]]) -> None:
    """Each rule for "together"."""
    assert set(switched_together(actions, RESOLVER)) == {frozenset(e) for e in expected}


def test_brightness_of_some() -> None:
    """The brightness is there only if some of the lights do not get it."""
    dim = on("light.a", brightness=115)
    assert switched_together([dim, B], RESOLVER) == {frozenset(AB): "45%"}
    assert switched_together([dim, on("light.b", brightness=115)], RESOLVER) == {
        frozenset(AB): None
    }


def test_candidates() -> None:
    """The common part of two sets counts; a part that the same automations switch does not."""
    abc, abd, xy = (frozenset(s) for s in ("abc", "abd", "xy"))
    found = candidates({"1": {abc}, "2": {abd}, "3": {xy, frozenset("xyz")}})
    assert found == [
        (frozenset("ab"), ["1", "2"]),
        (abc, ["1"]),
        (abd, ["2"]),
        (frozenset("xyz"), ["3"]),
    ]


@pytest.mark.parametrize(
    ("names", "expected"),
    [
        (["Outdoor - auto on", "Outdoor - auto off"], "Outdoor"),
        (["Cube On", "Cube Off"], "Cube"),
        (["Hall night on", "Hall night off"], "Hall night"),
        (["Turn on hall", "Turn off hall"], ""),
        (["Hall", "Desk"], ""),
        (["Hall on"], ""),
        ([], ""),
    ],
)
def test_common_name(names: list[str], expected: str) -> None:
    """A name for the group from the names of the automations."""
    assert common_name(names) == expected


async def _automations(hass: HomeAssistant, *automations: dict[str, Any]) -> None:
    config = [{"triggers": {"trigger": "event", "event_type": "x"}, **a} for a in automations]
    assert await async_setup_component(hass, "automation", {"automation": config})
    await hass.async_block_till_done()


async def _outdoor(hass: HomeAssistant) -> list[str]:
    """Two switches and a light, on and off in two automations, in two forms."""
    _, device = add_device(hass, "demo", "Relay")
    ids = ["switch.relay_a", "switch.relay_b", "light.tree"]
    for entity_id in ids:
        add_entity(hass, "demo", entity_id, device=device)
    registry = er.async_get(hass)
    await _automations(
        hass,
        {
            "id": "1",
            "alias": "Outdoor - auto on",
            "actions": [
                {"action": f"{e.split('.')[0]}.turn_on", "target": {"entity_id": e}} for e in ids
            ],
        },
        {
            "id": "2",
            "alias": "Outdoor - auto off",
            "actions": [
                {"action": "switch.turn_off", "target": {"entity_id": registry.async_get(e).id}}
                for e in reversed(ids[:2])
            ],
        },
    )
    return ids


async def _next(hass: HomeAssistant, client: Any) -> dict[str, Any]:
    await hass.async_block_till_done()
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=5))
    await hass.async_block_till_done()
    return (await client.receive_json())["event"]


async def test_suggestion(hass: HomeAssistant, hass_ws_client, hass_storage, group_setup) -> None:
    """Two switches that two automations switch: suggested, dismissed, restored, created."""
    relays = (await _outdoor(hass))[:2]
    entry = await setup_group_manager(hass)
    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": "group_manager/groups"})
    await client.receive_json()
    data = (await client.receive_json())["event"]
    assert data["errors"] == []
    [found] = data["suggestions"]
    assert [m["entity_id"] for m in found.pop("members")] == relays
    assert found == {
        "id": "switch:switch.relay_a,switch.relay_b",
        "domain": "switch",
        "name": "Outdoor",
        "uses": [
            {
                "entity_id": f"automation.outdoor_auto_{verb}",
                "name": f"Outdoor - auto {verb}",
                "edit_url": f"/config/automation/edit/{key}",
                "brightness": None,
            }
            for verb, key in (("off", 2), ("on", 1))
        ],
        "existing": None,
        "dismissed": False,
    }

    for dismissed in (True, False):
        await client.send_json_auto_id(
            {
                "type": "group_manager/suggestion/dismiss",
                "suggestion_id": found["id"],
                "dismissed": dismissed,
            }
        )
        event = (await client.receive_json())["event"]
        assert event["suggestions"][0]["dismissed"] is dismissed
        assert event["dismissed"] == [found["id"]] * dismissed
        assert (await client.receive_json())["success"]
        assert hass_storage[f"{DOMAIN}.dismissed"]["data"]["ids"] == [found["id"]] * dismissed
        # a reload reads the stored ones
        fresh = type(entry.runtime_data)(hass, [])
        await fresh.async_load()
        assert fresh.snapshot()["suggestions"][0]["dismissed"] is dismissed

    await client.send_json_auto_id(
        {
            "type": "group_manager/helper/create",
            "domain": "switch",
            "name": "Outdoor",
            "entities": relays,
        }
    )
    created = await client.receive_json()
    assert created["success"], created
    event = await _next(hass, client)
    assert event["suggestions"][0]["existing"] == f"helper:{created['result']['entry_id']}"


async def test_follows_automations(hass: HomeAssistant, hass_ws_client) -> None:
    """A changed automation refreshes the page."""
    await _outdoor(hass)
    await setup_group_manager(hass)
    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": "group_manager/groups"})
    await client.receive_json()
    assert (await client.receive_json())["event"]["suggestions"]
    with patch("homeassistant.config.load_yaml_config_file", return_value={"automation": []}):
        await hass.services.async_call("automation", "reload", blocking=True)
    assert (await _next(hass, client))["suggestions"] == []


async def test_automations_that_are_off(hass: HomeAssistant, hass_ws_client) -> None:
    """An automation that is off gives no suggestion, until it is on again."""
    await _outdoor(hass)
    await setup_group_manager(hass)
    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": "group_manager/groups"})
    await client.receive_json()
    before = (await client.receive_json())["event"]["suggestions"]
    assert before
    for service, expected in (("turn_off", []), ("turn_on", before)):
        await hass.services.async_call("automation", service, {"entity_id": "all"}, blocking=True)
        assert (await _next(hass, client))["suggestions"] == expected


async def test_follows_scripts(hass: HomeAssistant, hass_ws_client) -> None:
    """A script counts, with its own link, and a reload refreshes the page."""
    for entity_id in ("light.a", "light.b"):
        add_entity(hass, "demo", entity_id)
    area = ar.async_get(hass).async_create("Hall")
    for entity_id in ("light.a", "light.b"):
        er.async_get(hass).async_update_entity(entity_id, area_id=area.id)
    assert await async_setup_component(
        hass, "script", {"script": {"film": {"alias": "Film", "sequence": [A, B]}}}
    )
    await setup_group_manager(hass)
    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": "group_manager/groups"})
    await client.receive_json()
    [found] = (await client.receive_json())["event"]["suggestions"]
    assert found["name"] == "Hall"
    assert found["uses"] == [
        {
            "entity_id": "script.film",
            "name": "Film",
            "edit_url": "/config/script/edit/film",
            "brightness": None,
        }
    ]
    changed = {"script": {"film": {"alias": "Film", "sequence": [A]}}}
    with patch("homeassistant.config.load_yaml_config_file", return_value=changed):
        await hass.services.async_call("script", "reload", blocking=True)
    assert (await _next(hass, client))["suggestions"] == []


async def test_blueprint(hass: HomeAssistant) -> None:
    """A blueprint counts with its inputs filled in."""
    for entity_id in ("light.a", "light.b"):
        add_entity(hass, "demo", entity_id)
    blueprint = {
        "blueprint": {"name": "Lights", "domain": "automation", "input": {"lamps": None}},
        "triggers": {"trigger": "event", "event_type": "x"},
        "actions": [{"action": "light.toggle", "target": {"entity_id": Input("lamps")}}],
    }
    with patch("homeassistant.components.blueprint.models.yaml_util.load_yaml_dict") as load:
        load.return_value = blueprint
        assert await async_setup_component(
            hass,
            "automation",
            {
                "automation": {
                    "alias": "Hall",
                    "use_blueprint": {
                        "path": "x.yaml",
                        "input": {"lamps": ["light.a", "light.b"]},
                    },
                }
            },
        )
        await hass.async_block_till_done()
    entry = await setup_group_manager(hass)
    [found] = entry.runtime_data.snapshot()["suggestions"]
    assert found["id"] == "light:light.a,light.b"
    assert found["uses"][0]["edit_url"] is None  # no id: the editor cannot open it


async def test_one_failure_does_not_hide_the_rest(hass: HomeAssistant, caplog) -> None:
    """An automation that cannot be read is logged; a complete failure is an error on the page."""
    await _outdoor(hass)
    entry = await setup_group_manager(hass)
    real = switched_together
    calls = iter([True, False])

    def fail_once(*args: Any) -> Any:
        if next(calls):
            raise ValueError("bad")
        return real(*args)

    target = "custom_components.group_manager"
    with patch(f"{target}.suggestions.switched_together", side_effect=fail_once):
        data = entry.runtime_data.snapshot()
    assert len(data["suggestions"][0]["uses"]) == 1
    assert "Could not read the actions of automation." in caplog.text
    with patch(f"{target}.index.async_suggestions", side_effect=ValueError("bad")):
        data = entry.runtime_data.snapshot()
    assert data["suggestions"] == []
    assert data["errors"] == [{"source": "suggestions", "error": "bad"}]


async def test_separate_tiles_on_a_screen(hass: HomeAssistant) -> None:
    """The lights of one area on one page, if nothing has them all already."""
    areas = ar.async_get(hass)
    office, hall = (areas.async_create(name).id for name in ("Office", "Hall"))
    registry = er.async_get(hass)
    lights = {"a": office, "b": office, "c": office, "h": hall, "none": None, "none_2": None}
    for name, area in lights.items():
        add_entity(hass, "demo", f"light.{name}")
        registry.async_update_entity(f"light.{name}", area_id=area)
    for plug in ("switch.p", "switch.q"):
        add_entity(hass, "demo", plug)
        registry.async_update_entity(plug, area_id=office)
    add_entity(hass, "demo", "light.all", attributes={"entity_id": ["light.a", "light.b"]})
    registry.async_update_entity("light.all", area_id=office)

    def screen(name: str, *pages: list[str]) -> Screen:
        found = [
            Page(f"Page {n}", tiles=[x if "." in x else f"light.{x}" for x in page])
            for n, page in enumerate(pages, 1)
        ]
        return Screen(f"tessera:text.{name}", "tessera", name, "/t", pages=found)

    def found(*screens: Screen, groups: Any = (), others: Any = (), dismissed: Any = ()) -> Any:
        result = async_on_screens(hass, groups, set(dismissed), screens, others)
        return [([m["entity_id"][6:] for m in s["members"]], s) for s in result]

    # groups, other areas, no area, plugs and lights that are gone do not count
    desk = screen("Desk", ["a", "b", "h", "all", "none", "none_2", "gone", "switch.p", "switch.q"])
    [(members, suggestion)] = found(desk, screen("Wall", ["h"], ["b", "a"]))
    assert (members, suggestion["name"], suggestion["id"]) == (
        ["a", "b"],
        "Office",
        "light:light.a,light.b",
    )
    assert suggestion["screens"] == [
        {"name": "Desk", "page": "Page 1", "url": "/t"},
        {"name": "Wall", "page": "Page 2", "url": "/t"},
    ]
    assert (suggestion["uses"], suggestion["dismissed"]) == ([], False)
    [(_, suggestion)] = found(desk, dismissed=[suggestion["id"]])
    assert suggestion["dismissed"]

    # one light on each page is nothing; a group or an automation can have them all already
    assert found(screen("Pages", ["a"], ["b"]), Screen("d", "dashboard", "Home", "/")) == []
    members = [Member(f"light.{x}", x, "wifi", "demo") for x in "abc"]
    group = Group(
        id="g",
        source="helper",
        name="All",
        domain="light",
        mechanism="per_member",
        entity_id="light.all",
        members=members,
    )
    assert found(desk, groups=[group]) == []
    assert found(desk, others=[{"members": [{"entity_id": f"light.{x}"} for x in "ab"]}]) == []
    assert len(found(desk, others=[{"members": [{"entity_id": "light.a"}]}])) == 1
