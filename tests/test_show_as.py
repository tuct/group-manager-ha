"""Show a switch as a light with Home Assistant's own helper, use it, and go back."""

from __future__ import annotations

from pathlib import Path
from typing import Any, ClassVar
from unittest.mock import patch

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
import yaml

from custom_components.group_manager.const import DOMAIN
from custom_components.group_manager.helpers_flow import HelperError, async_create
from custom_components.group_manager.screens import Place, Screen
from homeassistant.config_entries import ConfigSubentryData
from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar, entity_registry as er
from homeassistant.setup import async_setup_component

from .conftest import add_device, add_entity, setup_group_manager
from .test_tiles import layout, tile

DESK, SHELF, PUMP = "switch.desk", "switch.shelf", "switch.pump"
LIGHT = "light.desk"


def act(name: str, *entities: str) -> dict[str, Any]:
    """An action with entities as its target."""
    return {"action": name, "target": {"entity_id": list(entities)}}


def automation(key: str, *actions: Any) -> dict[str, Any]:
    """An automation, as the editor saves it."""
    return {"id": key, "alias": f"Auto {key}", "triggers": [], "actions": list(actions)}


AUTOMATIONS = [
    automation("evening", act("switch.turn_on", DESK), act("light.turn_on", "light.sofa")),
    automation("night", {"action": "switch.turn_off", "target": {"area_id": "office"}}),
    automation("blink", act("script.blink", DESK)),
    automation("other", act("switch.turn_on", PUMP)),
]
SCENES = [{"id": "s1", "name": "Movie", "entities": {DESK: "on", "light.sofa": "on"}}]
SCRIPTS = {"film": {"alias": "Film", "sequence": [act("switch.toggle", DESK, PUMP)]}}


class Editor:
    """The files of Home Assistant's editor, and the panel that saves them."""

    def __init__(self, hass: HomeAssistant, folder: Path) -> None:
        self.hass = hass
        self.folder = folder
        self.write("automation", AUTOMATIONS)
        self.write("script", SCRIPTS)
        self.write("scene", SCENES)

    def write(self, domain: str, content: Any) -> None:
        """Write a file."""
        (self.folder / f"{domain}s.yaml").write_text(yaml.safe_dump(content), encoding="utf-8")

    def read(self, domain: str) -> Any:
        """Read a file."""
        return yaml.safe_load((self.folder / f"{domain}s.yaml").read_text(encoding="utf-8"))

    def save(self, items: list[dict[str, Any]], without: str = "") -> None:
        """Save each change, as the panel does."""
        for item in items:
            if item["after"] is None or item["key"] == without:
                continue
            content = self.read(item["kind"])
            if isinstance(content, dict):
                assert content[item["key"]] == item["before"]
                content[item["key"]] = item["after"]
            else:
                [index] = [i for i, c in enumerate(content) if c["id"] == item["key"]]
                assert content[index] == item["before"]
                content[index] = item["after"]
            self.write(item["kind"], content)


@pytest.fixture
async def editor(hass: HomeAssistant, tmp_path: Path, group_setup: None) -> Editor:
    """Three switches on devices of their own, and a configuration that uses them."""
    hass.config.config_dir = str(tmp_path)
    assert await async_setup_component(hass, "homeassistant", {})
    for entity_id in (DESK, SHELF, PUMP):
        entry, device = add_device(hass, "demo", entity_id)
        add_entity(hass, "demo", entity_id, device=device, entry=entry)
    add_entity(hass, "demo", "light.sofa")
    ar.async_get(hass).async_create("Office")
    er.async_get(hass).async_update_entity(DESK, name="Desk", area_id="office", icon="mdi:lamp")
    made = Editor(hass, tmp_path)
    with patch("homeassistant.components.blueprint.models.DomainBlueprints", autospec=True):
        assert await async_setup_component(hass, "automation", {"automation": AUTOMATIONS})
        assert await async_setup_component(hass, "script", {"script": SCRIPTS})
    await hass.async_block_till_done()
    return made


async def _setup(hass: HomeAssistant) -> Any:
    return (await setup_group_manager(hass)).runtime_data.show_as


def _items(result: dict[str, Any]) -> dict[str, tuple[bool, bool, list[str]]]:
    return {
        f"{i['kind']}:{i['key']}": (i["change"], i["manual"], i["notes"]) for i in result["items"]
    }


async def test_preview_changes_nothing(hass: HomeAssistant, editor: Editor) -> None:
    """The review names each place, and what happens there."""
    show_as = await _setup(hass)
    before = len(hass.config_entries.async_entries())
    result = await show_as.async_preview([DESK], [])
    assert _items(result) == {
        "automation:evening": (True, False, []),
        "automation:night": (False, False, ["indirect"]),
        "automation:blink": (False, False, ["action"]),
        "script:film": (True, False, []),
        "scene:s1": (True, False, []),
    }
    # what the panel shows as the changes
    evening = next(i for i in result["items"] if i["key"] == "evening")
    assert evening["before"] == AUTOMATIONS[0]
    assert evening["after"]["actions"][0] == act("light.turn_on", LIGHT)
    assert result["groups"] == []
    assert editor.read("automation") == AUTOMATIONS
    assert len(hass.config_entries.async_entries()) == before


