"""Automations that make lights follow another light, and the suggestion for them."""

from __future__ import annotations

from typing import Any

import pytest

from custom_components.group_manager.follow import async_replaced, follow_of
from custom_components.group_manager.suggestions import Resolver
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component

from .conftest import add_entity, setup_group_manager
from .test_use_group import act

SOFA = "light.sofa"
KNOWN = {SOFA, "light.shelf", "switch.plug", "switch.lamp"}
RESOLVER = Resolver(
    entity=lambda e: {"reg_sofa": SOFA, "reg_plug": "switch.plug"}.get(
        e, e if e in KNOWN else None
    ),
    device=lambda _d: [],
)


def device(kind: str, entity: str, **more: Any) -> dict[str, Any]:
    """A device trigger or action, as the automation editor writes it."""
    return {"type": kind, "device_id": "x", "entity_id": entity, "domain": entity[:5], **more}


def state(to: Any, entity: Any = SOFA, **more: Any) -> dict[str, Any]:
    """A state trigger."""
    return {"trigger": "state", "entity_id": entity, "to": to, **more}


TURNED_ON = device("turned_on", "reg_sofa", trigger="device")
PLUG_ON = {**device("turn_on", "reg_plug"), "domain": "switch"}
LAMP_ON = act("switch.turn_on", "switch.lamp")


@pytest.mark.parametrize(
    ("config", "expected"),
    [
        pytest.param(
            {"triggers": [TURNED_ON], "conditions": [], "actions": [PLUG_ON, LAMP_ON]},
            (SOFA, "turn_on", {"switch.plug", "switch.lamp"}, True, set()),
            id="device",
        ),
        pytest.param(
            {
                "trigger": {"platform": "state", "entity_id": SOFA, "to": "off"},
                "action": act("light.turn_off", "light.shelf"),
            },
            (SOFA, "turn_off", {"light.shelf"}, True, set()),
            id="state, old names",
        ),
        pytest.param(
            {
                "triggers": [{"trigger": "light.turned_on", "target": {"entity_id": SOFA}}],
                "actions": [LAMP_ON],
            },
            (SOFA, "turn_on", {"switch.lamp"}, True, set()),
            id="light trigger",
        ),
        pytest.param(
            {"triggers": [state("on")], "actions": [LAMP_ON, act("light.turn_on", "light.gone")]},
            (SOFA, "turn_on", {"switch.lamp"}, True, {"light.gone"}),
            id="one is gone",
        ),
        *(
            pytest.param(
                {"triggers": [state("on")], "actions": [LAMP_ON], **more},
                (SOFA, "turn_on", {"switch.lamp"}, False, set()),
                id=name,
            )
            for name, more in {
                "condition": {"conditions": [{"condition": "sun"}]},
                "delay": {"actions": [{"delay": 5}, LAMP_ON]},
                "for": {"triggers": [state("on", **{"for": "00:01:00"})]},
                "area too": {
                    "actions": [LAMP_ON, {"action": "light.turn_on", "target": {"area_id": "x"}}]
                },
                "message": {"actions": [LAMP_ON, {"action": "notify.x"}]},
            }.items()
        ),
        pytest.param(
            {
                "triggers": [state("on")],
                "actions": [{**act("light.turn_on", "light.shelf"), "data": {"brightness": 9}}],
            },
            (SOFA, "turn_on", {"light.shelf"}, False, set()),
            id="own brightness",
        ),
        *(
            pytest.param({"triggers": [state("on")], "actions": [LAMP_ON], **more}, None, id=name)
            for name, more in {
                "opposite": {"actions": [act("switch.turn_off", "switch.lamp")]},
                "toggle": {"actions": [act("switch.toggle", "switch.lamp")]},
                "two directions": {"triggers": [state("on"), state("off")]},
                "every state": {"triggers": [state(None)]},
                "attribute": {"triggers": [state("on", attribute="x")]},
                "sensor": {"triggers": [state("on", "binary_sensor.x")]},
                "two leaders": {"triggers": [state("on", [SOFA, "light.shelf"])]},
                "blueprint": {"use_blueprint": {"path": "x"}},
                "nothing": {"actions": [{"action": "notify.x"}]},
                "itself": {"actions": [act("light.turn_on", SOFA)]},
                "broken": {"triggers": ["x"]},
            }.items()
        ),
    ],
)
def test_follow(config: dict[str, Any], expected: Any) -> None:
    """What starts it, and what then follows."""
    found = follow_of(config, RESOLVER)
    assert (
        found and (found.leader, found.verb, found.lights, found.exact, found.missing)
    ) == expected


