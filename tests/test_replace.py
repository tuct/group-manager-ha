"""Replace a switch with a light in automations, scenes and dashboards."""

from __future__ import annotations

from copy import deepcopy
from typing import Any

import pytest

from custom_components.group_manager.replace import Entities, replace

DESK = Entities(
    {"switch.desk": "light.desk", "switch.shelf": "light.shelf"},
    {"reg_old": "light.desk"},
    {"d": "switch.desk"},
    lambda target: {"switch.desk"} if target.get("area_id") == "office" else set(),
)
BACK = Entities(
    {"light.desk": "switch.desk", "light.shelf": "switch.shelf"}, {"reg_new": "switch.desk"}
)


def act(name: str, *entities: str, **more: Any) -> dict[str, Any]:
    """An action with entities as its target."""
    return {"action": name, "target": {"entity_id": list(entities)}, **more}


@pytest.mark.parametrize(
    ("old", "new"),
    [
        pytest.param(
            act("switch.turn_on", "switch.desk"), act("light.turn_on", "light.desk"), id="one"
        ),
        pytest.param(
            act("switch.toggle", "switch.desk", "switch.shelf"),
            act("light.toggle", "light.desk", "light.shelf"),
            id="all targets",
        ),
        pytest.param(
            {"service": "switch.turn_off", "entity_id": "switch.desk"},
            {"service": "light.turn_off", "entity_id": "light.desk"},
            id="old form",
        ),
        pytest.param(
            {"service": "switch.turn_off", "data": {"entity_id": "switch.desk, switch.shelf"}},
            {"service": "light.turn_off", "data": {"entity_id": "light.desk, light.shelf"}},
            id="comma list",
        ),
        pytest.param(
            {"trigger": "state", "entity_id": ["switch.desk"], "to": "on"},
            {"trigger": "state", "entity_id": ["light.desk"], "to": "on"},
            id="state trigger",
        ),
        pytest.param(
            {"trigger": "switch.turned_on", "target": {"entity_id": "switch.desk"}},
            {"trigger": "light.turned_on", "target": {"entity_id": "light.desk"}},
            id="trigger of the domain",
        ),
        pytest.param(
            {"condition": "switch.is_on", "target": {"entity_id": "switch.desk"}},
            {"condition": "light.is_on", "target": {"entity_id": "light.desk"}},
            id="condition of the domain",
        ),
        pytest.param(
            {"entities": {"switch.desk": {"state": "on"}}, "metadata": {"switch.desk": {}}},
            {"entities": {"light.desk": {"state": "on"}}, "metadata": {"light.desk": {}}},
            id="scene",
        ),
        pytest.param(
            {
                "type": "tile",
                "entity": "switch.desk",
                "tap_action": {
                    "action": "perform-action",
                    "perform_action": "switch.toggle",
                    "target": {"entity_id": "switch.desk"},
                },
            },
            {
                "type": "tile",
                "entity": "light.desk",
                "tap_action": {
                    "action": "perform-action",
                    "perform_action": "light.toggle",
                    "target": {"entity_id": "light.desk"},
                },
            },
            id="card",
        ),
        pytest.param(
            {"choose": [{"sequence": [{"parallel": [act("switch.turn_on", "switch.desk")]}]}]},
            {"choose": [{"sequence": [{"parallel": [act("light.turn_on", "light.desk")]}]}]},
            id="nested",
        ),
        pytest.param(
            {"trigger": "state", "entity_id": "switch.desk", "enabled": False},
            {"trigger": "state", "entity_id": "light.desk", "enabled": False},
            id="disabled",
        ),
    ],
)
def test_there_and_back(old: Any, new: Any) -> None:
    """The new entity everywhere, and the old one again."""
    before = deepcopy(old)
    result = replace(old, DESK)
    assert (result.config, result.changed, result.notes) == (new, True, set())
    assert old == before
    assert replace(new, BACK).config == old


LAMP = Entities({"light.old": "light.new"}, {"reg": "light.new"}, {"d": "light.old"})
PIN = Entities({}, {"reg": "light.old"}, {"d": "light.old"})


@pytest.mark.parametrize("domain", ["light", "switch"])
@pytest.mark.parametrize("entity_id", ["reg_old", "switch.desk"])
def test_device_steps(domain: str, entity_id: str) -> None:
    """A step of a device becomes a step that people can read, with the entity id."""
    new = f"{domain}.desk2"
    entities = Entities({"switch.desk": new}, {"reg_old": new})
    step = {"device_id": "d", "entity_id": entity_id, "domain": "switch"}

    def check(old: dict[str, Any], expected: dict[str, Any]) -> None:
        result = replace(step | old, entities)
        assert (result.config, result.changed, result.notes) == (expected, True, set())

    check(
        {"type": "turn_on", "alias": "On", "enabled": False, "metadata": {"secondary": False}},
        {"alias": "On", "enabled": False, **act(f"{domain}.turn_on", new)}
        | {"target": {"entity_id": new}},
    )
    check(
        {"trigger": "device", "type": "turned_off", "for": {"minutes": 2}, "id": "off"},
        {"trigger": "state", "entity_id": [new], "to": "off", "for": {"minutes": 2}, "id": "off"},
    )
    check(
        {"platform": "device", "type": "changed_states"},
        {"platform": "state", "entity_id": [new], "to": None},
    )
    check(
        {"condition": "device", "type": "is_on"},
        {"condition": "state", "entity_id": new, "state": "on"},
    )


