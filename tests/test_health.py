"""The list of lights and switches: what is dead, what uses it, and what can replace it."""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import patch

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
import yaml

from custom_components.group_manager.const import DOMAIN
from custom_components.group_manager.health import Lamp, named_in, proposals, same_device
from homeassistant.config_entries import ConfigSubentryData
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.helpers.template import Template
from homeassistant.loader import async_get_integration
from homeassistant.util import dt as dt_util

from .conftest import add_device, add_entity, setup_group_manager


@pytest.mark.parametrize(
    ("config", "entities"),
    [
        ({"action": "light.turn_on", "target": {"entity_id": ["light.a", "switch.b"]}}, "ab"),
        ({"entity_id": "light.a, switch.b"}, "ab"),
        ({"trigger": "light.turned_on", "target": {"entity_id": "light.a"}}, "a"),
        ({"condition": "light.is_on", "service": "light.toggle"}, ""),
        ({"entities": {"light.a": "on", "sensor.x": "1"}}, "a"),
        ({"alias": "light.a", "name": "switch.b"}, ""),
        ({"value_template": "{{ is_state('light.a', 'on') and states.switch.b.state }}"}, "ab"),
        ({"content": "[[[ return states['light.a'].state ]]]"}, "a"),
        ({"message": "{{ 'light.a' }}"}, ""),
    ],
)
def test_named(config: Any, entities: str) -> None:
    """Names of actions, triggers and conditions are no entities."""
    ids = {"a": "light.a", "b": "switch.b"}
    assert named_in(config).entities == {ids[e] for e in entities}


def test_proposals() -> None:
    """The best first, with the reason."""
    now = dt_util.utcnow()
    before = now - timedelta(days=100)
    mac = frozenset({"0011223344556677"})
    old = Lamp("light.shelf_lamp", "Shelf", "den", "d1", "Maker E27", mac, before)
    others = [
        Lamp("light.model", "M", "den", "d2", "Maker E27", created=now),
        Lamp("light.other_room", "O", "attic", "d3", "Maker E27", created=now),
        Lamp("light.shelf_lamp_2", "Two", device_id="d4"),
        Lamp("light.named", " shelf", device_id="d5"),
        Lamp("light.same", "Same", device_id="d6", addresses=mac),
        Lamp("light.second", "Shelf", device_id="d1", addresses=mac),  # of the same device
        Lamp("light.shelf", "Nothing", device_id="d7"),
    ]
    assert proposals(old, others) == [
        ("light.same", "device"),
        ("light.named", "name"),
        ("light.shelf_lamp_2", "id"),
    ]
    assert proposals(old, others[:2]) == [("light.model", "model")]
    # the same words, but another number
    assert not proposals(Lamp("light.dimmable_light_3"), [Lamp("light.dimmable_light_10")])
    plug = Lamp("switch.plug_core_one_2")
    assert proposals(plug, [Lamp("switch.office_plug_core_one_2")])
    assert proposals(plug, [Lamp("switch.plug_core_one_2_2")])
    assert same_device(old, others[4]) is True
    assert same_device(old, Lamp("light.x", addresses=frozenset({"ffeeddccbbaa"}))) is False
    assert same_device(old, others[0]) is None


@pytest.fixture
async def index(hass: HomeAssistant, tmp_path: Path, group_setup: None) -> Any:
    """Lamps in each state, and a scene and an automation that use some."""
    hass.config.config_dir = str(tmp_path)
    registry = er.async_get(hass)
    for name in ("shelf", "sofa"):
        entry, device = add_device(hass, "demo", name)
        add_entity(hass, "demo", f"light.{name}", device=device, entry=entry)
    add_entity(hass, "demo", "light.away", state="unavailable")
    add_entity(hass, "demo", "light.orphan", state="unavailable", attributes={"restored": True})
    add_entity(hass, "demo", "switch.child_lock", state="unavailable")
    registry.async_update_entity("switch.child_lock", entity_category=EntityCategory.CONFIG)
    add_entity(hass, "demo", "switch.off_now")
    registry.async_update_entity("switch.off_now", disabled_by=er.RegistryEntryDisabler.USER)
    hass.states.async_remove("switch.off_now")
    scene = {
        "id": "s",
        "name": "Evening",
        "entities": {"light.old": {"state": "on", "friendly_name": "Shelf"}, "light.sofa": "on"},
        "metadata": {"light.only_here": {}},
    }
    (tmp_path / "scenes.yaml").write_text(yaml.safe_dump([scene]), encoding="utf-8")
    sofa = registry.async_get("light.sofa")
    automation = {
        "id": "a",
        "alias": "Night",
        "triggers": [{"trigger": "light.turned_on", "target": {"entity_id": sofa.id}}],
        "actions": [
            {"action": "switch.turn_off", "target": {"entity_id": "switch.off_now"}},
            {"action": "light.turn_off", "target": {"device_id": sofa.device_id}},
        ],
    }
    (tmp_path / "automations.yaml").write_text(yaml.safe_dump([automation]), encoding="utf-8")
    return (await setup_group_manager(hass)).runtime_data


