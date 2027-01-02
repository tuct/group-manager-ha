"""Replace, swap and remove lights and switches, with the real integrations."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import patch

import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    MockModule,
    MockPlatform,
    mock_config_flow,
    mock_integration,
    mock_platform,
)
import yaml

from custom_components.group_manager.helpers_flow import HelperError, async_create
from homeassistant.components.light import ColorMode, LightEntity
from homeassistant.components.sensor import SensorEntity
from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigFlow
from homeassistant.core import HomeAssistant
from homeassistant.helpers import (
    area_registry as ar,
    device_registry as dr,
    entity_registry as er,
    label_registry as lr,
)
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.setup import async_setup_component

from .conftest import add_entity, setup_group_manager, tessera

LAMPS = ("old", "new", "couch")
PLUGS = ("left", "right")


class Base:
    """An entity of a device, which remembers what it got."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, name: str, kind: str) -> None:
        self.log: list[str] = []
        self._attr_unique_id = f"{name}-{kind}"
        self._attr_is_on = False
        self._attr_device_info = DeviceInfo(
            identifiers={("shop", name)}, name=name.capitalize(), manufacturer="Shop", model=kind
        )

    async def async_turn_on(self, **_: Any) -> None:
        """Turn on."""
        self.log.append("on")
        self._attr_is_on = True
        self.async_write_ha_state()

    async def async_turn_off(self, **_: Any) -> None:
        """Turn off."""
        self.log.append("off")
        self._attr_is_on = False
        self.async_write_ha_state()


class Lamp(Base, LightEntity):
    """A lamp."""

    _attr_name = None
    _attr_supported_color_modes = {ColorMode.ONOFF}  # noqa: RUF012 - as Home Assistant has it
    _attr_color_mode = ColorMode.ONOFF


class Plug(Base, SwitchEntity):
    """A plug."""

    _attr_name = None


class Power(Base, SensorEntity):
    """The power sensor of a plug."""

    _attr_name = "Power"
    _attr_native_value = 1


def act(name: str, *entities: str) -> dict[str, Any]:
    """An action."""
    return {"action": name, "target": {"entity_id": list(entities)}}


class Home:
    """The home, its files, and the panel that saves them."""

    def __init__(self, hass: HomeAssistant, folder: Path) -> None:
        self.hass, self.folder = hass, folder
        self.hardware: dict[str, Any] = {n: Lamp(n, "lamp") for n in LAMPS}
        self.hardware |= {n: Plug(n, "plug") for n in PLUGS}
        self.power = [Power(n, "power") for n in PLUGS]
        self.index: Any = None

    async def start(self) -> None:
        """Set up the lamps and plugs."""
        hass = self.hass

        async def setup(hass: HomeAssistant, entry: Any) -> bool:
            await hass.config_entries.async_forward_entry_setups(
                entry, ["light", "switch", "sensor"]
            )
            return True

        mock_integration(hass, MockModule("shop", async_setup_entry=setup))
        mock_platform(hass, "shop.config_flow", None)

        class Flow(ConfigFlow):
            """Home Assistant wants one."""

            VERSION = 1

        for domain, kind in (("light", Lamp), ("switch", Plug), ("sensor", Power)):
            entities = [e for e in (*self.hardware.values(), *self.power) if isinstance(e, kind)]

            async def add(_hass: Any, _entry: Any, add: Any, entities: Any = entities) -> None:
                add(entities)

            mock_platform(hass, f"shop.{domain}", MockPlatform(async_setup_entry=add))
        entry = MockConfigEntry(domain="shop")
        entry.add_to_hass(hass)
        with mock_config_flow("shop", Flow):
            assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        self.index = (await setup_group_manager(hass)).runtime_data

    def write(self, domain: str, content: Any) -> None:
        """Write a file."""
        text = yaml.safe_dump(content, sort_keys=False)
        (self.folder / f"{domain}s.yaml").write_text(text, encoding="utf-8")

    def read(self, domain: str) -> Any:
        """The first one in a file."""
        text = (self.folder / f"{domain}s.yaml").read_text(encoding="utf-8")
        return yaml.safe_load(text)[0]

    def save(self, result: dict[str, Any]) -> None:
        """Save as the panel does: only what did not change in between."""
        for item in result["items"]:
            if item["after"] is not None:
                assert self.read(item["kind"]) == item["before"]
                self.write(item["kind"], [item["after"]])

    async def turn_on(self, entity_id: str) -> list[str]:
        """Turn on an id; the hardware that got it."""
        for thing in self.hardware.values():
            thing.log.clear()
        domain = entity_id.split(".", maxsplit=1)[0]
        await self.hass.services.async_call(
            domain, "turn_on", {"entity_id": entity_id}, blocking=True
        )
        await self.hass.async_block_till_done()
        return [name for name, thing in self.hardware.items() if "on" in thing.log]

    def members(self, group_id: str) -> list[str]:
        """The members of a group, as they are saved."""
        groups = self.index.replacements._all_members()
        return next(g["stored"] for g in groups if g["id"] == group_id)