@pytest.mark.parametrize(
    ("more", "verb", "data"),
    [
        ({"type": "turn_on", "brightness_pct": 40}, "turn_on", {"brightness_pct": 40}),
        ({"type": "brightness_increase"}, "turn_on", {"brightness_step_pct": 10}),
        ({"type": "brightness_decrease"}, "turn_on", {"brightness_step_pct": -10}),
        ({"type": "flash"}, "turn_on", {"flash": "short"}),
        ({"type": "flash", "flash": "long"}, "turn_on", {"flash": "long"}),
        ({"type": "toggle"}, "toggle", None),
    ],
)
def test_device_steps_of_lamps(more: dict[str, Any], verb: str, data: Any) -> None:
    """What only lights have."""
    step = {"device_id": "d", "entity_id": "reg", "domain": "light", **more}
    new = {"action": f"light.{verb}", "target": {"entity_id": "light.new"}}
    assert replace(step, LAMP).config == (new | {"data": data} if data else new)
    # the same lamp, only readable
    new["target"] = {"entity_id": "light.old"}
    assert replace(step, PIN).config == (new | {"data": data} if data else new)


def test_device_step_that_stays() -> None:
    """A switch cannot dim, and a type that is not known can do anything."""
    step = {"device_id": "d", "entity_id": "light.desk", "domain": "light"}
    for more in ({"type": "turn_on", "brightness_pct": 40}, {"type": "sing"}):
        result = replace(step | more, BACK)
        assert (result.changed, result.notes) == (False, {"action"})


def test_device_as_target() -> None:
    """The device has only this lamp, so its entity id takes the place of the device id."""
    step = {"action": "light.turn_on", "target": {"device_id": ["d", "e"]}, "data": {"flash": "x"}}
    assert replace(step, LAMP).config == step | {
        "target": {"device_id": ["e"], "entity_id": ["light.new"]}
    }
    assert replace(step, PIN).config["target"]["entity_id"] == ["light.old"]
    step = {"service": "light.turn_on", "device_id": "d", "entity_id": "light.x"}
    assert replace(step, LAMP).config == {
        "service": "light.turn_on",
        "entity_id": ["light.x", "light.new"],
    }
    # all its entities, a remote of the same device, and a step that stays
    for step in (
        {"action": "homeassistant.turn_on", "target": {"device_id": "d"}},
        {"trigger": "device", "device_id": "d", "domain": "mqtt", "type": "press"},
    ):
        assert not replace(step, LAMP).changed
    special = {"action": "switch.special", "target": {"device_id": "d"}}
    assert (r := replace(special, DESK)).config == special
    assert r.notes == {"action"}


ONE, TWO, GONE = "1" * 32, "2" * 32, "3" * 32


def by_device(template: str, action: str = "light.toggle") -> dict[str, Any]:
    """An action for the device that a template selects."""
    return {"action": action, "target": {"device_id": template}}


def test_device_in_a_template() -> None:
    """The template selects the same device, but with the entity id of its light."""
    pin = Entities({}, {"reg": "light.one"}, {ONE: "light.one", TWO: "light.two"})
    text = f"{{% if x=='a' %}}{ONE}{{% endif %}} {{% if x=='b' %}}{GONE}{{% endif %}}\n"
    other = act("light.toggle", "{% if x=='b' %}light.group{% endif %}")
    result = replace([by_device(text), other], pin)
    assert result.config == [by_device(text.replace(ONE, "{{ device_id('light.one') }}")), other]
    assert result.changed and not result.notes
    text = f"{{{{ '{ONE}' if x else \"{TWO}\" }}}}{{# {ONE} #}}"
    new = f"{{{{ device_id('light.one') if x else device_id('light.two') }}}}{{# {ONE} #}}"
    assert replace(by_device(text), pin).config == by_device(new)
    assert not replace(by_device(new), pin).changed
    for same in (
        {"variables": {"x": f"{{{{ '{ONE}' }}}}"}},  # it is not clear what this is for
        by_device(f"{{{{ 'a,{ONE}' }}}}"),
        by_device(f"{{% raw %}}{ONE}{{% endraw %}}"),
        by_device(f"{{{{ x }}}}{GONE}"),
    ):
        assert not replace(same, pin).changed


