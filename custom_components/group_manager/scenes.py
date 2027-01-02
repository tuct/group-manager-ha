"""The scenes: which lights each one sets, and how.

A group says which lights belong together, a scene says how each light looks. The
scenes of Home Assistant name their lights with the settings. They keep the
names of lights that do not exist any more, and nothing tells about it. Such a
scene is broken: scene_repair.py changes it.

The scenes of other integrations are in their gateways. A SceneReader (in
sources/) tells what is known about them: each light, or only the group.

What activates a scene is in Control.scenes (controls.py), and on dashboards and
Tessera screens (screens.py).
"""

from __future__ import annotations

from collections.abc import Collection, Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field
import logging
from typing import Any, Protocol

from homeassistant.const import STATE_OFF, STATE_ON
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.util import color as color_util

from .const import GROUP_DOMAINS
from .model import Group, area_of, entity_name

_LOGGER = logging.getLogger(__name__)

SCENE_DOMAIN = "scene"
SCENE_PLATFORM = "homeassistant_scene"  # where Home Assistant keeps its own scenes
_OWN_PLATFORM = "homeassistant"

# why a scene does not set an entity
PROBLEM_MISSING = "missing"  # it does not exist any more
PROBLEM_NO_SETTING = "no_setting"  # it was not available when the scene was saved

COLOR_KEYS = ("hs_color", "xy_color", "rgb_color", "rgbw_color", "rgbww_color")
OLD_TONE = "color_temp"  # in mireds; Home Assistant does not read it any more
TONE = "color_temp_kelvin"


@dataclass(slots=True)
class SceneLight:
    """One entity in a scene, with its setting."""

    entity_id: str
    name: str = ""
    state: str = ""  # on or off; "" if the setting is not known
    brightness: int | None = None  # percent
    kelvin: int | None = None
    rgb: list[int] | None = None  # the color, or the white tone, for the page
    effect: str | None = None
    old_tone: bool = False  # the white tone is not set: it is in mireds
    problem: str = ""


@dataclass(slots=True)
class SceneInfo:
    """One scene, as the page shows it."""

    id: str  # its entity id
    name: str
    source: str  # the integration that has it
    area_id: str | None = None
    lights: list[SceneLight] = field(default_factory=list)  # lights, switches and groups
    others: list[SceneLight] = field(default_factory=list)  # for example a fan
    known: bool = True  # False: the settings are only in the gateway
    group: str | None = None  # the group of a gateway that the scene belongs to
    key: str | None = None  # its id in the editor of Home Assistant
    edit_url: str | None = None
    undo: bool = False  # Group Manager repaired it, and nobody changed it since then


class SceneReader(Protocol):
    """The scenes of one integration."""

    platform: str

    def scene(
        self, hass: HomeAssistant, entry: er.RegistryEntry
    ) -> tuple[str | None, list[SceneLight] | None]:
        """The entity of its group, and its lights; None: the settings are not known."""


def percent(brightness: Any) -> int | None:
    """A brightness of 0 to 255 for people; a light that is on has 1 % or more."""
    if isinstance(brightness, bool) or not isinstance(brightness, int | float):
        return None
    return max(1, round(brightness / 255 * 100)) if brightness else 0


def has_old_tone(attributes: Mapping[str, Any]) -> bool:
    """The white tone is saved in a way that Home Assistant does not read any more."""
    tone = attributes.get(OLD_TONE)
    if isinstance(tone, bool) or not isinstance(tone, int | float) or tone <= 0:
        return False
    if attributes.get(TONE) is not None:
        return False
    if mode := attributes.get("color_mode"):
        return mode == "color_temp"
    # without a mode, a color is what counts
    return not any(attributes.get(key) for key in COLOR_KEYS)


def kelvin_of(mireds: float) -> int:
    """The same white tone in kelvin."""
    return round(1_000_000 / mireds)


def _rgb(attributes: Mapping[str, Any]) -> tuple[int, ...] | None:
    try:
        if value := attributes.get("rgb_color"):
            return tuple(value)[:3]
        if value := attributes.get("hs_color"):
            return color_util.color_hs_to_RGB(*value)
        if value := attributes.get("xy_color"):
            return color_util.color_xy_to_RGB(*value)
        for key in ("rgbw_color", "rgbww_color"):
            if value := attributes.get(key):
                return tuple(value)[:3]
    except (TypeError, ValueError):
        pass
    return None


