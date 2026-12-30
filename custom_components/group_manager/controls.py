"""What controls each light, switch and group: automations, scripts, and remotes.

One reader for each place a remote can be tied to a light. A reader only
reads: changes are made where the binding is. A reader that fails is logged
and reported (index.py); the others still count.

* AutomationReader: the automations and scripts that are loaded. A Zigbee2MQTT
  remote can start them through its MQTT topic; Z2mSource knows whose topic it is.
* BilresaReader: the bindings of the IKEA BILRESA integration (HACS).
* DeconzReader: the rules in the deCONZ gateway, which Phoscon makes.
* Z2mReader: the Zigbee bindings that Zigbee2MQTT publishes.
* ZhaReader: the Zigbee bindings of a ZHA remote. ZHA does not know them, so
  the remote is asked, and only when the user wants it: it must be awake.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
import json
import logging
import re
from typing import Any, ClassVar, Protocol

from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.helpers.importlib import async_import_module
from homeassistant.helpers.storage import Store
from homeassistant.helpers.target import TargetSelection, async_extract_referenced_entity_ids
from homeassistant.util import dt as dt_util

from .const import DOMAIN, GROUP_DOMAINS
from .model import Z2M_ID_PREFIX, Control, device_entities, device_name, entity_name
from .networks import matter_nodes
from .sources.deconz import group_entity, light_entity, loaded_hubs
from .sources.z2m import GROUP_ID_PREFIX, MQTT_DOMAIN, Z2mSource
from .sources.zha import ZHA_DOMAIN, ZIGBEE_CONNECTION
from .suggestions import (
    CONDITIONS,
    NESTED,
    Resolver,
    actions_of,
    as_list,
    loaded_configurations,
    make_resolver,
)

_LOGGER = logging.getLogger(__name__)

WARNING_REMOTE_MISSING = "remote_missing"
# deCONZ keeps the rules of a remote that was removed from it
WARNING_SENSOR_MISSING = "sensor_missing"

# What a control does, in the order the page shows it. brighter and darker go one way, dim
# goes both ways; white is the color temperature.
WORDS = (
    "toggle",
    "on",
    "off",
    "brighter",
    "darker",
    "dim",
    "white",
    "color",
    "scene",
    "next_scene",
    "previous_scene",
)
# how a button is used; "" if that is not known
PRESSES = ("", "turn", "press", "double", "triple", "hold")

_ON_OFF = frozenset({"turn_on", "turn_off", "toggle"})
# the actions of lights and switches, also the device actions
_VERB_WORDS = {
    "turn_on": "on",
    "turn_off": "off",
    "toggle": "toggle",
    "brightness_increase": "brighter",
    "brightness_decrease": "darker",
}
_TARGET_KEYS = ("entity_id", "device_id", "area_id", "floor_id", "label_id")
_DEVICE_ID = re.compile(r"\b[0-9a-f]{32}\b")
_ENTITY_ID = re.compile(rf"\b(?:{'|'.join(GROUP_DOMAINS)})\.[a-z0-9_]+\b")
_EVENT_ENTITY_ID = re.compile(r"\bevent\.[a-z0-9_]+\b")
_ACTION = re.compile(r"^\w+$")
# the older action sensor of a Zigbee2MQTT remote, by platform and unique id
_Z2M_ACTION_SENSOR = re.compile(r"^mqtt:0x[0-9a-f]+_action_")


class Reader(Protocol):
    """One place that ties remotes or automations to lights."""

    name: str

    def controls(self, hass: HomeAssistant) -> list[Control]:
        """What this reader knows now (in the event loop)."""


class Does:
    """Collects what a control does: words by entity, button and press."""

    def __init__(self) -> None:
        """Nothing yet."""
        self._words: dict[str, dict[tuple[str, str], set[str]]] = {}

    def add(self, target: str, words: Iterable[str], part: str = "", press: str = "") -> None:
        """This button does this with this entity."""
        by_button = self._words.setdefault(target, {})
        if words := set(words):
            by_button.setdefault((part, press), set()).update(words)

    def result(self, buttons: Sequence[str] = ()) -> dict[str, list[dict[str, Any]]]:
        """For Control.does, in the order of the buttons."""

        def order(item: tuple[tuple[str, str], set[str]]) -> tuple[int, str, int]:
            part, press = item[0]
            position = buttons.index(part) if part in buttons else len(buttons)
            return position, part, PRESSES.index(press)

        return {
            target: [
                {"part": part, "press": press, "does": self._merged(words, press)}
                for (part, press), words in sorted(by_button.items(), key=order)
            ]
            for target, by_button in sorted(self._words.items())
        }

    @staticmethod
    def _merged(words: set[str], press: str) -> list[str]:
        """One press that does both of a pair changes between them."""
        if press and {"on", "off"} <= words:
            words = words - {"on", "off"} | {"toggle"}
        if {"brighter", "darker"} <= words:
            words = words - {"brighter", "darker"} | {"dim"}
        return [word for word in WORDS if word in words]


# The names that Home Assistant's device triggers have for buttons and presses.
_BUTTON_NAMES = {
    "turn_on": "On button",
    "turn_off": "Off button",
    "dim_up": "Brighter button",
    "dim_down": "Darker button",
    "left": "Left button",
    "right": "Right button",
    "open": "Open button",
    "close": "Close button",
}
_PRESS_TYPES = {
    "short_press": "press",
    "short_release": "press",
    "long_press": "hold",
    "double_press": "double",
    "triple_press": "triple",
}


def _button_name(subtype: str, subtypes: Iterable[str] = ()) -> str:
    """The name of a button for people; one button for on and off is the On/off button."""
    if subtype == "turn_on" and (subtypes := set(subtypes)) and "turn_off" not in subtypes:
        return "On/off button"
    # a remote with one button has no name for it
    return _BUTTON_NAMES.get(subtype) or subtype.replace("_", " ").capitalize() or "Button"


def _action_name(action: Any) -> str:
    """The name of a Zigbee2MQTT action, for example "on_press"; "" for a template or a list."""
    return _button_name(action) if isinstance(action, str) and _ACTION.match(action) else ""


# ---- automations and scripts ----


class AutomationReader:
    """The automations and scripts that switch or dim something."""

    name = "controls_automation"

    def __init__(self, z2m: Z2mSource | None = None) -> None:
        """z2m: knows which device sends on a topic."""
        self._z2m = z2m

    @callback
    def controls(self, hass: HomeAssistant) -> list[Control]:
        """One control per automation; a second one for what its templates select."""
        resolver = make_resolver(hass)
        found = []
        for entity_id, config, edit_url in loaded_configurations(hass):
            try:
                fixed, selected = _targets(hass, actions_of(config), resolver)
                triggers = _triggers(hass, config, self._z2m)
            except Exception:
                _LOGGER.exception("Could not read what %s controls", entity_id)
                continue
            for actions, certain in ((fixed, True), (selected, False)):
                does = Does()
                for target, words in actions.items():
                    if certain or target not in fixed:
                        does.add(target, words)
                if targets := does.result():
                    found.append(
                        Control(
                            id=entity_id if certain else f"{entity_id}:template",
                            kind=entity_id.split(".", 1)[0],
                            name=entity_name(hass, entity_id),
                            does=targets,
                            triggers=triggers,
                            certain=certain,
                            entity_id=entity_id,
                            edit_url=edit_url,
                        )
                    )
        return found


def _steps(step: Any) -> Iterator[dict[str, Any]]:
    """Every action, in every branch, that is not disabled."""
    if isinstance(step, list):
        for inner in step:
            yield from _steps(inner)
        return
    if not isinstance(step, dict) or step.get("enabled", True) is not True:
        return
    if any(key in step for key in CONDITIONS):
        return
    if any(key in step for key in ("action", "service", "device_id")):
        yield step
        return
    for key in NESTED:
        yield from _steps(step.get(key))


def _words(verb: str, data: Any) -> set[str]:
    """What an action does with its lights."""
    words = {_VERB_WORDS[verb]} if verb in _VERB_WORDS else set()
    if verb == "turn_on" and isinstance(data, dict):
        keys = " ".join(data)
        found = {
            word
            for word, pattern in (
                ("dim", "brightness"),
                ("white", "color_temp|kelvin"),
                ("color", "rgb|hs_color|xy_color|color_name|effect"),
            )
            if re.search(pattern, keys)
        }
        return found or words
    return words


def _targets(
    hass: HomeAssistant, actions: Any, resolver: Resolver
) -> tuple[dict[str, set[str]], dict[str, set[str]]]:
    """What these actions do with the entities they name, and with the ones in templates."""
    fixed: dict[str, set[str]] = {}
    selected: dict[str, set[str]] = {}
    for step in _steps(actions):
        name = step.get("action") or step.get("service")
        if isinstance(name, str):
            domain, _, verb = name.partition(".")
            if domain == "homeassistant" and (verb in _ON_OFF or "{" in verb):
                domains = GROUP_DOMAINS
            elif domain in GROUP_DOMAINS:
                domains = (domain,)
            else:
                continue
            places = [step, step.get("target"), step.get("data")]
            words = _words(verb, step.get("data"))
        elif step.get("domain") in GROUP_DOMAINS:
            # a device action: the device is where the entity is, not a target of its own
            domains = (step["domain"],)
            places = [{"entity_id": step.get("entity_id")}]
            words = _words(str(step.get("type")), step)
        else:
            continue
        for place in places:
            in_fixed, in_template = _place(hass, place, resolver, domains)
            for entities, result in ((in_fixed, fixed), (in_template, selected)):
                for entity_id in entities:
                    if entity_id.split(".", 1)[0] in domains:
                        result.setdefault(entity_id, set()).update(words)
    return fixed, selected


def _place(
    hass: HomeAssistant, place: Any, resolver: Resolver, domains: tuple[str, ...]
) -> tuple[set[str], set[str]]:
    """The entities in one target: fixed ones, and the ones a template can select."""
    if isinstance(place, str):
        return set(), _in_template(place, resolver)
    if not isinstance(place, dict):
        return set(), set()
    fixed: set[str] = set()
    selected: set[str] = set()
    groupings: dict[str, list[str]] = {}
    for key in _TARGET_KEYS:
        for value in as_list(place.get(key)):
            if not isinstance(value, str):
                continue
            if "{" in value:
                selected |= _in_template(value, resolver)
            elif value == "all" and key == "entity_id":
                fixed.update(hass.states.async_entity_ids(domains))
            elif key == "entity_id":
                parts = (resolver.entity(part.strip()) for part in value.split(","))
                fixed.update(part for part in parts if part)
            else:
                groupings.setdefault(key, []).append(value)
    if groupings:
        found = async_extract_referenced_entity_ids(
            hass, TargetSelection(groupings), expand_group=False
        )
        fixed |= found.referenced | found.indirectly_referenced
    return fixed, selected


def _in_template(text: str, resolver: Resolver) -> set[str]:
    """The entities, and the devices' entities, that a template names."""
    found = {e for e in map(resolver.entity, _ENTITY_ID.findall(text)) if e}
    for key in _DEVICE_ID.findall(text):  # a device's id, or an entity's registry id
        if (entity_id := resolver.entity(key)) is not None:
            found.add(entity_id)
        else:
            found.update(resolver.device(key))
    return found


