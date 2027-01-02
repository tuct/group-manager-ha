"""A group in place of its members, in the actions of automations and scripts."""

from __future__ import annotations

import copy
from typing import Any

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.group_manager.model import make_member
from custom_components.group_manager.suggestions import Resolver
from custom_components.group_manager.use_group import controls, use_group, use_in_templates
from homeassistant.core import HomeAssistant

from .conftest import add_device, add_entity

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
    used = use_group(
        {"actions": actions}, GROUP, {"light.a", "light.b"}, RESOLVER, around={"light.room"}
    )
    assert used.config == {"actions": actions}
    assert (used.places, used.actions) == (0, 0)


@pytest.mark.parametrize(
    ("actions", "expected", "extra"),
    [
        pytest.param([A], [ALL], {"light.b"}, id="one light"),
        pytest.param([A, DELAY, A], [ALL, DELAY, ALL], {"light.b"}, id="two times"),
        pytest.param(
            [A, DELAY, act("light.turn_off", "light.a")],
            [ALL, DELAY, act("light.turn_off", GROUP)],
            {"light.b"},
            id="on and off again",
        ),
        pytest.param([A, act("light.turn_off", "light.b")], None, set(), id="one on, one off"),
        pytest.param([A, B, act("light.turn_off", "light.a")], None, set(), id="all but one"),
        pytest.param([A, C], [ALL, C], {"light.b"}, id="another light stays"),
    ],
)
def test_some(actions: Any, expected: Any, extra: set[str]) -> None:
    """Actions for a part of the members, only if the user selects this."""
    members = {"light.a", "light.b"}
    used = use_group({"actions": actions}, GROUP, members, RESOLVER, modes=("some",))
    expected = [
        {**s, "target": {"entity_id": GROUP}} if s.get("target") == {"entity_id": [GROUP]} else s
        for s in expected or actions
    ]
    assert used.config == {"actions": expected}
    assert used.extra == extra


def test_controls_in_template() -> None:
    """A template that selects a device, or an entity by its registry id."""
    lamp, entry, other = "a" * 32, "b" * 32, "c" * 32
    resolver = Resolver(
        entity=lambda e: "light.a" if e == entry else None,
        device=lambda d: ["light.a"] if d == lamp else [],
    )
    for key, expected in ((lamp, True), (entry, True), (other, False)):
        actions = [
            {"action": "light.toggle", "target": {"device_id": f"{{% if x %}}{key}{{% endif %}}"}}
        ]
        assert controls(actions, {"light.a"}, resolver) is expected
        assert controls(actions, {"light.a"}, resolver, templates_only=True) is expected
    assert not controls([A], {"light.a"}, RESOLVER, templates_only=True)


LAMP, SPOT, BOTH = "a" * 32, "b" * 32, "c" * 32
DEVICES = {LAMP: ["light.a", "button.a"], SPOT: ["light.z"], BOTH: ["light.y", "light.z"]}
WITH_DEVICES = Resolver(
    entity=lambda e: None if len(e) == 32 else e, device=lambda d: DEVICES.get(d, [])
)


def pick(first: str, second: str) -> str:
    """A template that selects one of two targets, as for the buttons of a display."""
    return f"{{% if x=='one' %}}{first}{{% endif %}} {{% if x=='two' %}}{second}{{% endif %}}"


def by_device(text: str) -> dict[str, Any]:
    """An action for the device that a template selects."""
    return {"action": "light.toggle", "target": {"device_id": text}}