def setting(entity_id: str, state: str, attributes: Mapping[str, Any]) -> SceneLight:
    """What a scene does with this entity."""
    light = SceneLight(entity_id, state=state)
    if state != STATE_ON:
        return light
    light.brightness = percent(attributes.get("brightness"))
    light.old_tone = has_old_tone(attributes)
    mode = attributes.get("color_mode")
    kelvin = kelvin_of(attributes[OLD_TONE]) if light.old_tone else attributes.get(TONE)
    if isinstance(kelvin, int | float) and (mode in (None, "color_temp") or light.old_tone):
        light.kelvin = round(kelvin)
        light.rgb = [round(c) for c in color_util.color_temperature_to_rgb(light.kelvin)]
    elif mode not in ("onoff", "brightness", "white") and (rgb := _rgb(attributes)):
        light.rgb = [int(c) for c in rgb]
    effect = attributes.get("effect")
    if isinstance(effect, str) and effect.casefold() not in ("", "none", "off"):
        light.effect = effect
    return light


@callback
def exists(hass: HomeAssistant, entity_id: str) -> bool:
    """Home Assistant knows it; it can be unavailable or off."""
    if hass.states.get(entity_id) is not None:
        return True
    return er.async_get(hass).async_get(entity_id) is not None


@callback
def name_in_scene(hass: HomeAssistant, entity_id: str, attributes: Mapping[str, Any]) -> str:
    """Its name now; for one that is gone, the name that the scene saved with it."""
    if exists(hass, entity_id):
        return entity_name(hass, entity_id)
    return str(attributes.get("friendly_name") or entity_id).strip()


@callback
def own_scenes(hass: HomeAssistant) -> Iterator[tuple[str, Any]]:
    """Home Assistant's own scenes: entity id, and the configuration with State objects."""
    platform = hass.data.get(SCENE_PLATFORM)
    for entity in list(platform.entities.values()) if platform else []:
        if (config := getattr(entity, "scene_config", None)) is not None:
            yield entity.entity_id, config


@callback
def async_scenes(
    hass: HomeAssistant, groups: Iterable[Group], readers: Sequence[SceneReader] = ()
) -> list[SceneInfo]:
    """All scenes, by name."""
    registry = er.async_get(hass)
    found = [_own(hass, registry, *scene) for scene in own_scenes(hass)]
    seen = {scene.id for scene in found}
    members = {g.entity_id: [m.entity_id for m in g.members] for g in groups if g.entity_id}
    by_platform = {reader.platform: reader for reader in readers}
    for state in hass.states.async_all(SCENE_DOMAIN):
        entry = registry.async_get(state.entity_id)
        if state.entity_id in seen or entry is None or entry.platform == _OWN_PLATFORM:
            continue
        found.append(_other(hass, entry, by_platform.get(entry.platform), members))
    found.sort(key=lambda s: (s.name.casefold(), s.id))
    return found


def _own(
    hass: HomeAssistant, registry: er.EntityRegistry, entity_id: str, config: Any
) -> SceneInfo:
    scene = SceneInfo(
        entity_id,
        entity_name(hass, entity_id).strip(),
        _OWN_PLATFORM,
        area_id=area_of(hass, registry.async_get(entity_id)),
        key=config.id,
        edit_url=f"/config/scene/edit/{config.id}" if config.id else None,
    )
    for target, state in config.states.items():
        light = setting(target, state.state, state.attributes)
        light.name = name_in_scene(hass, target, state.attributes)
        is_light = target.split(".", 1)[0] in GROUP_DOMAINS
        if not exists(hass, target):
            light.problem = PROBLEM_MISSING
        elif is_light and state.state not in (STATE_ON, STATE_OFF):
            light.problem = PROBLEM_NO_SETTING
        (scene.lights if is_light else scene.others).append(light)
    return scene


def _other(
    hass: HomeAssistant,
    entry: er.RegistryEntry,
    reader: SceneReader | None,
    members: Mapping[str, Collection[str]],
) -> SceneInfo:
    scene = SceneInfo(
        entry.entity_id,
        entity_name(hass, entry.entity_id).strip(),
        entry.platform,
        area_id=area_of(hass, entry),
        known=False,
    )
    if reader is None:
        return scene
    try:
        scene.group, lights = reader.scene(hass, entry)
    except Exception:
        _LOGGER.exception("Could not read the scene %s", entry.entity_id)
        return scene
    scene.known = lights is not None
    if lights is None:
        lights = [SceneLight(e) for e in members.get(scene.group or "", ())]
    for light in lights:
        light.name = entity_name(hass, light.entity_id)
    scene.lights = lights
    if scene.area_id is None and scene.group:
        scene.area_id = area_of(hass, er.async_get(hass).async_get(scene.group))
    return scene