def test_replace_device_in_a_template() -> None:
    """Only if the new light has a device: a group has none."""
    step = by_device(f"{{% if x %}}{ONE}{{% endif %}}")
    readable = by_device("{% if x %}{{ device_id('light.one') }}{% endif %}")
    there = Entities(
        {"light.one": "light.two"}, {}, {ONE: "light.one"}, hardware={"light.two": TWO}
    )
    for old in (step, readable):
        new = by_device("{% if x %}{{ device_id('light.two') }}{% endif %}")
        assert replace(old, there).config == new
        group = replace(old, Entities({"light.one": "light.group"}, {}, {ONE: "light.one"}))
        assert (group.changed, group.notes, group.config) == (False, {"dynamic"}, old)
    plug = Entities({"switch.one": "switch.two"}, {}, {ONE: "switch.one"})
    assert not replace(step, plug).changed and not replace(step, plug).notes


def test_readable_changes_nothing_else() -> None:
    """Steps that have the entity id already stay as they are."""
    config = [act("light.turn_on", "light.old"), {"alias": "light.old", "x": "{{ 'light.old' }}"}]
    assert not replace(config, PIN).changed


@pytest.mark.parametrize(
    ("old", "new", "notes"),
    [
        pytest.param(
            act("switch.turn_on", "switch.desk", "switch.pump"),
            act("homeassistant.turn_on", "light.desk", "switch.pump"),
            set(),
            id="only some targets",
        ),
        pytest.param(
            act("homeassistant.turn_on", "switch.desk", "light.desk"),
            act("homeassistant.turn_on", "light.desk"),
            set(),
            id="both are targets",
        ),
        pytest.param(
            {
                "value_template": "{{ is_state('switch.desk', 'on') and states.switch.desk.state "
                "and states('switch.desk_2') }}"
            },
            {
                "value_template": "{{ is_state('light.desk', 'on') and states.light.desk.state "
                "and states('switch.desk_2') }}"
            },
            {"template"},
            id="template",
        ),
        pytest.param(
            {"action": "notify.phone", "data": {"message": "{{ states('switch.desk') }}"}},
            {"action": "notify.phone", "data": {"message": "{{ states('light.desk') }}"}},
            {"template"},
            id="template in another action",
        ),
        pytest.param(
            {"alias": "Turn switch.desk on", "entity_id": "switch.desk"},
            {"alias": "Turn switch.desk on", "entity_id": "light.desk"},
            {"text"},
            id="text",
        ),
    ],
)
def test_changed(old: Any, new: Any, notes: set[str]) -> None:
    """Changed, with something to say about it."""
    result = replace(old, DESK)
    assert (result.config, result.notes) == (new, notes)


@pytest.mark.parametrize(
    ("config", "notes"),
    [
        pytest.param(act("switch.turn_on", "switch.desk_2"), set(), id="another entity"),
        pytest.param(act("script.blink", "switch.desk"), {"action"}, id="script"),
        pytest.param(
            {"action": "script.blink", "data": {"lamp": "switch.desk"}}, {"action"}, id="data"
        ),
        pytest.param(act("switch.special", "switch.desk"), {"action"}, id="unknown action"),
        pytest.param(
            {
                "trigger": "switch.turned_on",
                "target": {"entity_id": ["switch.desk", "switch.pump"]},
            },
            {"mixed"},
            id="trigger with others",
        ),
        pytest.param(
            {"use_blueprint": {"path": "x", "input": {"lamp": "switch.desk"}}},
            {"blueprint"},
            id="blueprint",
        ),
        pytest.param(
            [{"variables": {"lamp": "switch.desk"}}, act("switch.turn_on", "{{ lamp }}")],
            {"dynamic"},
            id="template selects the target",
        ),
        pytest.param(
            [act("{{ 'switch.turn_on' }}", "switch.desk")], {"dynamic"}, id="template action"
        ),
        pytest.param(
            {"action": "switch.turn_off", "target": {"area_id": "office"}}, {"indirect"}, id="area"
        ),
        pytest.param(
            {"action": "light.turn_off", "target": {"area_id": "office"}}, {"reached"}, id="reached"
        ),
        pytest.param(
            {"action": "switch.turn_off", "target": {"area_id": "attic"}}, set(), id="other area"
        ),
        pytest.param(
            # homeassistant.turn_off would reach everything in the area
            {
                "action": "switch.turn_off",
                "target": {"area_id": "office", "entity_id": "switch.desk"},
            },
            {"indirect", "action"},
            id="area and entity",
        ),
    ],
)
def test_not_changed(config: Any, notes: set[str]) -> None:
    """What is not certain stays as it is: the old entity continues to work."""
    result = replace(config, DESK)
    assert (result.config, result.changed, result.notes) == (config, False, notes)


def test_back_with_brightness() -> None:
    """A switch has no brightness, so this action stays."""
    dimmed = act("light.turn_on", "light.desk", data={"brightness_pct": 50})
    result = replace(dimmed, BACK)
    assert (result.changed, result.notes, result.left) == (False, {"action"}, True)
