"""deCONZ groups: native Zigbee groups, shown, edited in Phoscon.

The deconz integration keeps its gateway in the config entry's runtime_data
(DeconzHub). Its api.groups hold each group's light ids. A group's entity
has the unique id "<bridge id>-<deconz id>" (deconz/light.py, DeconzGroup);
a member light's entity has the light's own unique id, as a light or, for
power plugs, as a switch.

The integration does not see that a group is deleted: it keeps the group until
it loads again. So deCONZ is asked for its groups each time a panel opens, and
the ones that it does not have any more are hidden.

The group "Phoscon_All_Off" is hidden too: Phoscon makes it by itself, with all
lights in it. deCONZ does not mark it, so it is known by its name.

What the remotes do is in the rules of the gateway, which Phoscon makes.
"""

from __future__ import annotations

import asyncio
from collections.abc import Mapping
import logging
import re
from typing import Any

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.importlib import async_import_module

from ..const import MECHANISM_NATIVE, PROTOCOL_ZIGBEE
from ..controls import Does, button_name, device_id
from ..integration import Integration, register
from ..model import Control, Group, area_of, make_member
from ..scenes import SceneLight
from . import WARNING_OTHER_MEMBERS, Parts, StaticSource

_LOGGER = logging.getLogger(__name__)

DECONZ_DOMAIN = "deconz"
SOURCE_DECONZ = "deconz"
_TIMEOUT = 10  # seconds
_INTERNAL = "phoscon_all_off"


@callback
def loaded_hubs(hass: HomeAssistant) -> list[Any]:
    """The hub (DeconzHub) of each gateway that is loaded."""
    if DECONZ_DOMAIN not in hass.config.components:
        return []
    return [
        hub
        for entry in hass.config_entries.async_entries(DECONZ_DOMAIN)
        if entry.state is ConfigEntryState.LOADED
        and (hub := getattr(entry, "runtime_data", None)) is not None
    ]


@callback
def group_entity(registry: er.EntityRegistry, hub: Any, group: Any) -> str | None:
    """The entity of a deCONZ group."""
    return registry.async_get_entity_id("light", DECONZ_DOMAIN, f"{hub.bridgeid}-{group.deconz_id}")


@callback
def light_entity(registry: er.EntityRegistry, light: Any) -> str | None:
    """The entity of a deCONZ light, or of a power plug."""
    return registry.async_get_entity_id(
        "light", DECONZ_DOMAIN, light.unique_id
    ) or registry.async_get_entity_id("switch", DECONZ_DOMAIN, light.unique_id)


class DeconzSource(StaticSource):
    """The groups of each deCONZ gateway."""

    name = SOURCE_DECONZ

    def __init__(self) -> None:
        """No group is known to be deleted."""
        self._deleted: dict[str, frozenset[str]] = {}  # group ids by bridge id

    async def async_refresh(self, hass: HomeAssistant) -> bool:
        """Look which groups deCONZ does not have any more; True if that is different."""
        before = self._deleted
        deleted: dict[str, frozenset[str]] = {}
        for hub in loaded_hubs(hass):
            known = frozenset(str(group.resource_id) for group in hub.api.groups.values())
            try:
                async with asyncio.timeout(_TIMEOUT):
                    answer = await hub.api.request("get", "/groups")
            except Exception as err:
                # not the message: it can have the address with the API key
                _LOGGER.debug("Could not read the groups of deCONZ: %s", type(err).__name__)
                answer = None
            if isinstance(answer, dict):
                deleted[hub.bridgeid] = known - answer.keys()
            elif hub.bridgeid in before:
                deleted[hub.bridgeid] = before[hub.bridgeid]
        self._deleted = deleted
        return {k: v for k, v in before.items() if v} != {k: v for k, v in deleted.items() if v}

    @callback
    def groups(self, hass: HomeAssistant) -> list[Group]:
        """One group per deCONZ group that has lights."""
        registry = er.async_get(hass)
        groups = []
        for hub in loaded_hubs(hass):
            lights = hub.api.lights.lights
            deleted = self._deleted.get(hub.bridgeid, frozenset())
            for group in hub.api.groups.values():
                if not group.lights or group.resource_id in deleted:
                    continue
                if group.name.lower() == _INTERNAL:
                    continue
                entity_id = group_entity(registry, hub, group)
                members = []
                for light_id in group.lights:
                    if (light := lights.get(light_id)) is None:
                        continue
                    if member := light_entity(registry, light):
                        members.append(make_member(hass, member))
                groups.append(
                    Group(
                        id=f"{SOURCE_DECONZ}:{hub.bridgeid}:{group.resource_id}",
                        source=SOURCE_DECONZ,
                        name=group.name,
                        domain="light",
                        mechanism=MECHANISM_NATIVE,
                        entity_id=entity_id,
                        area_id=area_of(hass, registry.async_get(entity_id)) if entity_id else None,
                        edit_url=f"/config/integrations/integration/{DECONZ_DOMAIN}",
                        members=members,
                        warnings=[]
                        if len(members) == len(group.lights)
                        else [WARNING_OTHER_MEMBERS],
                    )
                )
        return groups


