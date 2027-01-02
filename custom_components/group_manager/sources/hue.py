"""Philips Hue rooms and zones: native Zigbee groups, shown, edited in the Hue app.

The hue integration makes one light for each room and zone of a bridge. Its
attributes have all that is necessary, so nothing here depends on the inside of
the integration: is_hue_group, entity_id (the lights) and lights (their names,
also of the ones with no entity).

An unavailable light has no attributes. The group then keeps the lights that it
had before, so a bridge that is away for a short time does not change the page.

A bridge of the first generation (square, API v1) does not tell the lights of a
group. Its groups are not shown.

What the buttons of a remote do is a "behavior instance" of the bridge. The
integration keeps these up to date, but shows no part of it, so HueReader uses its
bridge object. The settings of a remote have one part for each button: "buttons"
by the id of the button (dimmer switch), or "button1" to "button4" and "rotary" (tap
dial). "where" has the rooms, zones and lights, for all buttons or for each one.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator, Mapping
from typing import Any

from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er

from ..const import MECHANISM_NATIVE, PROTOCOL_ZIGBEE
from ..controls import Does, device_id
from ..integration import Integration, register
from ..model import Control, Group, area_of, make_member
from ..scenes import SceneLight, kelvin_of, setting
from . import WARNING_OTHER_MEMBERS, Parts, StaticSource

HUE_DOMAIN = "hue"
SOURCE_HUE = "hue"
HUE_GROUP_ATTR = "is_hue_group"


class HueSource(StaticSource):
    """The rooms and zones of each Hue bridge."""

    name = SOURCE_HUE

    def __init__(self) -> None:
        """No group is known yet."""
        # by registry id: the name, the lights, and if all lights have an entity
        self._known: dict[str, tuple[str, list[str], bool]] = {}

    @callback
    def groups(self, hass: HomeAssistant) -> list[Group]:
        """One group per room or zone that has lights."""
        registry = er.async_get(hass)
        known: dict[str, tuple[str, list[str], bool]] = {}
        groups = []
        for state in hass.states.async_all("light"):
            entry = registry.async_get(state.entity_id)
            if entry is None or entry.platform != HUE_DOMAIN:
                continue
            attributes = state.attributes
            members = attributes.get("entity_id")
            if attributes.get(HUE_GROUP_ATTR) and isinstance(members, (list, tuple, set)):
                found = (
                    str(attributes.get("friendly_name", state.entity_id)),
                    sorted(members),
                    len(attributes.get("lights") or ()) <= len(members),
                )
            elif state.state == STATE_UNAVAILABLE and entry.id in self._known:
                found = self._known[entry.id]
            else:
                continue
            known[entry.id] = found
            name, lights, exact = found
            if not lights:
                continue
            groups.append(
                Group(
                    id=f"{SOURCE_HUE}:{entry.unique_id}",
                    source=SOURCE_HUE,
                    name=name,
                    domain="light",
                    mechanism=MECHANISM_NATIVE,
                    entity_id=state.entity_id,
                    area_id=area_of(hass, entry),
                    members=[make_member(hass, light) for light in lights],
                    warnings=[] if exact else [WARNING_OTHER_MEMBERS],
                )
            )
        self._known = known
        return groups


# ---- the remotes ----

_ACTIONS = {
    "all_off": "off",
    "home_off": "off",
    "on_off": "toggle",
    "last_on": "on",
    "previous_state": "on",
    "dim_up": "brighter",
    "dim_down": "darker",
    "dim_alternate": "dim",
}
_EVENTS = {
    "on_short_release": "press",
    "on_long_press": "hold",
    "on_repeat": "hold",
    "on_dim_on": "turn",
    "on_dim_off": "turn",
}
# the dimmer switch: its buttons have a symbol, not a number
_DIMMER_MODELS = ("RWL02",)
_DIMMER_BUTTONS = {1: "On button", 2: "Brighter button", 3: "Darker button", 4: "Off button"}
_DIAL = "Dial"


def _action_words(action: Any) -> set[str]:
    """What one press or turn does."""
    if not isinstance(action, dict):
        return set()
    words: set[str] = set()
    named = action.get("action")
    if isinstance(named, dict):
        words |= {"scene"} if "recall" in named else set()
    elif named in _ACTIONS:
        words.add(_ACTIONS[named])
    for single in action.get("recall_single") or []:
        words |= _action_words(single)
    for key in ("recall_single_extended", "time_based_extended", "scene_cycle_extended"):
        if not isinstance(more := action.get(key), dict):
            continue
        if key == "scene_cycle_extended":
            words.add("next_scene")
        # a time slot has its own actions; without any, the bridge selects the light
        slots = [s for s in more.get("slots") or [] if isinstance(s, dict)]
        listed = [*(more.get("actions") or []), *(a for s in slots for a in s.get("actions") or [])]
        for single in listed:
            words |= _action_words(single)
        if not words:
            words.add("on")
        if (more.get("with_off") or {}).get("enabled"):
            words.add("off")
    return words


def _scene_ids(settings: Any) -> set[str]:
    """The scenes that an action recalls, in any of its forms."""
    if isinstance(settings, list):
        return {found for part in settings for found in _scene_ids(part)}
    if not isinstance(settings, dict):
        return set()
    recall = settings.get("recall")
    if isinstance(recall, dict) and recall.get("rtype") in ("scene", "smart_scene"):
        return {str(recall.get("rid"))}
    return {found for part in settings.values() for found in _scene_ids(part)}


class HueScenes:
    """The scenes of the rooms and zones, with the setting of each light."""

    platform = HUE_DOMAIN

    @callback
    def scene(
        self, hass: HomeAssistant, entry: er.RegistryEntry
    ) -> tuple[str | None, list[SceneLight] | None]:
        """A scene that changes with the time of day has no settings of its own."""
        config = hass.config_entries.async_get_entry(entry.config_entry_id or "")
        if config is None or config.state is not ConfigEntryState.LOADED:
            return None, None
        if config.runtime_data.api_version != 2:
            return None, None
        api = config.runtime_data.api
        registry = er.async_get(hass)
        group = api.scenes.get_group(entry.unique_id)
        room = getattr(group, "grouped_light", None)
        group_entity = room and registry.async_get_entity_id("light", HUE_DOMAIN, room)
        actions = getattr(api.scenes.get(entry.unique_id), "actions", None)
        if actions is None:
            return group_entity, None
        lights = []
        for action in actions:
            light = registry.async_get_entity_id("light", HUE_DOMAIN, action.target.rid)
            if light:
                lights.append(_hue_setting(light, action.action))
        return group_entity, lights


def _hue_setting(entity_id: str, action: Any) -> SceneLight:
    """The setting of one light, in the words of Home Assistant."""
    attributes: dict[str, Any] = {}
    if (dimming := action.dimming) is not None:
        attributes["brightness"] = dimming.brightness / 100 * 255
    white = action.color_temperature
    if white is not None and white.mirek:
        attributes["color_temp_kelvin"] = kelvin_of(white.mirek)
    elif action.color is not None:
        attributes["xy_color"] = (action.color.xy.x, action.color.xy.y)
    on = action.on is None or action.on.on
    return setting(entity_id, "on" if on else "off", attributes)


class HueReader:
    """The remotes that the user set in the Hue app."""

    name = "controls_hue"

    @callback
    def controls(self, hass: HomeAssistant) -> list[Control]:
        """One control per remote, also if its buttons do nothing."""
        found = []
        for entry in hass.config_entries.async_loaded_entries(HUE_DOMAIN):
            bridge = entry.runtime_data
            if bridge.api_version != 2:
                continue
            for instance in bridge.api.config.behavior_instance:
                settings = instance.configuration
                remote = (settings.get("device") or {}).get("rid")
                parts = dict(self._parts(settings))
                if instance.enabled and remote and parts:
                    found.append(self._control(hass, bridge.api, remote, settings, parts))
        return found

    @staticmethod
    def _parts(settings: Mapping[str, Any]) -> Iterator[tuple[str | int, dict[str, Any]]]:
        """The settings of each button: by its id, its number, or "rotary"."""
        for key, value in (settings.get("buttons") or {}).items():
            if isinstance(value, dict):
                yield key, value
        for key, value in settings.items():
            number = key.removeprefix("button")
            if isinstance(value, dict) and (key == "rotary" or number.isdigit()):
                yield (key if key == "rotary" else int(number)), value

    def _control(
        self,
        hass: HomeAssistant,
        api: Any,
        remote: str,
        settings: Mapping[str, Any],
        parts: Mapping[str | int, dict[str, Any]],
    ) -> Control:
        device = api.devices.get(remote)
        model = str(device.product_data.model_id if device else settings.get("model_id", ""))
        numbers = {b.id: b.metadata.control_id for b in api.sensors.button if b.owner.rid == remote}

        def name(number: int) -> str:
            symbol = _DIMMER_BUTTONS.get(number) if model.startswith(_DIMMER_MODELS) else None
            return symbol or f"Button {number}"

        does, scenes = Does(), Does()
        registry = er.async_get(hass)
        used: set[int] = set()
        for key, part in parts.items():
            number = numbers.get(key, 0) if isinstance(key, str) else key
            used.add(number)
            button = _DIAL if key == "rotary" else name(number) if number else "Button"
            targets = self._targets(hass, api, part.get("where") or settings.get("where") or [])
            for event, press in _EVENTS.items():
                words = _action_words(part.get(event))
                if key == "rotary" and event in part:
                    words.add("dim")  # what a dial is for; the settings do not say it
                for target in targets if words else ():
                    does.add(target, words, button, press)
                for scene_id in sorted(_scene_ids(part.get(event))):
                    if scene := registry.async_get_entity_id("scene", HUE_DOMAIN, scene_id):
                        scenes.add(scene, words & {"scene", "next_scene"}, button, press)
        buttons = [name(number) for number in sorted({*numbers.values(), *used} - {0})]
        if "rotary" in parts:
            buttons.append(_DIAL)
        return Control(
            id=f"hue:{remote}",
            kind=SOURCE_HUE,
            name=str(device.metadata.name) if device else "Hue remote",
            does=does.result(buttons),
            scenes=scenes.result(buttons),
            buttons=buttons,
            device_id=device_id(hass, identifiers={(HUE_DOMAIN, remote)}),
        )

    @staticmethod
    def _targets(hass: HomeAssistant, api: Any, where: Iterable[Any]) -> list[str]:
        """The entities of the rooms, zones or lights that a button controls."""
        registry = er.async_get(hass)
        found: dict[str, None] = {}

        def add(resource: str | None) -> bool:
            entity_id = resource and registry.async_get_entity_id("light", HUE_DOMAIN, resource)
            if entity_id:
                found[entity_id] = None
            return bool(entity_id)

        for place in where:
            group = place.get("group") or {}
            if items := place.get("items"):  # only some lights of the room
                for item in items:
                    add(item.get("rid"))
            elif group.get("rtype") == "bridge_home":  # the full home has no light entity
                for light in api.lights:
                    add(light.id)
            elif not (light_of := getattr(api.groups.get(group.get("rid")), "grouped_light", None)):
                continue  # the room is gone, or has no lights
            elif not add(light_of):
                # the user disabled the light of the room
                for light in api.groups.grouped_light.get_lights(light_of):
                    add(light.id)
        return list(found)


HUE = register(
    Integration(
        key=SOURCE_HUE,
        label="Philips Hue",
        where="the Hue app",
        domain=HUE_DOMAIN,
        platform=HUE_DOMAIN,
        protocol=PROTOCOL_ZIGBEE,
        native_groups=True,
        # the switches of a bridge turn its automations on and off; they are not devices
        group_domains=("light",),
        group_attribute=HUE_GROUP_ATTR,
        group_is_device=True,
        remotes=True,
        by_device=True,
        sender="The Hue bridge",
        reads="Hue remotes",
    )
)


def make(hass: HomeAssistant, options: Mapping[str, Any]) -> Parts:
    """The rooms and zones, and the remotes."""
    return Parts(sources=[HueSource()], readers=[HueReader()], scene_readers=[HueScenes()])