def _triggers(
    hass: HomeAssistant, config: dict[str, Any], z2m: Z2mSource | None = None
) -> list[dict[str, Any]]:
    """The devices whose buttons or states start an automation, with the button if it is known."""
    devices = dr.async_get(hass)
    entities = er.async_get(hass)
    found: list[dict[str, Any]] = []

    def add(
        name: str, device: dr.DeviceEntry | None, *, remote: bool, part: str = "", press: str = ""
    ) -> None:
        item = {
            "name": name,
            "part": part,
            "press": press,
            "remote": remote,
            "device_id": device.id if device else None,
        }
        if item not in found:
            found.append(item)

    for trigger in as_list(config.get("triggers", config.get("trigger"))):
        if not isinstance(trigger, dict) or trigger.get("enabled", True) is not True:
            continue
        kind, subtype = str(trigger.get("type", "")), trigger.get("subtype")
        device_id = trigger.get("device_id")
        if isinstance(device_id, str) and (device := devices.async_get(device_id)):
            press = _PRESS_TYPES.get(kind.removeprefix("remote_button_"), "")
            part = _button_name(subtype) if isinstance(subtype, str) else ""
            add(device_name(device), device, remote=bool(part), part=part, press=press)
        topic = trigger.get("topic")
        if z2m and isinstance(topic, str) and (sender := z2m.sender(topic)):
            ieee, action = sender
            # the topic of the device has all its values; a remote has its button in "action"
            action = action or "action" in str(trigger.get("value_template", ""))
            key = (MQTT_DOMAIN, f"{Z2M_ID_PREFIX}{ieee}")
            for device in devices.async_get_devices(identifiers={key})[:1]:
                part = _action_name(trigger.get("payload")) if action else ""
                add(device_name(device), device, remote=action, part=part)
        for entity_id in as_list(trigger.get("entity_id")):
            entry = entities.async_get(entity_id) if isinstance(entity_id, str) else None
            if entry is None or not _Z2M_ACTION_SENSOR.match(f"{entry.platform}:{entry.unique_id}"):
                continue
            if entry.device_id and (device := devices.async_get(entry.device_id)):
                part = _action_name(trigger.get("to"))
                add(device_name(device), device, remote=True, part=part)
        data = trigger.get("event_data")
        device_id = data.get("device_id") if isinstance(data, dict) else None
        if isinstance(device_id, str) and (device := devices.async_get(device_id)):
            add(device_name(device), device, remote=True)
        for entity_id in _EVENT_ENTITY_ID.findall(json.dumps(trigger, default=str)):
            if (entry := entities.async_get(entity_id)) is None:
                continue
            device = devices.async_get(entry.device_id) if entry.device_id else None
            name = device_name(device) if device else entity_name(hass, entity_id)
            add(name, device, remote=device is not None)
    return found