@pytest.mark.parametrize(
    ("actions", "expected"),
    [
        pytest.param([on(pick("light.a", "light.z"))], [on(pick(GROUP, "light.z"))], id="entity"),
        pytest.param(
            [by_device(pick(LAMP, SPOT))],
            [{"action": "light.toggle", "target": {"entity_id": pick(GROUP, "light.z")}}],
            id="device",
        ),
        pytest.param(
            [by_device(pick("{{ device_id('light.a') }}", "{{ device_id('light.z') }}"))],
            [{"action": "light.toggle", "target": {"entity_id": pick(GROUP, "light.z")}}],
            id="device of a light",
        ),
        pytest.param(
            [by_device("{{ device_id('light.a') if x else device_id('light.z') }}")],
            [
                {
                    "action": "light.toggle",
                    "target": {"entity_id": f"{{{{ '{GROUP}' if x else 'light.z' }}}}"},
                }
            ],
            id="device of a light in an expression",
        ),
        pytest.param(
            [by_device(pick("{{ device_id('light.a') }}", "x")), NOTIFY],
            None,
            id="an action after a device of a light",
        ),
        pytest.param(
            [{"if": [], "then": [NOTIFY, by_device(pick(LAMP, SPOT))]}],
            [
                {
                    "if": [],
                    "then": [
                        NOTIFY,
                        {"action": "light.toggle", "target": {"entity_id": pick(GROUP, "light.z")}},
                    ],
                }
            ],
            id="in a branch",
        ),
        pytest.param(
            [on("{{ {'one': 'light.a', 'two': 'light.a_2'}[x] }}")],
            [on(f"{{{{ {{'one': '{GROUP}', 'two': 'light.a_2'}}[x] }}}}")],
            id="a table",
        ),
        pytest.param([by_device(pick(LAMP, SPOT)), NOTIFY], None, id="an action after a device"),
        pytest.param([by_device(pick(LAMP, BOTH))], None, id="a device with two lights"),
        pytest.param([by_device(pick(LAMP, "d" * 32))], None, id="a device that is gone"),
        pytest.param([on(pick("light.a", "light.b"))], None, id="two members"),
        pytest.param([on("{{ 'light.a' if is_state('light.a', 'on') }}")], None, id="a state"),
        pytest.param([on("{{ 'light.a' if x == 'light.a' }}")], None, id="compared"),
        pytest.param([on("{{ {'light.a': 'light.z'}[x] }}")], None, id="a key"),
        pytest.param([on("{{ x }}", "light.a")], None, id="a list"),
        pytest.param([{**on(pick("light.a", "x")), "enabled": False}], None, id="disabled"),
        pytest.param([act("switch.turn_on", pick("light.a", "x"))], None, id="another domain"),
        pytest.param([A], None, id="no template"),
    ],
)
def test_templates(actions: Any, expected: Any) -> None:
    """Only a template where each id is a target gets the group."""
    before = copy.deepcopy(actions)
    # the editor writes one template as a text, not as a list
    for step in actions:
        ids = step.get("target", {}).get("entity_id")
        if isinstance(ids, list) and len(ids) == 1:
            step["target"]["entity_id"] = ids[0]
    config = {"actions": actions}
    used = use_in_templates(config, GROUP, {"light.a", "light.b"}, WITH_DEVICES)
    if expected is None:
        assert used.config is config
        assert not used.places
        return
    for step in expected:
        ids = step.get("target", {}).get("entity_id")
        if isinstance(ids, list):
            step["target"]["entity_id"] = ids[0]
    assert used.config == {"actions": expected}
    assert used.extra == {"light.b"}
    assert before is not actions


def test_group_of_one() -> None:
    """A group of one light: nothing else follows, so it is a use of all members."""
    assert use_group({"actions": [A]}, GROUP, {"light.a"}, RESOLVER).config == {"actions": [ALL]}


@pytest.mark.parametrize(
    ("actions", "expected"),
    [
        ([A], True),
        ([device("reg_a")], True),
        ([{"action": "script.x", "data": {"lamp": "light.a"}}], True),
        ([on("{{ 'light.a' if x else 'light.z' }}")], True),
        ([on("light.a_2")], False),
        ([{"condition": "state", "entity_id": "light.a", "state": "on"}], False),
        ([{"if": [{"condition": "x", "entity_id": "light.a"}], "then": [C]}], False),
        ([{"action": "notify.x", "data": {"message": "{{ states('light.a') }}"}}], False),
        ([{**A, "enabled": False}], False),
    ],
)
def test_controls(actions: Any, expected: bool) -> None:
    """What names a light to control it, and not to ask for its state."""
    assert controls(actions, {"light.a"}, RESOLVER) is expected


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
