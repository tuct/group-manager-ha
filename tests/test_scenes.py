"""The scenes: what each one does with its lights, and how to repair one."""

from __future__ import annotations

from collections.abc import Callable
from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace as NS
from typing import Any
from unittest.mock import patch

import pytest
from pytest_homeassistant_custom_component.common import (
    async_fire_time_changed,
    async_mock_service,
)
import yaml

from custom_components.group_manager.diagnostics import async_get_config_entry_diagnostics
from custom_components.group_manager.helpers_flow import HelperError
from custom_components.group_manager.model import Group, make_member
from custom_components.group_manager.scene_repair import Lamp, SceneRepair, for_lamp, repair
from custom_components.group_manager.scenes import async_scenes, setting
from custom_components.group_manager.screens import entities_in
from custom_components.group_manager.sources.deconz import DeconzScenes
from custom_components.group_manager.sources.hue import HueScenes
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util

from .conftest import add_device, add_entity, setup_group_manager

COLORS = {"supported_color_modes": ["color_temp", "xy"], "effect_list": ["colorloop"]}
OLD_WHITE = {
    "state": "on",
    "brightness": 102,
    "color_temp": 400,
    "min_mireds": 153,
    "friendly_name": "Ceiling",
}
MOVIE = {
    "id": "movie",
    "name": "Movie ",
    "icon": "mdi:movie",
    "entities": {
        "light.old_ceiling": OLD_WHITE,
        "light.shelf": {"state": "on", "brightness": 255, "color_temp": 250},
        "light.sofa": {"state": "off", "friendly_name": "Sofa"},
        "light.gone": {"state": "unavailable", "friendly_name": "Gone"},
        "light.couch": {
            "state": "on",
            "brightness": 51,
            "hs_color": [240, 100],
            "xy_color": [0.136, 0.04],
            "rgb_color": [0, 0, 255],
            "color_mode": "xy",
            "effect": "colorloop",
        },
        "fan.old": "on",
    },
    "metadata": {"light.old_ceiling": {"entity_only": True}, "light.sofa": {"entity_only": True}},
}


class Home:
    """A home with a scene that names lights that are gone, and a group."""

    def __init__(self, hass: HomeAssistant, folder: Path) -> None:
        self.hass, self.file = hass, folder / "scenes.yaml"
        for name in ("ceiling", "shelf", "sofa", "left", "right", "couch"):
            add_entity(
                hass,
                "x",
                f"light.{name}",
                attributes={"friendly_name": name.capitalize(), **COLORS},
            )
        members = [make_member(hass, f"light.{n}") for n in ("left", "right")]
        self.groups = [
            Group("helper:c", "helper", "Couch", "light", "per_member", "light.couch", None)
        ]
        self.groups[0].members = members
        self.repair = SceneRepair(hass, lambda: self.groups)

    async def write(self, *scenes: dict[str, Any]) -> None:
        """Save and load the scenes."""
        self.file.write_text(yaml.safe_dump(list(scenes), sort_keys=False), encoding="utf-8")
        config = {"scene": [{"platform": "homeassistant", "states": list(scenes)}]}
        with patch("homeassistant.config.async_hass_config_yaml", return_value=config):
            if self.hass.services.has_service("scene", "reload"):
                await self.hass.services.async_call("scene", "reload", blocking=True)
            else:
                assert await async_setup_component(self.hass, "scene", config)
            await self.hass.async_block_till_done()

    def read(self) -> dict[str, Any]:
        """The first scene in the file."""
        return yaml.safe_load(self.file.read_text(encoding="utf-8"))[0]


@pytest.fixture
async def home(hass: HomeAssistant, tmp_path: Path) -> Home:
    """With the scene Movie."""
    hass.config.config_dir = str(tmp_path)
    made = Home(hass, tmp_path)
    await made.write(MOVIE)
    return made


