"""A group in place of its members, in the actions of automations and scripts."""

from __future__ import annotations

import copy
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
import yaml

from custom_components.group_manager.helpers_flow import async_create
from custom_components.group_manager.model import make_member
from custom_components.group_manager.suggestions import Resolver
from custom_components.group_manager.use_group import use_group
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component

from .conftest import add_device, add_entity, setup_group_manager

RESOLVER = Resolver(entity=lambda e: {"reg_a": "light.a"}.get(e, e), device=lambda _d: [])
GROUP = "light.outdoor"


def act(name: str, *entities: str, **data: Any) -> dict[str, Any]:
    """An action, as the editor writes it."""
    return {
        "action": name,
        "target": {"entity_id": list(entities)},
        **({"data": data} if data else {}),
    }


def on(*entities: str, **data: Any) -> dict[str, Any]:
    """A light.turn_on action."""
    return act("light.turn_on", *entities, **data)


def device(entity: str, **more: Any) -> dict[str, Any]:
    """A device action."""
    return {"type": "turn_on", "device_id": "d", "entity_id": entity, "domain": "light", **more}


A, B, C = on("light.a"), on("light.b"), on("light.c")
ALL = {"action": "light.turn_on", "target": {"entity_id": GROUP}}
NOTIFY = {"action": "notify.phone", "data": {"message": "x"}}
DELAY = {"delay": "00:00:05"}


@pytest.mark.parametrize(
    ("actions", "expected", "notes"),
    [
        pytest.param([A, B], [ALL], [], id="two actions"),
        pytest.param([on("light.a", "light.b")], [ALL], [], id="one action"),
        pytest.param([on("light.a, light.b")], [ALL], [], id="a text with commas"),
        pytest.param([device("reg_a"), B], [ALL], [], id="device action"),
        pytest.param(
            [device("reg_a", brightness_pct=45), device("light.b")],
            [{**ALL, "data": {"brightness_pct": 45}}],
            ["brightness"],
            id="brightness of one",
        ),
        pytest.param(
            [on("light.a", brightness=9), on("light.b", brightness=9)],
            [{**ALL, "data": {"brightness": 9}}],
            [],
            id="brightness of all",
        ),
        pytest.param([NOTIFY, A, NOTIFY, B], [NOTIFY, ALL, NOTIFY], [], id="a message between"),
        pytest.param([A, C, B], [ALL, C], [], id="another light between"),
        pytest.param([on("light.a", "light.c"), B], [C, ALL], [], id="also another light"),
        pytest.param(
            [act("homeassistant.turn_on", "light.a", "light.b", "switch.x")],
            [act("homeassistant.turn_on", "switch.x"), ALL],
            [],
            id="also a switch",
        ),
        pytest.param(
            [act("light.toggle", "light.a", "light.b")],
            [{**ALL, "action": "light.toggle"}],
            ["toggle"],
            id="toggle",
        ),
        pytest.param(
            [{**A, "alias": "Tree"}, {**B, "alias": "Door", "note": "why"}],
            [{**ALL, "alias": "Tree, Door", "note": "why"}],
            [],
            id="names stay",
        ),
        pytest.param([{"parallel": [A, B]}], [{"parallel": [ALL]}], [], id="parallel"),
        pytest.param(
            [{"if": [], "then": [A, B], "else": [A]}],
            [{"if": [], "then": [ALL], "else": [A]}],
            [],
            id="if",
        ),
        pytest.param(
            [{"choose": [{"conditions": [], "sequence": [A, B]}], "default": A}],
            [{"choose": [{"conditions": [], "sequence": [ALL]}], "default": A}],
            [],
            id="choose",
        ),
        pytest.param(
            [{"repeat": {"count": 2, "sequence": [A, B, DELAY]}}],
            [{"repeat": {"count": 2, "sequence": [ALL, DELAY]}}],
            [],
            id="repeat",
        ),
        pytest.param([A, B, DELAY, A, B], [ALL, DELAY, ALL], [], id="two times"),
    ],
)
def test_replaced(actions: Any, expected: Any, notes: list[str]) -> None:
    """The group takes the place of all its members."""
    before = {"actions": actions}
    saved = copy.deepcopy(before)
    used = use_group(before, GROUP, {"light.a", "light.b"}, RESOLVER)
    assert used.config == {"actions": expected}
    assert sorted(used.notes) == notes
    assert before == saved
    # and again: there is nothing left to do
    assert use_group(used.config, GROUP, {"light.a", "light.b"}, RESOLVER).places == 0