async def _rows(index: Any) -> dict[str, dict[str, Any]]:
    return {r["entity_id"]: r for r in (await index.async_lights())["lights"]}


async def test_states(hass: HomeAssistant, index: Any) -> None:
    """Each state, what uses it, and what is a problem."""
    rows = await _rows(index)
    assert {e: (r["state"], r["problem"]) for e, r in rows.items()} == {
        "light.old": ("gone", True),
        "light.orphan": ("orphan", True),
        "light.away": ("unavailable", False),
        "light.shelf": ("ok", False),
        "light.sofa": ("ok", False),
        "switch.child_lock": ("unavailable", False),
        "switch.off_now": ("disabled", True),
    }
    old = rows["light.old"]
    assert old["name"] == "Shelf"
    assert old["uses"] == [
        {"kind": "scene", "key": "s", "name": "Evening", "url": "/config/scene/edit/s"}
    ]
    assert [u["kind"] for u in rows["light.sofa"]["uses"]] == ["automation", "scene"]
    assert rows["switch.child_lock"]["setting"]
    assert index.snapshot()["problems"] == 3


async def test_proposes(hass: HomeAssistant, index: Any) -> None:
    """The scene remembers the name."""
    er.async_get(hass).async_update_entity("light.shelf", name="Shelf")
    hass.states.async_set("light.shelf", "on", {"friendly_name": "Shelf"})
    rows = await _rows(index)
    assert rows["light.old"]["proposals"] == [{"entity_id": "light.shelf", "reason": "name"}]


async def test_since(hass: HomeAssistant, index: Any, hass_storage: dict[str, Any]) -> None:
    """It remembers the time across a restart, and asks after a week."""
    health = index.health
    since = (dt_util.utcnow() - timedelta(days=8)).isoformat()
    health._data["since"]["light.away"] = since
    # Home Assistant starts again: the state is new, and the light did not come back
    hass.states.async_remove("light.away")
    await hass.async_block_till_done()
    hass.states.async_set("light.away", "unavailable")
    await hass.async_block_till_done()
    row = (await _rows(index))["light.away"]
    assert (row["since"], row["longer"], row["problem"]) == (since, True, True)

    await health.async_keep(["light.away"], True)
    assert hass_storage[f"{DOMAIN}.health"]["data"]["keep"] == ["light.away"]
    row = (await _rows(index))["light.away"]
    assert (row["keep"], row["problem"]) == (True, False)
    # it comes back, so the answer is not valid the next time
    for state in ("on", "unavailable"):
        hass.states.async_set("light.away", state)
        await hass.async_block_till_done()
    row = (await _rows(index))["light.away"]
    assert (row["keep"], row["longer"]) == (False, False)
    assert row["since"] > since


async def test_history(hass: HomeAssistant, index: Any) -> None:
    """The first time, the history of Home Assistant knows since when."""
    now = dt_util.utcnow()
    rows = {
        "light.away": [("unavailable", 1), ("unavailable", 3), ("on", 4)],
        "light.orphan": [("unavailable", 1), ("unavailable", 9)],
    }

    def changes(_hass: Any, _start: Any, _end: Any, entity_id: str, *_: Any) -> Any:
        return {
            entity_id: [
                SimpleNamespace(state=s, last_changed=now - timedelta(days=d))
                for s, d in rows.get(entity_id, [])
            ]
        }

    async def run(job: Any) -> Any:
        return job()

    hass.config.components.add("recorder")
    recorder = SimpleNamespace(keep_days=10, async_add_executor_job=run)
    path = "homeassistant.components.recorder"
    with (
        patch(f"{path}.get_instance", return_value=recorder),
        patch(f"{path}.history.state_changes_during_period", changes),
    ):
        found = await _rows(index)
    assert dt_util.parse_datetime(found["light.away"]["since"]) == now - timedelta(days=3)
    assert not found["light.away"]["before"]
    orphan = found["light.orphan"]
    assert orphan["before"]
    assert orphan["longer"]