async def test_own_scene(home: Home) -> None:
    """Each light with its setting; what is gone, and an old white tone."""
    (scene,) = async_scenes(home.hass, home.groups)
    assert (scene.id, scene.name, scene.source) == ("scene.movie", "Movie", "homeassistant")
    assert (scene.key, scene.edit_url) == ("movie", "/config/scene/edit/movie")
    found = {x.entity_id: x for x in scene.lights}
    assert {e: (x.name, x.state, x.brightness, x.problem) for e, x in found.items()} == {
        "light.old_ceiling": ("Ceiling", "on", 40, "missing"),
        "light.shelf": ("Shelf", "on", 100, ""),
        "light.sofa": ("Sofa", "off", None, ""),
        "light.gone": ("Gone", "unavailable", None, "missing"),
        "light.couch": ("Couch", "on", 20, ""),
    }
    assert [x.entity_id for x in scene.others if x.problem] == ["fan.old"]
    assert (found["light.shelf"].kelvin, found["light.shelf"].old_tone) == (4000, True)
    couch = found["light.couch"]
    assert (couch.kelvin, couch.rgb, couch.effect) == (None, [0, 0, 255], "colorloop")


async def test_created_scene(home: Home) -> None:
    """A scene that an automation makes has no id: nothing can save it."""
    data = {"scene_id": "before", "snapshot_entities": ["light.sofa"]}
    await home.hass.services.async_call("scene", "create", data, blocking=True)
    found = {s.id: s for s in async_scenes(home.hass, [])}
    assert found["scene.before"].key is None
    with pytest.raises(HelperError):
        await home.repair.async_preview("scene.before", {})


@pytest.mark.parametrize(
    ("attributes", "expected"),
    [
        ({"color_mode": "color_temp", "color_temp_kelvin": 2700, "hs_color": [28, 65]}, 2700),
        ({"color_mode": "hs", "color_temp": 300, "hs_color": [0, 100]}, None),
        ({"color_temp": 300, "rgb_color": [1, 2, 3]}, None),
        ({"color_temp": None}, None),
        ({"color_temp": 0}, None),
    ],
)
def test_white_tone(attributes: dict[str, Any], expected: int | None) -> None:
    """A white tone is one only if the light was in that mode."""
    light = setting("light.a", "on", attributes)
    assert (light.kelvin, light.old_tone) == (expected, False)


async def test_gateway_scenes(hass: HomeAssistant) -> None:
    """deCONZ tells the group, Hue also the settings, others nothing."""
    add_entity(hass, "deconz", "light.den", unique_id="B-/groups/5")
    add_entity(hass, "deconz", "light.a")
    group = Group("deconz:5", "deconz", "Den", "light", "native", "light.den")
    group.members = [make_member(hass, "light.a")]
    add_entity(hass, "deconz", "scene.den", unique_id="B/groups/5/scenes/1", state="unknown")
    add_entity(hass, "mqtt", "scene.other", state="unknown")
    entry, _ = add_device(hass, "hue", "Bridge")
    for name, key in (("room", "g1"), ("one", "l1"), ("two", "l2")):
        add_entity(hass, "hue", f"light.{name}", unique_id=key, entry=entry)
    add_entity(hass, "hue", "scene.hue", unique_id="s1", entry=entry, state="unknown")
    add_entity(hass, "hue", "scene.smart", unique_id="s2", entry=entry, state="unknown")
    nothing = NS(on=None, dimming=None, color=None, color_temperature=None)
    actions = [
        NS(
            target=NS(rid="l1"),
            action=NS(
                on=NS(on=True),
                dimming=NS(brightness=30.0),
                color=None,
                color_temperature=NS(mirek=250),
            ),
        ),
        NS(target=NS(rid="l2"), action=NS(**{**vars(nothing), "on": NS(on=False)})),
        NS(target=NS(rid="gone"), action=nothing),
    ]
    scenes = NS(
        get={"s1": NS(actions=actions), "s2": NS()}.get,
        get_group=lambda _key: NS(grouped_light="g1"),
    )
    entry.mock_state(hass, ConfigEntryState.LOADED)
    entry.runtime_data = NS(api_version=2, api=NS(scenes=scenes))
    found = {s.id: s for s in async_scenes(hass, [group], [DeconzScenes(), HueScenes()])}

    def short(scene: str) -> tuple[Any, ...]:
        lights = [(x.entity_id, x.state, x.brightness, x.kelvin) for x in found[scene].lights]
        return found[scene].group, found[scene].known, lights

    assert short("scene.den") == ("light.den", False, [("light.a", "", None, None)])
    assert short("scene.other") == (None, False, [])
    assert short("scene.smart") == ("light.room", False, [])
    lights = [("light.one", "on", 30, 4000), ("light.two", "off", None, None)]
    assert short("scene.hue") == ("light.room", True, lights)
    entry.mock_state(hass, ConfigEntryState.NOT_LOADED)