@pytest.fixture
async def home(hass: HomeAssistant, tmp_path: Path, group_setup: None) -> Home:
    """Lamps and plugs."""
    hass.config.config_dir = str(tmp_path)
    assert await async_setup_component(hass, "homeassistant", {})
    made = Home(hass, tmp_path)
    await made.start()
    return made


async def _die(home: Home, name: str) -> None:
    home.hardware[name]._attr_available = False
    home.hardware[name].async_write_ha_state()
    await home.hass.async_block_till_done()


def _groups(preview: dict[str, Any]) -> dict[str, list[str]]:
    return {g["name"]: g["after"] for g in preview["groups"]}


async def _places(home: Home) -> tuple[str, str]:
    """An own group, a helper, a scene and an automation with the old lamp."""
    hass, registry = home.hass, er.async_get(home.hass)
    own = await home.index.own.async_create(name="Own", entities=["light.old", "light.couch"])
    old = registry.async_get("light.old")
    helper = await async_create(
        hass, domain="light", name="Helper", entities=["light.old", "light.new"]
    )
    home.write("scene", [{"id": "s", "name": "S", "entities": {"light.old": "on"}}])
    device = {"device_id": old.device_id, "domain": "light", "entity_id": old.id}
    home.write(
        "automation",
        [
            {
                "id": "a",
                "alias": "A",
                "triggers": [{"trigger": "device", "type": "turned_on", **device}],
                "actions": [act("light.turn_on", "light.old", "light.couch")],
            }
        ],
    )
    return f"own:{own}", f"helper:{helper}"


async def test_places(home: Home) -> None:
    """The new lamp in each place, and back."""
    own, helper = await _places(home)
    change = home.index.replacements
    before = home.read("automation")
    preview = await change.async_preview("light.old", "light.new")
    assert (preview["how"], preview["same"]) == ("places", None)
    assert preview["no_id"] == "Old still works with this ID"
    # each light only one time
    assert _groups(preview) == {"Own": ["light.new", "light.couch"], "Helper": ["light.new"]}
    assert {i["key"] for i in preview["items"]} == {"a", "s"}
    assert home.read("automation") == before
    result = await change.async_start("light.old", "light.new", "places", [], [])
    home.save(result)
    assert home.members(own) == ["light.new", "light.couch"]
    assert home.members(helper) == ["light.new"]
    assert home.read("scene")["entities"] == {"light.new": "on"}
    automation = home.read("automation")
    # no id of the hardware is left
    assert automation["triggers"] == [{"trigger": "state", "entity_id": ["light.new"], "to": "on"}]
    assert automation["actions"] == [act("light.turn_on", "light.new", "light.couch")]
    assert home.hass.states.get("light.group_own").attributes["entity_id"] == [
        "light.new",
        "light.couch",
    ]
    assert await home.turn_on("light.group_helper") == ["new"]

    shown = await change.async_revert_preview(result["record"])
    assert _groups(shown)["Helper"] == ["light.old", "light.new"]
    home.save(await change.async_revert(result["record"]))
    assert home.read("automation") == before
    assert home.members(own) == ["light.old", "light.couch"]
    assert home.members(helper) == ["light.old", "light.new"]
    await change.async_forget(result["record"])
    assert change.snapshot() == []