# ---- IKEA BILRESA ----

BILRESA_DOMAIN = "ikea_bilresa"
_BILRESA_MODES = {"brightness": "dim", "color_temp": "white", "color": "color"}
_BILRESA_RAMPS = {"up": "brighter", "down": "darker"}


class BilresaReader:
    """The bindings of the IKEA BILRESA integration: one subentry per channel or button."""

    name = "controls_bilresa"

    @callback
    def controls(self, hass: HomeAssistant) -> list[Control]:
        """One control per remote that has a light or a switch."""
        remotes: dict[str, dr.DeviceEntry] = {}
        for node_id, device in matter_nodes(hass):
            remotes.setdefault(str(node_id), device)
        registry = er.async_get(hass)
        found: dict[str, tuple[str, str | None, Does, set[str]]] = {}
        for entry in hass.config_entries.async_loaded_entries(BILRESA_DOMAIN):
            for subentry in entry.subentries.values():
                if subentry.subentry_type != "binding":
                    continue
                data = subentry.data
                node = str(data.get("node_id"))
                endpoint = data.get("endpoint")
                part = f"Button {endpoint}" if endpoint else f"Channel {data.get('channel')}"
                for target, press, word in _bilresa_does(data):
                    if target.split(".", 1)[0] not in GROUP_DOMAINS or not (
                        registry.async_get(target) or hass.states.get(target)
                    ):
                        continue
                    if node not in found:
                        remote = remotes.get(node)
                        # the title is "<remote> · CH 1"
                        name = device_name(remote) if remote else subentry.title.split(" · ")[0]
                        # with no Matter device at all, Matter itself is not ready
                        missing = WARNING_REMOTE_MISSING if remotes and not remote else None
                        found[node] = (name, missing, Does(), set())
                    found[node][2].add(target, [word], part, press)
                    found[node][3].add(part)
        return [
            Control(
                id=f"bilresa:{node}",
                kind="bilresa",
                name=name,
                does=does.result(),
                buttons=_bilresa_buttons(parts),
                warning=missing,
                edit_url="/ikea-bilresa",
                device_id=remotes[node].id if node in remotes else None,
            )
            for node, (name, missing, does, parts) in found.items()
        ]