def test_on_dashboards() -> None:
    """A card, and the action of a button; the name of the action is no entity."""
    tap = {"perform_action": "scene.turn_on", "target": {"entity_id": "scene.b"}}
    cards = [{"type": "tile", "entity": "scene.a"}, {"type": "button", "tap_action": tap}]
    assert entities_in({"cards": cards}) == {"scene.a", "scene.b"}


# ---- the repair ----

WHITE = Lamp("light.white", "White", frozenset({"color_temp"}))
DIM = Lamp("light.dim", "Dim", frozenset({"brightness"}))
PLUG = Lamp("light.plug", "Plug", frozenset({"onoff"}))
HS = Lamp("light.hs", "Hs", frozenset({"hs"}), ("rainbow",))
BLUE = {"state": "on", "brightness": 9, "color_mode": "rgbw", "rgbw_color": [0, 0, 255, 0]}
BLUE |= {"rgb_color": [0, 0, 255], "effect": "rainbow"}
TONE = {"state": "on", "brightness": 9, "color_mode": "color_temp", "color_temp_kelvin": 2700}


@pytest.mark.parametrize(
    ("value", "lamp", "left", "lost"),
    [
        ("on", WHITE, "on", []),
        (TONE, WHITE, {"brightness", "color_mode", "color_temp_kelvin"}, []),
        (TONE, HS, {"brightness", "color_mode", "color_temp_kelvin"}, []),
        (TONE, DIM, {"brightness"}, ["tone"]),
        (TONE, PLUG, set(), ["brightness", "tone"]),
        (BLUE, WHITE, {"brightness"}, ["color", "effect"]),
        (BLUE, HS, {"brightness", "color_mode", "rgbw_color", "rgb_color", "effect"}, []),
        (BLUE, Lamp("switch.a", "A"), set(), []),
        (BLUE, Lamp("light.unknown", "?"), set(BLUE) - {"state"}, []),
    ],
)
def test_for_lamp(value: Any, lamp: Lamp, left: Any, lost: list[str]) -> None:
    """A new light gets what it can do; the rest is listed."""
    found, words = for_lamp(value, lamp)
    assert words == lost
    if isinstance(found, dict):
        assert found["friendly_name"] == lamp.name
        assert set(found) - {"state", "friendly_name"} == left
    else:
        assert found == left
    if lamp is HS and value is BLUE:
        assert found["color_mode"] == "rgb"


def test_repair_keeps_the_rest() -> None:
    """Only the chosen entities change. One that is in the scene keeps its own setting."""
    lamps = [Lamp("light.sofa", "Sofa"), Lamp("light.left", "Left")]
    done = repair(MOVIE, {"light.old_ceiling": WHITE, "fan.old": None}, {"light.couch": lamps})
    assert list(done.config["entities"]) == [
        "light.white",
        "light.shelf",
        "light.sofa",
        "light.gone",
        "light.left",
    ]
    assert done.config["entities"]["light.sofa"] == MOVIE["entities"]["light.sofa"]
    assert done.config["entities"]["light.white"]["color_temp_kelvin"] == 2500
    assert done.tones == ["light.shelf"]
    assert done.config["metadata"] == {
        "light.sofa": {"entity_only": True},
        "light.white": {"entity_only": True},
    }
    assert {k: v for k, v in done.config.items() if k not in ("entities", "metadata")} == {
        "id": "movie",
        "name": "Movie ",
        "icon": "mdi:movie",
    }
    assert "light.old_ceiling" in MOVIE["entities"]