async def test_by_hand(home: Home) -> None:
    """A screen: the steps, and after Undo only what the user changed to the new lamp."""
    await _places(home)
    change = home.index.replacements
    tessera(home.hass, "Hall", ["light.old"], ["light.old"])
    result = await change.async_start("light.old", "light.new", "places", [], [])
    [hall] = [i for i in result["items"] if i["steps"]]
    assert (hall["kind"], hall["manual"], hall["change"]) == ("tessera", True, False)
    assert [s["place"] for s in hall["steps"]] == ["Page 1", "Page 2"]
    # the new lamp on one page, a group on the other one
    tessera(home.hass, "Hall", ["light.new"], ["light.group_own"])
    [hall] = [i for i in (await change.async_revert(result["record"]))["items"] if i.get("steps")]
    assert hall["steps"] == [{"place": "Page 1", "old": "light.new", "new": "light.old"}]


async def test_skip(home: Home) -> None:
    """A place that the user does not select stays."""
    own, helper = await _places(home)
    change = home.index.replacements
    result = await change.async_start("light.old", "light.new", "places", [], [own, "automation:a"])
    assert [i["key"] for i in result["items"]] == ["s"]
    assert home.members(own) == ["light.old", "light.couch"]
    assert home.members(helper) == ["light.new"]


async def test_takes_over(home: Home) -> None:
    """Area, name, and the labels, icon and aliases; and back."""
    hass, registry = home.hass, er.async_get(home.hass)
    area = ar.async_get(hass).async_create("Den").id
    label = lr.async_get(hass).async_create("Warm").label_id
    registry.async_update_entity("light.old", name="Reading", icon="mdi:lamp", labels={label})
    registry.async_update_entity("light.old", area_id=area)
    registry.async_update_entity("light.old", aliases=["Book lamp"])
    await hass.async_block_till_done()
    change = home.index.replacements
    preview = await change.async_preview("light.old", "light.new", "places")
    assert preview["take"] == ["area", "name", "labels"]
    result = await change.async_start("light.old", "light.new", "places", preview["take"], [])
    await hass.async_block_till_done()
    new = registry.async_get("light.new")
    assert (new.name, new.icon, new.labels) == ("Reading", "mdi:lamp", {label})
    assert "Book lamp" in new.aliases
    assert change._health.lamp("light.new").area_id == area
    await change.async_revert(result["record"])
    new = registry.async_get("light.new")
    assert (new.name, new.icon, new.labels) == (None, None, set())
    assert change._health.lamp("light.new").area_id is None


@pytest.mark.parametrize("gone", [False, True])
async def test_old_id(home: Home, gone: bool) -> None:
    """The same lamp again: it gets its old id, and only places with the present id change."""
    hass, registry = home.hass, er.async_get(home.hass)
    own, helper = await _places(home)
    new = registry.async_get("light.new")
    if gone:
        registry.async_remove("light.old")
        await hass.async_block_till_done()
    else:
        await _die(home, "old")
    home.write("scene", [{"id": "s", "name": "S", "entities": {"light.new": "on"}}])
    change = home.index.replacements
    preview = await change.async_preview("light.old", "light.new", "id")
    assert preview["no_id"] is None
    assert preview["old_moves"] == (None if gone else "light.old_old")
    result = await change.async_start("light.old", "light.new", "id", [], [])
    await hass.async_block_till_done()
    home.save(result)
    assert registry.async_get("light.old").id == new.id
    assert (registry.async_get("light.old_old") is None) is gone
    assert home.members(own) == ["light.old", "light.couch"]
    assert home.members(helper) == ["light.old"]
    assert home.read("scene")["entities"] == {"light.old": "on"}
    assert home.read("automation")["triggers"][0]["entity_id"] == ["light.old"]
    assert await home.turn_on("light.old") == ["new"]
    assert sorted(await home.turn_on("light.group_own")) == ["couch", "new"]

    home.save(await change.async_revert(result["record"]))
    await hass.async_block_till_done()
    assert registry.async_get("light.new").id == new.id
    assert (registry.async_get("light.old") is None) is gone
    assert home.members(helper) == ["light.old", "light.new"]