async def test_same_hardware(hass: HomeAssistant, index: Any) -> None:
    """A Zigbee lamp that is added again in another integration has the same address."""
    mac = "00:15:8d:00:01:02:03:04"
    for domain, name in (("deconz", "lamp_old"), ("zha", "lamp_new")):
        entry, device = add_device(
            hass,
            domain,
            name,
            connections={(dr.CONNECTION_ZIGBEE, mac)} if domain == "zha" else None,
        )
        add_entity(
            hass,
            domain,
            f"light.{name}",
            unique_id=f"{mac}-01-{domain}",
            device=device,
            entry=entry,
        )
    hass.states.async_set("light.lamp_old", "unavailable")
    await hass.async_block_till_done()
    health = index.health
    old, new = health.lamp("light.lamp_old"), health.lamp("light.lamp_new")
    assert same_device(old, new)
    rows = await _rows(index)
    assert rows["light.lamp_old"]["proposals"][0] == {
        "entity_id": "light.lamp_new",
        "reason": "device",
    }
    # also if it is not there any more
    er.async_get(hass).async_remove("light.lamp_old")
    await hass.async_block_till_done()
    assert same_device(health.lamp("light.lamp_old"), new)


async def test_ids_of_devices(hass: HomeAssistant, index: Any, tmp_path: Path) -> None:
    """A device id counts as an internal id where the entity id can take its place."""
    registry = er.async_get(hass)
    shelf, sofa = (registry.async_get(f"light.{n}").device_id for n in ("shelf", "sofa"))
    text = f"{{% if x %}}{shelf}{{% endif %}} {{% if y %}}{'0' * 32}{{% endif %}}"
    automations = [
        {"id": "t", "actions": [{"action": "light.toggle", "target": {"device_id": text}}]},
        {"id": "d", "actions": [{"action": "light.toggle", "target": {"device_id": sofa}}]},
        # no action for the light: the device stays
        {"id": "b", "triggers": [{"trigger": "device", "device_id": sofa, "type": "press"}]},
    ]
    path = tmp_path / "automations.yaml"
    path.write_text(yaml.safe_dump(automations), encoding="utf-8")
    result = await index.async_lights()
    found = {e: [u["key"] for u in uses] for e, uses in index.health.internal.items()}
    assert found == {"light.shelf": ["t"], "light.sofa": ["d"]} and result["internal"] == 2
    uses = {r["entity_id"]: [u["key"] for u in r["uses"]] for r in result["lights"]}
    assert "t" in uses["light.shelf"]
    items = {i["key"]: i for i in (await index.replacements.async_readable_preview())["items"]}
    assert items.keys() == {"t", "d"}
    new = items["t"]["after"]["actions"][0]["target"]["device_id"]
    assert new == text.replace(shelf, "{{ device_id('light.shelf') }}")
    # Home Assistant gives the same device for the two
    for x in (True, False):
        was, now = (
            Template(t, hass).async_render({"x": x, "y": False}, parse_result=False)
            for t in (text, new)
        )
        assert was == now == (shelf if x else "")


async def test_removed_remote(hass: HomeAssistant, index: Any) -> None:
    """A BILRESA remote that is not in Matter any more: only its settings are left."""

    def binding(title: str, node: int, target: str) -> ConfigSubentryData:
        data = {"node_id": node, "channel": 1, "target": target}
        return ConfigSubentryData(
            data=data, subentry_type="binding", title=title, unique_id=f"{node}:1"
        )

    both = [binding("Wheel · CH 1", n, "light.old") for n in (6, 36)]
    MockConfigEntry(domain="ikea_bilresa", subentries_data=both).add_to_hass(hass)

    async def found() -> list[tuple[str, str, bool]]:
        uses = (await _rows(index))["light.old"]["uses"]
        return [(u["name"], u["url"], "gone" in u) for u in uses if u["kind"] == "bilresa"]

    # Matter is not ready
    assert await found() == [("Wheel · CH 1", "/ikea-bilresa", False)] * 2
    node = f"deviceid_00000000000000AB-{36:016X}-MatterNodeDevice"
    add_device(hass, "matter", "Wheel 8", identifiers={("matter", node)})
    settings = "/config/integrations/integration/ikea_bilresa"
    assert await found() == [
        ("Wheel · CH 1", settings, True),
        ("Wheel 8 · CH 1", "/ikea-bilresa", False),
    ]
    # nothing to change on a remote that is gone
    preview = await index.replacements.async_preview("light.old", "light.sofa", "places", [])
    items = [i["name"] for i in preview["items"] if i["kind"] == "bilresa"]
    assert items == ["Wheel 8 · CH 1"]


async def test_only_options_of_helpers(hass: HomeAssistant, index: Any) -> None:
    """Group Manager does not read the settings of other integrations: they can have passwords."""
    for domain in ("threshold", "homekit"):
        await async_get_integration(hass, domain)
        MockConfigEntry(
            domain=domain,
            title=domain,
            data={"entity_id": "light.b"},
            options={"entity_id": "light.a"},
        ).add_to_hass(hass)
    found = [(use["name"], config) for use, config in index.health._entries([])]
    assert found == [("threshold", {"entity_id": "light.a"})]