def _bilresa_buttons(used: set[str]) -> list[str]:
    """The scroll wheel has three channels, the dual button two buttons."""
    if any(part.startswith("Channel") for part in used):
        return ["Channel 1", "Channel 2", "Channel 3"]
    return ["Button 1", "Button 2"]


def _bilresa_does(data: Mapping[str, Any]) -> list[tuple[str, str, str]]:
    """What a channel or button does: (target, press, word)."""
    found: list[tuple[str, str, str]] = []

    def add(target: Any, press: str, word: str | None) -> None:
        if isinstance(target, str) and word:
            found.append((target, press, word))

    target = data.get("target")
    if "mode" in data:
        add(target, "turn", _BILRESA_MODES.get(data["mode"]))
    if data.get("scenes"):  # a press goes to the next scene, in place of the click action
        add(target, "press", "next_scene")
    elif (click := data.get("click_action", "toggle")) in ("on", "off", "toggle"):
        add(data.get("click_target") or target, "press", click)
    add(data.get("double_press_target"), "double", "toggle")
    add(data.get("triple_press_target"), "triple", "toggle")
    hold = data.get("hold_action", "toggle")
    if hold == "ramp":
        ramp = _BILRESA_RAMPS.get(data.get("ramp_direction", ""), "dim")
        add(data.get("hold_target") or target, "hold", ramp)
    elif hold == "toggle":
        add(data.get("hold_target"), "hold", "toggle")
    return found