async def test_not_possible(home: Home) -> None:
    """What the page must explain."""
    change = home.index.replacements
    for old, new, text in (
        ("light.old", "light.old", "different"),
        ("light.old", "light.nothing", "does not exist"),
        ("light.old", "switch.left", "Show the switch as a light"),
    ):
        with pytest.raises(HelperError, match=text):
            await change.async_preview(old, new)
    with pytest.raises(HelperError, match="still works"):
        await change.async_start("light.old", "light.new", "id", [], [])
    # a switch group cannot contain the light
    await async_create(home.hass, domain="switch", name="Plugs", entities=["switch.left"])
    preview = await change.async_preview("switch.left", "light.new")
    assert preview["no_id"] == "A light and a switch cannot have the same entity ID"
    assert preview["groups"] == []
    assert [(i["kind"], i["manual"]) for i in preview["items"]] == [("group", True)]


async def _plugs(home: Home) -> str:
    """Two plugs with each other's id, and what uses them."""
    registry = er.async_get(home.hass)
    left = registry.async_get("switch.left")
    own = await home.index.own.async_create(name="Own", entities=["switch.left", "light.couch"])
    sensor = registry.async_get("sensor.left_power")
    home.write(
        "automation",
        [
            {
                "id": "a",
                "alias": "A",
                "triggers": [{"trigger": "state", "entity_id": sensor.id}],
                "actions": [
                    act("switch.turn_on", "switch.left"),
                    {"action": "switch.turn_off", "target": {"device_id": left.device_id}},
                ],
            }
        ],
    )
    return f"own:{own}"


async def test_swap(home: Home) -> None:
    """Each id switches the other plug, and everything that uses an id stays."""
    hass, registry, devices = home.hass, er.async_get(home.hass), dr.async_get(home.hass)
    own = await _plugs(home)
    before = home.read("automation")
    change = home.index.replacements
    preview = await change.async_swap_preview("switch.left", "switch.right")
    assert [(p["one"]["entity_id"], p["two"]["entity_id"]) for p in preview["pairs"]] == [
        ("switch.left", "switch.right"),
        ("sensor.left_power", "sensor.right_power"),
    ]
    assert preview["alone"] == []
    assert await home.turn_on("switch.left") == ["left"]
    result = await change.async_swap("switch.left", "switch.right")
    await hass.async_block_till_done()
    home.save(result)
    assert await home.turn_on("switch.left") == ["right"]
    assert await home.turn_on("switch.right") == ["left"]
    assert home.members(own) == ["switch.left", "light.couch"]
    assert sorted(await home.turn_on("light.group_own")) == ["couch", "right"]
    assert registry.async_get("sensor.left_power").unique_id == "right-power"
    device = devices.async_get(registry.async_get("switch.left").device_id)
    assert (device.identifiers, device.name_by_user) == ({("shop", "right")}, "Left")
    assert hass.states.get("switch.left").attributes["friendly_name"] == "Left"
    automation = home.read("automation")
    assert automation["triggers"][0]["entity_id"] == "sensor.left_power"
    assert automation["actions"][1]["target"] == {"entity_id": ["switch.left"]}

    home.save(await change.async_revert(result["record"]))
    await hass.async_block_till_done()
    assert await home.turn_on("switch.left") == ["left"]
    assert await home.turn_on("switch.right") == ["right"]
    assert home.read("automation") == before
    assert home.members(own) == ["switch.left", "light.couch"]
    assert hass.states.get("switch.left").attributes["friendly_name"] == "Left"