def _automation(key: str, to: str, *actions: Any, **more: Any) -> dict[str, Any]:
    return {"id": key, "alias": key, "triggers": [state(to)], "actions": list(actions), **more}


async def test_suggestion(hass: HomeAssistant) -> None:
    """In place of a group of the plugs alone; it goes when the automations are off."""
    for entity_id in sorted(KNOWN):
        add_entity(hass, "demo", entity_id)
    off = act("switch.turn_off", "switch.plug", "switch.lamp")
    config = [
        _automation("on", "on", act("switch.turn_on", "switch.plug", "switch.lamp")),
        _automation("off", "off", off, act("light.turn_off", "light.gone")),
    ]
    assert await async_setup_component(hass, "automation", {"automation": config})
    index = (await setup_group_manager(hass)).runtime_data
    [found] = index.snapshot()["suggestions"]
    assert found["id"] == "follow:light.sofa:switch.lamp,switch.plug"
    assert found["follow"] == {
        "leader": SOFA,
        "name": SOFA,
        "replaces": ["automation.off", "automation.on"],
        "missing": ["light.gone"],
    }
    assert [u["entity_id"] for u in found["uses"]] == ["automation.off", "automation.on"]
    await index.async_dismiss(found["id"], True)
    assert index.snapshot()["suggestions"][0]["dismissed"]
    for entity_id in found["follow"]["replaces"]:
        await hass.services.async_call(
            "automation", "turn_off", {"entity_id": entity_id}, blocking=True
        )
    assert index.snapshot()["suggestions"] == []


async def test_replaced(hass: HomeAssistant) -> None:
    """The automations that are off, and did the work of a group before."""
    for entity_id in sorted(KNOWN):
        add_entity(hass, "demo", entity_id)
    config = [
        _automation("on", "on", act("switch.turn_on", "switch.plug")),
        _automation("off", "off", act("switch.turn_off", "switch.plug")),
        _automation("lamp", "off", act("switch.turn_off", "switch.lamp")),
    ]
    assert await async_setup_component(hass, "automation", {"automation": config})
    assert async_replaced(hass, SOFA, {"switch.plug"}) == []
    await hass.services.async_call("automation", "turn_off", {"entity_id": "all"}, blocking=True)
    assert async_replaced(hass, SOFA, {"switch.plug"}) == ["automation.off", "automation.on"]
    assert async_replaced(hass, "light.other", {"switch.plug"}) == []


@pytest.mark.parametrize(
    ("more", "replaces"),
    [({"conditions": [{"condition": "sun", "after": "sunset"}]}, []), (None, 0)],
)
async def test_not_the_same_as_a_group(hass: HomeAssistant, more: Any, replaces: Any) -> None:
    """A condition: the automations stay. Only one direction: an ordinary suggestion."""
    for entity_id in sorted(KNOWN):
        add_entity(hass, "demo", entity_id)
    plugs = ("switch.plug", "switch.lamp")
    config = [_automation("on", "on", act("switch.turn_on", *plugs), **(more or {}))]
    if more:
        config.append(_automation("off", "off", act("switch.turn_off", *plugs)))
    assert await async_setup_component(hass, "automation", {"automation": config})
    [found] = (await setup_group_manager(hass)).runtime_data.snapshot()["suggestions"]
    assert found["follow"]["replaces"] == replaces if more else "follow" not in found