async def test_preview_names_device_steps(hass: HomeAssistant, editor: Editor) -> None:
    """The steps of the editor for devices name the registry id, not the entity id."""
    show_as = await _setup(hass)
    desk = er.async_get(hass).async_get(DESK)
    step = {"type": "turn_off", "device_id": desk.device_id, "domain": "switch"}
    device = automation("device", {**step, "entity_id": desk.id})
    editor.write("automation", [*AUTOMATIONS, device])
    preview = await show_as.async_preview([DESK], [])
    assert _items(preview)["automation:device"] == (True, False, [])
    result = await show_as.async_start([DESK], [])
    # the change saves what the review showed, and nothing else
    shown, saved = ({i["key"] for i in r["items"] if i["change"]} for r in (preview, result))
    assert shown == saved == {"evening", "device", "film", "s1"}
    editor.save(result["items"])
    # the next change of the lamp does not break this step
    assert editor.read("automation")[-1]["actions"] == [
        {"action": "light.turn_off", "target": {"entity_id": LIGHT}}
    ]


async def test_there_and_back(hass: HomeAssistant, editor: Editor, hass_storage) -> None:
    """A light in place of the switch everywhere, then everything as before."""
    show_as = await _setup(hass)
    result = await show_as.async_start([DESK], [])
    registry = er.async_get(hass)
    light, switch = registry.async_get(LIGHT), registry.async_get(DESK)
    assert (light.platform, light.area_id, light.icon) == ("switch_as_x", "office", "mdi:lamp")
    assert light.device_id == switch.device_id
    assert switch.hidden
    editor.save(result["items"])
    assert editor.read("automation")[0]["actions"][0] == act("light.turn_on", LIGHT)
    assert editor.read("script")["film"]["sequence"] == [act("homeassistant.toggle", LIGHT, PUMP)]
    assert editor.read("scene")[0]["entities"] == {LIGHT: "on", "light.sofa": "on"}
    done = await show_as.async_finish(result["record"])
    assert [i["key"] for i in done["left"]] == ["blink"]
    assert result["record"] in hass_storage[f"{DOMAIN}.show_as"]["data"]["records"]

    back = await show_as.async_revert(result["record"])
    # the lights stay while something uses them
    stopped = await show_as.async_revert_finish(result["record"])
    assert {i["key"] for i in stopped["left"]} == {"evening", "film", "s1"}
    assert registry.async_get(LIGHT)
    editor.save(back["items"])
    done = await show_as.async_revert_finish(result["record"])
    assert done["left"] == []
    assert registry.async_get(LIGHT) is None
    assert not registry.async_get(DESK).hidden
    assert editor.read("automation") == AUTOMATIONS
    assert editor.read("script") == SCRIPTS
    assert editor.read("scene") == SCENES
    assert hass_storage[f"{DOMAIN}.show_as"]["data"]["records"] == {}


async def test_area_that_is_refused(hass: HomeAssistant, editor: Editor) -> None:
    """Home Assistant can refuse the area for the light; the rest continues."""
    show_as = await _setup(hass)
    registry = er.async_get(hass)
    update = registry.async_update_entity

    def refuse(entity_id: str, **changes: Any) -> Any:
        if entity_id == LIGHT and "area_id" in changes:
            raise ValueError("no area")
        return update(entity_id, **changes)

    with patch.object(registry, "async_update_entity", side_effect=refuse):
        result = await show_as.async_start([DESK], [])
    await hass.async_block_till_done()
    assert hass.states.get(LIGHT).state == "on"
    assert registry.async_get(LIGHT).icon == "mdi:lamp"
    assert result["items"]


async def test_light_that_does_not_start(hass: HomeAssistant, editor: Editor) -> None:
    """The switch is as before."""
    show_as = await _setup(hass)
    target = "homeassistant.components.switch_as_x.light.LightSwitch.async_added_to_hass"
    with (
        patch(target, side_effect=ValueError("broken")),
        pytest.raises(HelperError, match="could not start"),
    ):
        await show_as.async_start([DESK], [])
    assert hass.config_entries.async_entries("switch_as_x") == []
    assert not er.async_get(hass).async_get(DESK).hidden