# ---- the rules ----

# deCONZ keeps the rules of a remote that was removed from it
WARNING_SENSOR_MISSING = "sensor_missing"
_DEVICE_TRIGGERS = "homeassistant.components.deconz.device_trigger"
_SENSOR = re.compile(r"^/sensors/([^/]+)/(?:state|config)/(\w+)$")
_ACTED_ON = re.compile(r"^/(groups|lights)/([^/]+)(?:/|$)")
# the states that a press or a turn changes; the other conditions of the rule only limit it
_PRESSED = frozenset({"buttonevent", "gesture", "angle", "expectedrotation"})
# the last digit of a button event: 2001 is button 2, held; 3 is the end of that
_PRESS_CODES = {0: "press", 1: "hold", 2: "press", 4: "double", 5: "triple"}


class DeconzReader:
    """The rules in each deCONZ gateway. deCONZ does not tell when they change."""

    name = "controls_deconz"

    def __init__(self) -> None:
        """Nothing is read yet."""
        self._rules: dict[str, dict[str, Any]] = {}  # by bridge id
        self._error: Exception | None = None
        # the button names of each remote: {model: {(press type, button): {"event": code}}}
        self._models: dict[str, dict[tuple[str, str], dict[str, int]]] = {}

    async def async_refresh(self, hass: HomeAssistant) -> bool:
        """Ask each gateway for its rules; True if something is different."""
        before = (self._rules, repr(self._error))
        if not self._models and loaded_hubs(hass):
            try:
                self._models = (await async_import_module(hass, _DEVICE_TRIGGERS)).REMOTES
            except (ImportError, AttributeError):
                _LOGGER.debug("No button names from the deCONZ integration")
        rules: dict[str, dict[str, Any]] = {}
        error: Exception | None = None
        for hub in loaded_hubs(hass):
            try:
                async with asyncio.timeout(_TIMEOUT):
                    answer = await hub.api.request("get", "/rules")
                rules[hub.bridgeid] = answer if isinstance(answer, dict) else {}
            except Exception as err:
                # not the message: it can have the address with the API key
                _LOGGER.warning("Could not read the rules of deCONZ: %s", type(err).__name__)
                error = HomeAssistantError(f"deCONZ did not answer ({type(err).__name__})")
                if hub.bridgeid in self._rules:
                    rules[hub.bridgeid] = self._rules[hub.bridgeid]
        self._rules, self._error = rules, error
        return before != (rules, repr(error))

    @callback
    def diagnostics(self, hass: HomeAssistant) -> list[dict[str, Any]]:
        """The rules without what they send, and the ids of the sensors that deCONZ has."""
        return [
            {
                "sensors": sorted(hub.api.sensors.keys()),
                "rules": {
                    rule_id: {
                        "name": rule.get("name"),
                        "status": rule.get("status"),
                        "conditions": [
                            [c.get("address"), c.get("operator"), c.get("value")]
                            for c in rule.get("conditions") or []
                        ],
                        "actions": [a.get("address") for a in rule.get("actions") or []],
                    }
                    for rule_id, rule in self._rules.get(hub.bridgeid, {}).items()
                    if isinstance(rule, dict)
                },
            }
            for hub in loaded_hubs(hass)
        ]

    @callback
    def controls(self, hass: HomeAssistant) -> list[Control]:
        """One control per remote, also with no rules; the rules with no remote are one control."""
        if self._error is not None and not self._rules:
            raise self._error
        registry = er.async_get(hass)
        found: list[Control] = []
        for hub in loaded_hubs(hass):
            rules = self._rules.get(hub.bridgeid)
            if rules is None:  # not read yet
                continue
            does: dict[str, Does] = {
                sensor_id: Does()
                for sensor_id, sensor in hub.api.sensors.items()
                if getattr(sensor, "type", "") == "ZHASwitch"
            }
            scenes: dict[str, Does] = {}
            for rule in rules.values():
                if not isinstance(rule, dict) or rule.get("status", "enabled") != "enabled":
                    continue
                for scene, words in _rule_scenes(registry, hub, rule).items():
                    for sensor_id, event in _rule_sensors(hub, rule).items():
                        part, press = self._button(hub, sensor_id, event)
                        scenes.setdefault(sensor_id, Does()).add(scene, words, part, press)
                        does.setdefault(sensor_id, Does())
                for target, words in _rule_does(registry, hub, rule).items():
                    for sensor_id, event in _rule_sensors(hub, rule).items():
                        part, press = self._button(hub, sensor_id, event)
                        does.setdefault(sensor_id, Does()).add(target, words, part, press)
            for sensor_id, collected in does.items():
                sensor = hub.api.sensors.get(sensor_id)
                buttons = self._buttons(sensor)
                name = str(sensor.name) if sensor else "Old remote"
                found.append(
                    Control(
                        # "sensor", because a group can have the same number
                        id=f"deconz:{hub.bridgeid}:sensor:{sensor_id}",
                        kind="deconz",
                        name=name if sensor_id else "Automation in deCONZ",
                        does=collected.result(buttons),
                        scenes=scenes[sensor_id].result(buttons) if sensor_id in scenes else {},
                        buttons=buttons,
                        # the serial number is the first part, as in the deCONZ integration
                        device_id=device_id(
                            hass,
                            identifiers={
                                ("deconz", str(getattr(sensor, "unique_id", "")).split("-")[0])
                            },
                        ),
                        warning=WARNING_SENSOR_MISSING if sensor_id and not sensor else None,
                    )
                )
        return found

    def _model(self, sensor: Any) -> dict[int, str]:
        """The names of a remote's buttons, by number."""
        triggers = self._models.get(str(getattr(sensor, "model_id", "")), {})
        subtypes = {subtype for _, subtype in triggers}
        return {
            trigger["event"] // 1000: button_name(subtype, subtypes)
            for (_, subtype), trigger in triggers.items()
            if trigger.get("event", 0) >= 1000
        }

    def _buttons(self, sensor: Any) -> list[str]:
        return [name for _, name in sorted(self._model(sensor).items())]

    def _button(self, hub: Any, sensor_id: str, event: int) -> tuple[str, str]:
        """The name of the button of an event, and how it is pressed."""
        if event < 1000:
            return "", ""
        number, code = divmod(event, 1000)
        names = self._model(hub.api.sensors.get(sensor_id))
        return names.get(number, f"Button {number}"), _PRESS_CODES.get(code, "")