async def test_repair_and_undo(home: Home, hass_storage: dict[str, Any]) -> None:
    """The preview changes nothing; after the save, the scene sets the new light."""
    hass, change = home.hass, home.repair
    shown = await change.async_preview("scene.movie", {})
    assert {p["entity_id"]: (p["problem"], p["proposal"]) for p in shown["problems"]} == {
        "light.old_ceiling": ("missing", "light.ceiling"),
        "light.gone": ("missing", None),
        "fan.old": ("missing", None),
    }
    assert shown["groups"] == [
        {"entity_id": "light.couch", "name": "Couch", "lamps": ["light.left", "light.right"]}
    ]
    assert shown["tones"] == ["light.shelf"]
    assert not change._records

    choices = {"light.old_ceiling": "light.ceiling", "light.gone": "", "fan.old": ""}
    item = await change.async_start("scene.movie", choices, ["light.couch"])
    assert item["before"] == home.read()
    await home.write(item["after"])
    assert change.can_undo() == {"scene.movie"}
    (scene,) = async_scenes(hass, home.groups)
    assert not [x for x in scene.lights + scene.others if x.problem or x.old_tone]

    for name in ("ceiling", "shelf", "left", "right"):
        hass.states.async_set(f"light.{name}", "off", COLORS)
    calls = async_mock_service(hass, "light", "turn_on")
    async_mock_service(hass, "light", "turn_off")
    await hass.services.async_call("scene", "turn_on", {"entity_id": "scene.movie"}, blocking=True)
    sent = {
        c.data["entity_id"]: {k: v for k, v in c.data.items() if k != "entity_id"} for c in calls
    }
    assert sent == {
        "light.ceiling": {"brightness": 102, "color_temp_kelvin": 2500},
        "light.shelf": {"brightness": 255, "color_temp_kelvin": 4000},
        "light.left": {"brightness": 51, "effect": "colorloop", "xy_color": [0.136, 0.04]},
        "light.right": {"brightness": 51, "effect": "colorloop", "xy_color": [0.136, 0.04]},
    }

    # after a restart, Undo still works
    fresh = SceneRepair(hass, lambda: home.groups)
    await fresh.async_load()
    back = await fresh.async_revert("scene.movie")
    assert (back["before"], back["after"]) == (item["after"], item["before"])
    await home.write(back["after"])
    assert fresh.can_undo() == set()
    with pytest.raises(HelperError, match="changed this scene after"):
        await fresh.async_revert("scene.movie")


@pytest.mark.parametrize(
    ("choices", "scene"),
    [
        ({"light.other": ""}, "scene.movie"),
        ({"light.gone": "light.nowhere"}, "scene.movie"),
        ({"light.gone": "fan.a"}, "scene.movie"),
        (dict.fromkeys(MOVIE["entities"], ""), "scene.movie"),
        ({}, "scene.nowhere"),
    ],
)
async def test_not_possible(home: Home, choices: dict[str, str], scene: str) -> None:
    """A wrong choice changes nothing."""
    with pytest.raises(HelperError):
        await home.repair.async_start(scene, choices)
    assert not home.repair._records