async def test_try_again(hass: HomeAssistant, editor: Editor) -> None:
    """One automation did not save: the next start finds only that one, with the same light."""
    show_as = await _setup(hass)
    first = await show_as.async_start([DESK], [])
    editor.save(first["items"], without="evening")
    left = (await show_as.async_finish(first["record"]))["left"]
    assert [i["key"] for i in left] == ["blink", "evening"]
    second = await show_as.async_start([DESK], [])
    assert second["record"] == first["record"]
    assert [i["key"] for i in second["items"] if i["change"]] == ["evening"]
    assert len(hass.config_entries.async_entries("switch_as_x")) == 1


async def test_back_after_an_edit(hass: HomeAssistant, editor: Editor) -> None:
    """An automation that changed since keeps the change, with the switch again."""
    show_as = await _setup(hass)
    result = await show_as.async_start([DESK], [])
    editor.save(result["items"])
    content = editor.read("automation")
    content[0]["alias"] = "Renamed"
    editor.write("automation", content)
    editor.save((await show_as.async_revert(result["record"]))["items"])
    assert editor.read("automation")[0] == {**AUTOMATIONS[0], "alias": "Renamed"}


async def test_group(hass: HomeAssistant, editor: Editor) -> None:
    """A whole switch group: a light group in its place, the switches stay hidden, and back."""
    entry_id = await async_create(
        hass, domain="switch", name="Lamps", entities=[DESK, SHELF], hide_members=True
    )
    await hass.async_block_till_done()
    registry = er.async_get(hass)
    old = registry.async_get_entity_id("switch", "group", entry_id)
    renamed = "switch.my_lamps"
    registry.async_update_entity(old, new_entity_id=renamed)
    await hass.async_block_till_done()
    editor.write("automation", [automation("all", act("switch.turn_on", renamed))])
    show_as = await _setup(hass)

    preview = await show_as.async_preview([DESK], [])
    [group] = preview["groups"]
    assert (group["name"], group["nested"]) == ("Lamps", False)
    assert ("group", True) in [(i["kind"], i["manual"]) for i in preview["items"]]

    result = await show_as.async_start([DESK], [entry_id])
    [record] = show_as._records.values()
    light = record["groups"][0]["light"]
    assert light == "light.my_lamps"
    await hass.async_block_till_done()
    assert hass.states.get(light).attributes["entity_id"] == [LIGHT, "light.shelf"]
    # nothing is saved yet: the switch group stays
    assert (await show_as.async_finish(result["record"]))["kept_groups"] == ["Lamps"]
    editor.save(result["items"])
    assert editor.read("automation")[0]["actions"] == [act("light.turn_on", light)]
    assert (await show_as.async_finish(result["record"]))["kept_groups"] == []
    await hass.async_block_till_done()
    assert registry.async_get(renamed) is None
    assert registry.async_get(DESK).hidden and registry.async_get(SHELF).hidden

    editor.save((await show_as.async_revert(result["record"]))["items"])
    assert editor.read("automation")[0]["actions"] == [act("switch.turn_on", renamed)]
    assert (await show_as.async_revert_finish(result["record"]))["left"] == []
    await hass.async_block_till_done()
    assert hass.states.get(renamed).attributes["entity_id"] == [DESK, SHELF]
    assert registry.async_get(light) is None and registry.async_get(LIGHT) is None
    assert registry.async_get(DESK).hidden  # the group hides its members, as before


async def test_other_places(hass: HomeAssistant, editor: Editor) -> None:
    """A BILRESA remote changes; YAML, Tessera, groups and other integrations are for the user."""
    binding = ConfigSubentryData(
        data={"node_id": 1, "target": DESK, "hold_target": PUMP},
        subentry_type="binding",
        title="Wheel · CH 1",
        unique_id=None,
    )
    remote = MockConfigEntry(domain="ikea_bilresa", subentries_data=[binding])
    remote.add_to_hass(hass)
    MockConfigEntry(domain="template", title="Hours", options={"source": DESK}).add_to_hass(hass)
    hass.states.async_set("light.x", "on")
    editor.write("automation", [])  # now these are only in another YAML file
    show_as = await _setup(hass)
    tile = Screen("tessera:t", "tessera", "Hall", "/t", [Place("Page 1", [DESK])])
    show_as._screens = lambda: [tile]
    result = await show_as.async_start([DESK], [])
    found = {(i["kind"], i["name"]): i["manual"] for i in result["items"]}
    assert found[("tessera", "Hall")] and found[("integration", "Hours")]
    assert found[("automation", "Auto evening")] and found[("automation", "Auto blink")]
    assert not found[("bilresa", "Wheel · CH 1")]
    [subentry_id] = remote.subentries
    await show_as.async_remote(result["record"], subentry_id, back=False)
    assert dict(remote.subentries[subentry_id].data) == {**binding["data"], "target": LIGHT}
    await show_as.async_remote(result["record"], subentry_id, back=True)
    assert dict(remote.subentries[subentry_id].data) == binding["data"]