def _rule_does(registry: er.EntityRegistry, hub: Any, rule: dict[str, Any]) -> dict[str, set[str]]:
    """What a rule does with the entities of its groups and lights."""
    does: dict[str, set[str]] = {}
    for action in rule.get("actions") or []:
        address = str(action.get("address", ""))
        if not (match := _ACTED_ON.match(address)):
            continue
        if match[1] == "groups":
            group = hub.api.groups.get(match[2])
            entity_id = group_entity(registry, hub, group) if group else None
        else:
            light = hub.api.lights.lights.get(match[2])
            entity_id = light_entity(registry, light) if light else None
        if entity_id:
            if "/scenes/" in address:
                words = {_SCENES.get(address.split("/")[4], "scene")}
            else:
                words = _body_words(action.get("body"))
            does.setdefault(entity_id, set()).update(words)
    return does


_SCENES = {"next": "next_scene", "prev": "previous_scene"}


def _rule_scenes(
    registry: er.EntityRegistry, hub: Any, rule: dict[str, Any]
) -> dict[str, set[str]]:
    """The scenes that a rule activates: one, or for next and previous all of the group."""
    found: dict[str, set[str]] = {}
    for action in rule.get("actions") or []:
        parts = str(action.get("address", "")).split("/")  # /groups/5/scenes/1/recall
        if len(parts) < 5 or parts[1] != "groups" or parts[3] != "scenes":
            continue
        prefix = f"{hub.bridgeid}/groups/{parts[2]}/scenes/"
        if word := _SCENES.get(parts[4]):
            for entry in registry.entities.values():
                if entry.platform == DECONZ_DOMAIN and entry.unique_id.startswith(prefix):
                    found.setdefault(entry.entity_id, set()).add(word)
        elif scene := registry.async_get_entity_id("scene", DECONZ_DOMAIN, prefix + parts[4]):
            found.setdefault(scene, set()).add("scene")
    return found