# ---- deCONZ rules ----

_DEVICE_TRIGGERS = "homeassistant.components.deconz.device_trigger"
_DECONZ_TIMEOUT = 10  # seconds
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
                async with asyncio.timeout(_DECONZ_TIMEOUT):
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
            for rule in rules.values():
                if not isinstance(rule, dict) or rule.get("status", "enabled") != "enabled":
                    continue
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
                        buttons=buttons,
                        # the serial number is the first part, as in the deCONZ integration
                        device_id=_device_id(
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
            trigger["event"] // 1000: _button_name(subtype, subtypes)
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


# ---- Zigbee bindings: Zigbee2MQTT and ZHA ----


class Z2mReader:
    """The bindings Zigbee2MQTT publishes with its devices."""

    name = "controls_z2m"

    # the clusters that control a light or switch; the others only report
    _CLUSTERS: ClassVar = {
        "genOnOff": ("on", "off"),
        "genLevelCtrl": ("dim",),
        "lightingColorCtrl": ("color",),
        "genScenes": ("scene",),
    }

    def __init__(self, source: Z2mSource) -> None:
        """The source follows the topic."""
        self._source = source

    @callback
    def controls(self, hass: HomeAssistant) -> list[Control]:
        """One control per device that is bound to a group, light or switch."""
        found = []
        for device in self._source.bound:
            does = Does()
            for binding in device["bindings"]:
                target = binding.get("target") or {}
                if (words := self._CLUSTERS.get(binding.get("cluster"))) is None:
                    continue
                if target.get("type") == "group":
                    key = f"{GROUP_ID_PREFIX}{target.get('id')}"
                else:  # the coordinator has no lights or switches, so it adds none
                    key = f"{Z2M_ID_PREFIX}{target.get('ieee_address')}"
                for entity_id in _device_targets(hass, identifiers={(MQTT_DOMAIN, key)}):
                    does.add(entity_id, words)
            if result := does.result():
                found.append(
                    Control(
                        id=f"z2m:{device['ieee_address']}",
                        kind="z2m",
                        name=device["name"],
                        does=result,
                        device_id=_device_id(
                            hass,
                            identifiers={(MQTT_DOMAIN, f"{Z2M_ID_PREFIX}{device['ieee_address']}")},
                        ),
                    )
                )
        return found


@callback
def _device_id(hass: HomeAssistant, **lookup: Any) -> str | None:
    """The device with this identifier or connection."""
    devices = dr.async_get(hass).async_get_devices(**lookup)
    return devices[0].id if devices else None


@callback
def _device_targets(hass: HomeAssistant, **lookup: Any) -> list[str]:
    """The lights and switches of the device with this identifier or connection."""
    devices = dr.async_get(hass).async_get_devices(**lookup)
    return device_entities(hass, devices[0].id, GROUP_DOMAINS) if devices else []


_STORAGE_VERSION = 1
_ZHA_TIMEOUT = 30  # seconds to press a button on the remote
_ZHA_RETRY = 0.5  # seconds between two tries
_ADDRESS_GROUP = 1  # a binding to a group; 3 is a binding to a device


class ReadError(HomeAssistantError):
    """A remote's bindings could not be read; the message is for the user."""

    def __init__(self, code: str, message: str) -> None:
        """The code is for the panel."""
        super().__init__(message)
        self.code = code


def _zha_device_proxy(hass: HomeAssistant, device_id: str) -> Any:
    """ZHA's proxy of a device; imported here, so Group Manager loads without ZHA."""
    from homeassistant.components.zha.helpers import (  # noqa: PLC0415
        async_get_zha_device_proxy,
    )

    return async_get_zha_device_proxy(hass, device_id)


class ZhaReader:
    """The bindings of ZHA remotes, as each remote sent them when it was asked last."""

    name = "controls_zha"

    _CLUSTERS: ClassVar = {
        0x0006: ("on", "off"),
        0x0008: ("dim",),
        0x0300: ("color",),
        0x0005: ("scene",),
    }

    def __init__(
        self,
        hass: HomeAssistant,
        device_proxy: Callable[[HomeAssistant, str], Any] = _zha_device_proxy,
    ) -> None:
        """The device proxy comes from ZHA; the tests hand in their own."""
        self._device_proxy = device_proxy
        self._store: Store[dict[str, Any]] = Store(hass, _STORAGE_VERSION, f"{DOMAIN}.zha_bindings")
        # by the remote's address: {read_at, groups: [[cluster, id]],
        # devices: [[cluster, address]]}
        self._read: dict[str, dict[str, Any]] = {}

    async def async_load(self) -> None:
        """The bindings read before."""
        self._read = await self._store.async_load() or {}

    async def async_read(self, hass: HomeAssistant, device_id: str) -> int:
        """Ask a remote for its binding table; the number of targets it controls."""
        device = dr.async_get(hass).async_get(device_id)
        ieee = _zigbee_address(device) if device else None
        if ieee is None or not hass.config_entries.async_loaded_entries(ZHA_DOMAIN):
            raise ReadError("not_found", "ZHA does not have this device.")
        try:
            zdo = self._device_proxy(hass, device_id).device.device.zdo
        except (KeyError, ValueError, StopIteration) as err:
            raise ReadError("not_found", "ZHA does not have this device.") from err
        table = await self._table(zdo)
        groups: set[tuple[int, int]] = set()
        devices: set[tuple[int, str]] = set()
        for binding in table:
            if (cluster := int(binding.ClusterId)) not in self._CLUSTERS:
                continue
            target = binding.DstAddress
            if int(target.addrmode) == _ADDRESS_GROUP:
                groups.add((cluster, int(target.nwk)))
            else:
                devices.add((cluster, str(target.ieee)))
        self._read[ieee] = {
            "read_at": dt_util.utcnow().isoformat(),
            "groups": [list(g) for g in sorted(groups)],
            "devices": [list(d) for d in sorted(devices)],
        }
        await self._store.async_save(self._read)
        return len(self._found(hass, self._read[ieee]))

    async def _table(self, zdo: Any) -> list[Any]:
        """All pages of the table. A remote sleeps, so ask until it answers or time is up."""
        table: list[Any] = []
        try:
            async with asyncio.timeout(_ZHA_TIMEOUT):
                while True:
                    try:
                        status, total, _start, page = await zdo.Mgmt_Bind_req(len(table))
                    except Exception as err:
                        # zigpy's errors, which are not known here: no answer yet
                        _LOGGER.debug("No answer to the binding table request: %r", err)
                        await asyncio.sleep(_ZHA_RETRY)
                        continue
                    if int(status) != 0:
                        raise ReadError("not_supported", "This device does not share its bindings.")
                    table += page
                    if not page or len(table) >= int(total):
                        return table
        except TimeoutError as err:
            raise ReadError(
                "no_answer",
                "The device did not answer. Press a button on it, and try again immediately.",
            ) from err

    @callback
    def controls(self, hass: HomeAssistant) -> list[Control]:
        """One control per remote that was read and is still in ZHA."""
        if not self._read or not hass.config_entries.async_loaded_entries(ZHA_DOMAIN):
            return []
        registry = dr.async_get(hass)
        found = []
        for ieee, read in self._read.items():
            devices = registry.async_get_devices(connections={(ZIGBEE_CONNECTION, ieee)})
            if devices and (does := self._found(hass, read)):
                found.append(
                    Control(
                        id=f"zha:{ieee}",
                        kind="zha",
                        name=device_name(devices[0]),
                        does=does,
                        device_id=devices[0].id,
                        read_at=read["read_at"],
                    )
                )
        return found

    @callback
    def _found(self, hass: HomeAssistant, read: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
        """What a remote does with the lights, switches and groups in its table."""
        does = Does()
        for cluster, ieee in read["devices"]:  # the coordinator has no lights or switches
            for entity_id in _device_targets(hass, connections={(ZIGBEE_CONNECTION, ieee)}):
                does.add(entity_id, self._CLUSTERS[cluster])
        for cluster, group_id in read["groups"]:
            for entity_id in _zha_group(hass, group_id):
                does.add(entity_id, self._CLUSTERS[cluster])
        return does.result()


@callback
def _zha_group(hass: HomeAssistant, group_id: int) -> Iterable[str]:
    """The entities of a ZHA group: their unique ids are "<domain>_zha_group_0x<id>"."""
    registry = er.async_get(hass)
    for domain in GROUP_DOMAINS:
        unique_id = f"{domain}_zha_group_0x{group_id:04x}"
        if entity_id := registry.async_get_entity_id(domain, ZHA_DOMAIN, unique_id):
            yield entity_id


def _zigbee_address(device: dr.DeviceEntry) -> str | None:
    return next((c[1] for c in device.connections if c[0] == ZIGBEE_CONNECTION), None)