async def test_tiles(hass: HomeAssistant, editor: Editor) -> None:
    """The tiles of a Tessera screen get the light, and the switch again."""
    show_as = await _setup(hass)
    screen = Screen("tessera:text.t", "tessera", "Hall", "/t", entity_id="text.t")
    before = layout([tile(DESK, interaction={"action": {"action": "switch.toggle"}})])
    after = layout([tile(LIGHT, interaction={"action": {"action": "light.toggle"}})])
    screen.layout = before
    show_as._screens = lambda: [screen]

    async def save(user_id: str, entity_id: str, expected: list[Any], new: Any) -> None:
        assert (user_id, entity_id, expected) == ("admin", "text.t", [screen.layout])
        screen.layout = new

    show_as._save_screen = save
    result = await show_as.async_start([DESK], [])
    [item] = [i for i in result["items"] if i["kind"] == "tessera"]
    assert (item["change"], item["manual"], item["after"]) == (True, False, after)
    await show_as.async_tiles(result["record"], "text.t", "admin", back=False)
    assert screen.layout == after
    with pytest.raises(HelperError):  # it has the light already
        await show_as.async_tiles(result["record"], "text.t", "admin", back=False)
    await show_as.async_tiles(result["record"], "text.t", "admin", back=True)
    assert screen.layout == before


@pytest.mark.parametrize("mode", ["storage", "yaml"])
async def test_dashboard(hass: HomeAssistant, editor: Editor, mode: str) -> None:
    """A dashboard has the configuration before and after, if Home Assistant can save it."""

    class Dashboard:
        config: ClassVar = {"title": "Home"}

        async def async_load(self, _force: bool) -> dict[str, Any]:
            return {"views": [{"cards": [{"type": "tile", "entity": DESK}]}]}

    Dashboard.mode = mode
    hass.data["lovelace"] = type(
        "Data", (), {"dashboards": {None: Dashboard(), "home": Dashboard()}}
    )
    show_as = await _setup(hass)
    items = [
        i for i in (await show_as.async_start([DESK], []))["items"] if i["kind"] == "dashboard"
    ]
    assert [i["key"] for i in items] == ["", "home"]
    assert {i["manual"] for i in items} == {mode == "yaml"}
    if mode == "storage":
        assert items[0]["after"]["views"][0]["cards"][0]["entity"] == LIGHT


async def test_not_possible(hass: HomeAssistant, editor: Editor) -> None:
    """Clear errors, and no light that stays behind."""
    show_as = await _setup(hass)
    for switches, groups in ((["light.sofa"], []), (["switch.none"], []), ([], ["nothing"])):
        with pytest.raises(HelperError):
            await show_as.async_start(switches, groups)
    inner = await async_create(hass, domain="switch", name="Inner", entities=[DESK])
    inner_id = er.async_get(hass).async_get_entity_id("switch", "group", inner)
    outer = await async_create(hass, domain="switch", name="Outer", entities=[inner_id])
    with pytest.raises(HelperError, match="contains another group"):
        await show_as.async_start([], [outer])
    assert hass.config_entries.async_entries("switch_as_x") == []


async def test_websocket_and_snapshot(hass: HomeAssistant, editor: Editor, hass_ws_client) -> None:
    """The suggestions, the ones used with lights first; each step as a command."""
    await _setup(hass)
    client = await hass_ws_client(hass)

    async def send(command: str, **data: Any) -> dict[str, Any]:
        await client.send_json_auto_id({"type": f"group_manager/{command}", **data})
        return await client.receive_json()

    index = hass.config_entries.async_entries(DOMAIN)[0].runtime_data
    dismissed = await send("suggestion/dismiss", suggestion_id=f"show_as:{PUMP}", dismissed=True)
    assert dismissed["success"]
    assert index.snapshot()["show_as"] == {
        "switches": [
            {"entity_id": DESK, "with_lights": True, "dismissed": False},
            {"entity_id": PUMP, "with_lights": False, "dismissed": True},
        ],
        "lights": [],
    }
    answer = await send("show_as/preview", switches=[DESK])
    assert answer["success"], answer
    started = (await send("show_as/start", switches=[DESK]))["result"]
    record = started["record"]
    shown = index.snapshot()["show_as"]
    assert shown["lights"] == [{"switch": DESK, "entity_id": LIGHT, "record": record}]
    assert DESK not in [s["entity_id"] for s in shown["switches"]]
    assert (await send("show_as/finish", record=record))["success"]
    assert (await send("show_as/preview", record=record))["success"]
    assert (await send("show_as/start", record=record))["success"]
    assert (await send("show_as/finish", record=record, back=True))["success"]
    for command, data in (("start", {}), ("finish", {"record": "x"}), ("start", {"back": True})):
        assert not (await send(f"show_as/{command}", **data))["success"]
    assert not (await send("show_as/remote", record=record, subentry_id="x"))["success"]