async def test_swap_shown_as_lights(home: Home) -> None:
    """The lights of the two plugs change too."""
    hass = home.hass
    for name in PLUGS:
        result = await home.index.show_as.async_start([f"switch.{name}"], [])
        assert result["lights"] == {f"switch.{name}": f"light.{name}"}
    await hass.async_block_till_done()
    change = home.index.replacements
    preview = await change.async_swap_preview("light.left", "light.right")
    assert len(preview["pairs"]) == 3
    result = await change.async_swap("light.left", "light.right")
    await hass.async_block_till_done()
    assert await home.turn_on("light.left") == ["right"]
    assert await home.turn_on("light.right") == ["left"]
    await change.async_revert(result["record"])
    await hass.async_block_till_done()
    assert await home.turn_on("light.left") == ["left"]


@pytest.mark.parametrize("steps", [0, 1, 2, 3, 4, 5])
async def test_stop_in_the_middle(home: Home, steps: int) -> None:
    """Home Assistant stops after any step: the next start completes the swap."""
    own = await _plugs(home)
    change = home.index.replacements
    rename, done = change._async_rename, []

    async def stop(old: str, new: str) -> None:
        if len(done) == steps:
            raise RuntimeError("stop")
        done.append(old)
        await rename(old, new)

    with patch.object(change, "_async_rename", stop), pytest.raises(RuntimeError):
        await change.async_swap("switch.left", "switch.right")
    await home.hass.async_block_till_done()
    await change.async_resume()
    await home.hass.async_block_till_done()
    assert await home.turn_on("switch.left") == ["right"]
    assert await home.turn_on("switch.right") == ["left"]
    assert home.members(own) == ["switch.left", "light.couch"]
    assert not any(r["running"] for r in change._records.values())
    registry = er.async_get(home.hass)
    assert not [e for e in registry.entities if "group_manager_" in e]


async def test_readable(home: Home) -> None:
    """Internal ids become entity ids, and nothing else changes."""
    await _plugs(home)
    change = home.index.replacements
    assert (await home.index.async_lights())["internal"] == 1
    preview = await change.async_readable_preview()
    assert [i["key"] for i in preview["items"]] == ["a"]
    home.save(await change.async_readable([]))
    automation = home.read("automation")
    assert automation["triggers"] == [{"trigger": "state", "entity_id": "sensor.left_power"}]
    assert (await home.index.async_lights())["internal"] == 0


async def test_remove(home: Home) -> None:
    """Dead ones go out of groups and scenes, and out of Home Assistant if nothing makes them."""
    hass, registry = home.hass, er.async_get(home.hass)
    own, _ = await _places(home)
    alone = await home.index.own.async_create(name="Alone", entities=["light.old"])
    change = home.index.replacements
    with pytest.raises(HelperError, match="available again"):
        await change.async_remove_preview(["light.old"])
    await _die(home, "old")
    add_entity(hass, "demo", "light.orphan", state="unavailable", attributes={"restored": True})
    scene = {"light.old": "on", "light.couch": "on", "light.orphan": "off"}
    home.write("scene", [{"id": "s", "name": "S", "entities": scene}])
    both = ["light.old", "light.orphan"]
    preview = await change.async_remove_preview(both)
    assert {e["entity_id"]: e["deletes"] for e in preview["entities"]} == {
        "light.old": False,  # its integration would make it again
        "light.orphan": True,
    }
    assert _groups(preview) == {"Own": ["light.couch"], "Helper": ["light.new"]}
    assert {(x["kind"], x["key"]) for x in preview["left"]} == {
        ("group", f"own:{alone}"),
        ("automation", "a"),
    }
    result = await change.async_remove(both)
    home.save(result)
    assert home.read("scene")["entities"] == {"light.couch": "on"}
    assert home.members(own) == ["light.couch"]
    assert registry.async_get("light.old")
    assert registry.async_get("light.orphan") is None
    home.save(await change.async_revert(result["record"]))
    assert home.members(own) == ["light.old", "light.couch"]
    assert home.read("scene")["entities"] == scene