class DeconzScenes:
    """The scenes of the groups. Their settings are only in deCONZ."""

    platform = DECONZ_DOMAIN

    @callback
    def scene(
        self, hass: HomeAssistant, entry: er.RegistryEntry
    ) -> tuple[str | None, list[SceneLight] | None]:
        """The group of a scene, from its id: <bridge>/groups/5/scenes/1."""
        address, found, _ = entry.unique_id.partition("/scenes/")
        bridge, _, group = address.partition("/")
        if not found:
            return None, None
        registry = er.async_get(hass)
        return registry.async_get_entity_id("light", DECONZ_DOMAIN, f"{bridge}-/{group}"), None


_FULL = 250  # deCONZ's brightness is 0 to 255; a button that is held goes to one end
_LOW = 10


def _body_words(body: Any) -> set[str]:
    """What a deCONZ command does."""
    if not isinstance(body, dict):
        return set()
    words = set()
    if body.get("toggle"):
        words.add("toggle")
    if isinstance(body.get("on"), bool):
        words.add("on" if body["on"] else "off")
    if step := body.get("bri_inc"):  # 0 stops
        words.add("brighter" if step > 0 else "darker")
    if isinstance(level := body.get("bri"), int):
        words.add("brighter" if level >= _FULL else "darker" if level <= _LOW else "dim")
    if body.get("ct") or body.get("ct_inc"):
        words.add("white")
    if any(key in body for key in ("hue", "sat", "xy", "effect")):
        words.add("color")
    return words


def _rule_sensors(hub: Any, rule: dict[str, Any]) -> dict[str, int]:
    """The remotes (or motion sensors) that start a rule, by id, with the button event.

    The id is empty for a rule that no remote or sensor starts, such as a schedule.
    """
    pressed: dict[str, int] = {}
    others: dict[str, int] = {}
    for condition in rule.get("conditions") or []:
        if not (match := _SENSOR.match(str(condition.get("address", "")))):
            continue
        sensor = _deconz_sensor(hub, match[1])
        sensor_id = match[1] if sensor is None else str(sensor.resource_id)
        if match[2] in _PRESSED:
            value = str(condition.get("value", ""))
            pressed[sensor_id] = int(value) if value.isdigit() else 0
        elif match[2] != "lastupdated" and getattr(sensor, "type", "") != "Daylight":
            others[sensor_id] = 0
    return pressed or others or {"": 0}


def _deconz_sensor(hub: Any, sensor_id: str) -> Any:
    """The sensor with this id; deCONZ also accepts a sensor's unique id as its id."""
    if (sensor := hub.api.sensors.get(sensor_id)) is not None or ":" not in sensor_id:
        return sensor
    wanted = sensor_id.lower()
    return next(
        (
            s
            for s in hub.api.sensors.values()
            if str(getattr(s, "unique_id", None) or "").lower().startswith(wanted)
        ),
        None,
    )


DECONZ = register(
    Integration(
        key=SOURCE_DECONZ,
        label="deCONZ",
        where="deCONZ (Phoscon)",
        domain=DECONZ_DOMAIN,
        platform=DECONZ_DOMAIN,
        protocol=PROTOCOL_ZIGBEE,
        native_groups=True,
        group_domains=("light",),
        group_attribute="is_deconz_group",
        group_is_device=True,
        remotes=True,
        by_device=True,
        sender="The deCONZ gateway",
        reads="deCONZ rules",
        rule="deCONZ rule",
    )
)


def make(hass: HomeAssistant, options: Mapping[str, Any]) -> Parts:
    """The groups and the rules of each gateway."""
    return Parts(sources=[DeconzSource()], readers=[DeconzReader()], scene_readers=[DeconzScenes()])
