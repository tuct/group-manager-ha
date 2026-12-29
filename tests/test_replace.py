"""Replace a switch with a light in automations, scenes and dashboards."""

from __future__ import annotations

from copy import deepcopy
from typing import Any

import pytest

from custom_components.group_manager.replace import Entities, replace

DESK = Entities(
    {"switch.desk": "light.desk", "switch.shelf": "light.shelf"},
    {"reg_old": "reg_new"},
    lambda target: {"switch.desk"} if target.get("area_id") == "office" else set(),
)
BACK = Entities(
    {"light.desk": "switch.desk", "light.shelf": "switch.shelf"}, {"reg_new": "reg_old"}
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
            {"type": "turn_on", "device_id": "d", "entity_id": "reg_old", "domain": "switch"},
            {"type": "turn_on", "device_id": "d", "entity_id": "reg_new", "domain": "light"},
            id="device action",
        ),
        pytest.param(
            {
                "trigger": "device",
                "type": "turned_on",
                "device_id": "d",
                "entity_id": "reg_old",
                "domain": "switch",
            },
            {
                "trigger": "device",
                "type": "turned_on",
                "device_id": "d",
                "entity_id": "reg_new",
                "domain": "light",
            },
            id="device trigger",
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