async def test_websocket(home: Home, hass_ws_client: Any) -> None:
    """The commands of the page."""
    await _places(home)
    await _die(home, "old")
    client = await hass_ws_client(home.hass)

    async def ask(command: str, **more: Any) -> Any:
        await client.send_json_auto_id({"type": f"group_manager/{command}", **more})
        return await client.receive_json()

    listed = (await ask("lights"))["result"]["lights"]
    assert "light.old" in [x["entity_id"] for x in listed]
    listed = (await ask("lights/keep", entities=["light.old"], keep=True))["result"]["lights"]
    assert next(x for x in listed if x["entity_id"] == "light.old")["keep"]
    change = {"kind": "replace", "entities": ["light.old", "light.new"]}
    assert (await ask("lights/change", step="preview", **change))["result"]["how"] == "places"
    started = await ask("lights/change", step="start", how="id", take=[], **change)
    record = started["result"]["record"]
    assert (await ask("lights"))["result"]["undo"][0]["record"] == record
    assert (await ask("lights/change", step="revert", record=record))["success"]
    assert (await ask("lights/change", step="forget", record=record))["success"]
    error = await ask("lights/change", step="revert", record=record)
    assert "cannot undo" in error["error"]["message"]
    for kind in ("swap", "remove", "readable"):
        entities = {"swap": ["light.new", "light.couch"], "remove": ["light.old"]}.get(kind, [])
        answer = await ask("lights/change", step="preview", kind=kind, entities=entities)
        assert answer["success"], answer


def _watch(home: Home, *more: Any) -> dict[str, Any]:
    """An automation that names the power sensor of the left plug in each way."""
    entry = er.async_get(home.hass).async_get("sensor.left_power")
    step = {"trigger": "device", "domain": "sensor", "type": "power", "above": 5}
    automation = {
        "id": "a",
        "alias": "A",
        "triggers": [
            {"trigger": "numeric_state", "entity_id": "sensor.left_power", "above": 5},
            {**step, "device_id": entry.device_id, "entity_id": entry.id},
        ],
        "conditions": ["{{ states('sensor.left_power') | float > 3 }}"],
        "actions": [act("switch.turn_on", "switch.left"), *more],
    }
    home.write("automation", [automation])
    return automation


async def _unplug(home: Home) -> None:
    """The left plug is deleted, with its sensor."""
    registry = er.async_get(home.hass)
    for entity_id in ("switch.left", "sensor.left_power"):
        registry.async_remove(entity_id)
    await home.hass.async_block_till_done()


@pytest.mark.parametrize("gone", [False, True])
async def test_parts(home: Home, gone: bool) -> None:
    """The power sensor of the new plug takes the place of the old one, and back."""
    before = _watch(home)
    registry = er.async_get(home.hass)
    if gone:
        await _unplug(home)
    change = home.index.replacements
    preview = await change.async_preview("switch.left", "switch.right", "places")
    (part,) = preview["parts"]
    assert (part["entity_id"], part["name"], part["to"]) == (
        "sensor.left_power",
        "Power",
        "sensor.right_power",
    )
    assert [u["key"] for u in part["uses"]] == ["a"]
    result = await change.async_start("switch.left", "switch.right", "places", [], [])
    home.save(result)
    after = home.read("automation")
    assert after["triggers"][0]["entity_id"] == "sensor.right_power"
    device = registry.async_get("sensor.right_power").device_id
    assert after["triggers"][1] == before["triggers"][1] | {
        "entity_id": "sensor.right_power",
        "device_id": device,
    }
    assert after["conditions"] == ["{{ states('sensor.right_power') | float > 3 }}"]
    assert after["actions"] == [act("switch.turn_on", "switch.right")]
    assert (await home.index.async_lights())["rest"] == []
    home.save(await change.async_revert(result["record"]))
    assert home.read("automation") == before