def test_lamps_that_are_set_two_times() -> None:
    """The exact setting stays: of the lamp, then of the smallest group."""
    on = {"state": "on"}
    config = {
        "entities": {
            "light.all": on | {"brightness": 1},
            "light.pair": on | {"brightness": 2},
            "light.a": on | {"brightness": 3},
        }
    }
    a, b, c = (Lamp(f"light.{x}", x) for x in "abc")
    groups = {"light.all": ["light.a", "light.b", "light.c"], "light.pair": ["light.a", "light.b"]}

    def bright(split: dict[str, list[Lamp]]) -> dict[str, int]:
        new = repair(config, {}, split, groups).config["entities"]
        return {e.removeprefix("light."): value["brightness"] for e, value in new.items()}

    assert bright({"light.all": [a, b, c]}) == {"c": 1, "pair": 2, "a": 3}
    assert bright({"light.all": [a, b, c], "light.pair": [a, b]}) == {"c": 1, "b": 2, "a": 3}
    assert bright({"light.pair": [a, b]}) == {"all": 1, "b": 2, "a": 3}


async def test_open_page_gets_a_saved_scene(home: Home) -> None:
    """Scenes and scripts with an id are only unavailable for a moment when they load again."""
    hass = home.hass
    script = {"off": {"sequence": [{"action": "light.turn_off", "entity_id": "light.sofa"}]}}
    assert await async_setup_component(hass, "script", {"script": script})
    entry = await setup_group_manager(hass)
    index = entry.runtime_data
    seen: list[dict[str, Any]] = []
    index.async_add_listener(lambda: seen.append(index.snapshot()))

    async def settle() -> None:
        await hass.async_block_till_done()
        async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=5))
        await hass.async_block_till_done()

    await settle()
    seen.clear()
    await home.write(MOVIE | {"entities": {"light.sofa": "on"}})
    await settle()
    assert [x["entity_id"] for x in seen[-1]["scenes"][0]["lights"]] == ["light.sofa"]

    seen.clear()
    script = {"off": {"sequence": [{"action": "light.turn_off", "entity_id": "light.shelf"}]}}
    with patch("homeassistant.config.async_hass_config_yaml", return_value={"script": script}):
        await hass.services.async_call("script", "reload", blocking=True)
    await settle()
    assert list(seen[-1]["controls"][0]["does"]) == ["light.shelf"]


async def test_another_group(home: Home) -> None:
    """A group that exists is replaced too, for example with the hybrid group around it."""
    add_entity(home.hass, "w", "light.whole", attributes=COLORS | {"friendly_name": "Whole"})
    item = await home.repair.async_start("scene.movie", {"light.couch": "light.whole"})
    new = item["after"]["entities"]
    assert "light.couch" not in new
    assert new["light.whole"]["brightness"] == 51
    assert new["light.whole"]["xy_color"] == [0.136, 0.04]


async def test_two_with_the_name(home: Home) -> None:
    """No proposal if it is not clear, or if the light is in the scene already."""
    add_entity(home.hass, "y", "light.ceiling_2", attributes={"friendly_name": "Ceiling"})
    shown = await home.repair.async_preview("scene.movie", {})
    assert not any(p["proposal"] for p in shown["problems"])


async def test_command(home: Home, hass_ws_client: Callable[..., Any]) -> None:
    """The page gets the scenes, and a preview; the diagnostics have no settings."""
    hass = home.hass
    entry = await setup_group_manager(hass)
    client = await hass_ws_client(hass)
    command = {"type": "group_manager/scene", "scene": "scene.movie"}
    for step, good in (("preview", True), ("revert", False), ("start", True), ("revert", False)):
        await client.send_json_auto_id({**command, "step": step, "choices": {"fan.old": ""}})
        assert (await client.receive_json())["success"] is good, step
    (scene,) = entry.runtime_data.snapshot()["scenes"]
    assert scene["lights"][0]["brightness"] == 40
    data = await async_get_config_entry_diagnostics(hass, entry)
    assert data["snapshot"]["scenes"][0]["lights"][0] == {
        "entity_id": "light.old_ceiling",
        "old_tone": True,
        "problem": "missing",
    }