@pytest.mark.parametrize(
    "actions",
    [
        pytest.param([A], id="not all members"),
        pytest.param([A, DELAY, B], id="delay"),
        pytest.param([A, act("light.turn_off", "light.b")], id="other command"),
        pytest.param([A, act("light.turn_off", "light.a"), B], id="off between"),
        pytest.param([A, {"action": "script.x"}, B], id="a script between"),
        pytest.param([A, on("light.room"), B], id="another group of a member between"),
        pytest.param([A, {"action": "light.turn_on", "target": {"area_id": "x"}}, B], id="area"),
        pytest.param([on("light.a", brightness=9), on("light.b", brightness=200)], id="levels"),
        pytest.param([on("light.a", color_name="red"), B], id="other data"),
        pytest.param([A, on("{{ x }}"), B], id="template"),
        pytest.param([A, {**B, "enabled": False}], id="disabled"),
        pytest.param([A, {**B, "continue_on_error": True}], id="an error stops only one"),
        pytest.param([A, {**B, "response_variable": "x"}], id="unknown key"),
        pytest.param([act("switch.turn_on", "light.a", "light.b")], id="action of another domain"),
        pytest.param([{"if": [], "then": [A], "else": [B]}], id="branches"),
        pytest.param([{"enabled": False, "sequence": [A, B]}], id="disabled sequence"),
        pytest.param(None, id="nothing"),
    ],
)
def test_not_replaced(actions: Any) -> None:
    """What is not certain stays."""
    used = use_group({"actions": actions}, GROUP, {"light.a", "light.b"}, RESOLVER, {"light.room"})
    assert used.config == {"actions": actions}
    assert (used.places, used.actions) == (0, 0)


async def test_command(
    hass: HomeAssistant, hass_ws_client, group_setup: None, tmp_path: Path
) -> None:
    """The outdoor lights of the owner: what the panel gets for their group."""
    hass.config.config_dir = str(tmp_path)
    for entity_id in ("light.a", "light.b"):
        add_entity(hass, "demo", entity_id)
    base = {"triggers": [{"trigger": "event", "event_type": "x"}]}
    saved = [
        {"id": "1", "alias": "Auto on", **base, "actions": [on("light.a", brightness_pct=45), B]},
        {
            "id": "2",
            "alias": "Auto off",
            **base,
            "actions": [act("light.turn_off", "light.a", "light.b")],
        },
        {"id": "3", "alias": "Apart", **base, "actions": [A, {"action": "script.x"}, B]},
        {"id": "4", "alias": "Only one", **base, "actions": [A]},
    ]
    in_yaml = {"id": "5", "alias": "In YAML", **base, "actions": [A, B]}
    (tmp_path / "automations.yaml").write_text(yaml.safe_dump(saved), encoding="utf-8")
    with patch("homeassistant.components.blueprint.models.DomainBlueprints", autospec=True):
        config = {"automation": [*saved, in_yaml]}
        assert await async_setup_component(hass, "automation", config)
    entry_id = await async_create(
        hass, domain="light", name="Outdoor", entities=["light.a", "light.b"]
    )
    await hass.async_block_till_done()
    entry = await setup_group_manager(hass)
    [suggestion] = entry.runtime_data.snapshot()["suggestions"]
    assert suggestion["existing"] == f"helper:{entry_id}"
    assert {u["name"]: u["brightness"] for u in suggestion["uses"]} == {
        "Apart": None,
        "Auto off": None,
        "Auto on": "45%",
        "In YAML": None,
    }
    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": "group_manager/use_group", "group": "helper:x"})
    assert (await client.receive_json())["error"]["code"] == "not_found"
    await client.send_json_auto_id(
        {"type": "group_manager/use_group", "group": f"helper:{entry_id}"}
    )
    answer = await client.receive_json()
    assert answer["success"], answer
    items = {i["name"]: i for i in answer["result"]["items"]}
    assert {n: (i["change"], i["notes"], i["actions"]) for n, i in items.items()} == {
        "Apart": (False, ["apart"], 0),
        "Auto off": (True, [], 1),
        "Auto on": (True, ["brightness"], 2),
        "In YAML": (False, ["yaml"], 0),
    }
    assert items["Auto on"]["before"] == saved[0]
    assert items["Auto on"]["after"] == {
        **saved[0],
        "actions": [{**ALL, "data": {"brightness_pct": 45}}],
    }
    assert items["In YAML"]["url"] is None
    assert items["Auto on"]["brightness"] == "45%"


async def test_protocol_of_a_switch_shown_as_a_light(hass: HomeAssistant) -> None:
    """The light has the protocol of its switch, not the name of the helper."""
    _, device_entry = add_device(hass, "esphome", "Relay")
    add_entity(hass, "esphome", "switch.relay", device=device_entry)
    helper = MockConfigEntry(domain="switch_as_x", options={"entity_id": "switch.relay"})
    helper.add_to_hass(hass)
    add_entity(hass, "switch_as_x", "light.relay", device=device_entry, entry=helper)
    assert make_member(hass, "light.relay").protocol == "esphome"
    hass.config_entries.async_update_entry(helper, options={"entity_id": "switch.gone"})
    assert make_member(hass, "light.relay").protocol == "switch_as_x"