async def test_parts_old_id(home: Home) -> None:
    """The sensor gets its old id too."""
    hass, registry = home.hass, er.async_get(home.hass)
    _watch(home)
    await _unplug(home)
    change = home.index.replacements
    result = await change.async_start("switch.left", "switch.right", "id", [], [])
    await hass.async_block_till_done()
    home.save(result)
    sensor = registry.async_get("sensor.left_power")
    assert sensor.unique_id == "right-power"
    trigger = home.read("automation")["triggers"][1]
    assert (trigger["device_id"], trigger["entity_id"]) == (sensor.device_id, "sensor.left_power")
    assert await home.turn_on("switch.left") == ["right"]
    await change.async_revert(result["record"])
    await hass.async_block_till_done()
    assert registry.async_get("sensor.right_power").unique_id == "right-power"
    assert registry.async_get("sensor.left_power") is None


async def test_parts_later(home: Home) -> None:
    """Only the plug is replaced: the list tells what is left, and the same page does it."""
    _watch(home)
    await _unplug(home)
    change = home.index.replacements
    # as a version without the other entities did it
    with patch("custom_components.group_manager.replacement.find", return_value=[]):
        home.save(await change.async_start("switch.left", "switch.right", "places", [], []))
    # an undo that could not change a place back: the new plug is still in all places
    await change.async_revert(change.snapshot()[0]["record"])
    (rest,) = (await home.index.async_lights())["rest"]
    assert rest == {
        "old": "switch.left",
        "new": "switch.right",
        "name": "Right",
        "parts": ["sensor.left_power"],
    }
    await home.index.health.async_keep(["sensor.left_power"], True)
    assert (await home.index.async_lights())["rest"] == []
    await home.index.health.async_keep(["sensor.left_power"], False)
    home.save(await change.async_start("switch.left", "switch.right", "places", [], []))
    assert (await home.index.async_lights())["rest"] == []
    assert home.read("automation")["triggers"][0]["entity_id"] == "sensor.right_power"


async def test_parts_stay(home: Home) -> None:
    """The user leaves one out; something that is no option counts as left out."""
    before = _watch(home)
    await _unplug(home)
    change = home.index.replacements
    for wanted in ("", "sensor.nothing"):
        parts = {"sensor.left_power": wanted}
        preview = await change.async_preview("switch.left", "switch.right", "places", parts=parts)
        assert preview["parts"][0]["to"] == ""
    home.save(
        await change.async_start("switch.left", "switch.right", "places", [], [], parts=parts)
    )
    after = home.read("automation")
    assert after["triggers"] == before["triggers"]
    assert after["actions"] == [act("switch.turn_on", "switch.right")]
    assert (await home.index.async_lights())["rest"] == []


async def test_energy(home: Home) -> None:
    """The energy dashboard is for the user to change."""
    await _unplug(home)
    settings = {"device_consumption": [{"stat_consumption": "sensor.left_power"}]}
    home.hass.config.components.add("energy")
    manager = SimpleNamespace(data=settings)
    with patch("homeassistant.components.energy.data.async_get_manager", return_value=manager):
        preview = await home.index.replacements.async_preview("switch.left", "switch.right")
    assert [p["to"] for p in preview["parts"]] == ["sensor.right_power"]
    assert [(i["kind"], i["manual"], i["change"]) for i in preview["items"]] == [
        ("energy", True, False)
    ]
