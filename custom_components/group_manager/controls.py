"""What controls each light, switch and group: automations, scripts, and remotes.

One reader for each place a remote can be tied to a light. A reader only
reads: changes are made where the binding is. A reader that fails is logged
and reported (index.py); the others still count.

AutomationReader reads the automations and scripts that are loaded. The reader
of each integration is in its own file in sources/, and uses what is here: the
words for what a button does (Does), and the names of buttons.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator, Sequence
import json
import logging
import re
from typing import Any, Protocol

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.helpers.target import TargetSelection, async_extract_referenced_entity_ids

from .const import GROUP_DOMAINS
from .model import Control, device_entities, device_name, entity_name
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
_SCENE = "scene"
_ENTITY_ID = re.compile(rf"\b(?:{'|'.join((*GROUP_DOMAINS, _SCENE))})\.[a-z0-9_]+\b")
_EVENT_ENTITY_ID = re.compile(r"\bevent\.[a-z0-9_]+\b")
_ACTION = re.compile(r"^\w+$")


class Reader(Protocol):
    """One place that ties remotes or automations to lights."""

    name: str

    def controls(self, hass: HomeAssistant) -> list[Control]:
        """What this reader knows now (in the event loop)."""


class TriggerReader(Protocol):
    """An integration that finds its remote in a trigger with no device id."""

    def started_by(
        self, hass: HomeAssistant, trigger: dict[str, Any]
    ) -> list[tuple[dr.DeviceEntry, str | None]]:
        """The devices, each with the name of its button; None: it is not a remote."""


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


def button_name(subtype: str, subtypes: Iterable[str] = ()) -> str:
    """The name of a button for people; one button for on and off is the On/off button."""
    if subtype == "turn_on" and (subtypes := set(subtypes)) and "turn_off" not in subtypes:
        return "On/off button"
    # a remote with one button has no name for it
    return _BUTTON_NAMES.get(subtype) or subtype.replace("_", " ").capitalize() or "Button"


def action_name(action: Any) -> str:
    """The name of a Zigbee2MQTT action, for example "on_press"; "" for a template or a list."""
    return button_name(action) if isinstance(action, str) and _ACTION.match(action) else ""


# ---- automations and scripts ----


class AutomationReader:
    """The automations and scripts that switch or dim something."""

    name = "controls_automation"

    def __init__(self, readers: Sequence[TriggerReader] = ()) -> None:
        """readers: the integrations that know more about a trigger than its device id."""
        self._readers = readers

    @callback
    def controls(self, hass: HomeAssistant) -> list[Control]:
        """One control per automation; a second one for what its templates select."""
        resolver = make_resolver(hass)
        found = []
        for entity_id, config, edit_url in loaded_configurations(hass):
            try:
                fixed, selected = _targets(hass, actions_of(config), resolver)
                triggers = _triggers(hass, config, self._readers)
            except Exception:
                _LOGGER.exception("Could not read what %s controls", entity_id)
                continue
            for actions, certain in ((fixed, True), (selected, False)):
                does, scenes = Does(), Does()
                for target, words in actions.items():
                    if certain or target not in fixed:
                        (scenes if target.startswith(f"{_SCENE}.") else does).add(target, words)
                targets, activates = does.result(), scenes.result()
                if targets or activates:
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
                            scenes=activates,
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
    if any(key in step for key in ("action", "service", "device_id", _SCENE)):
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
    """What these actions do with the entities they name, and with the ones in templates.

    Also the scenes that they activate.
    """
    fixed: dict[str, set[str]] = {}
    selected: dict[str, set[str]] = {}
    for step in _steps(actions):
        if (step.get("action") or step.get("service")) == f"{_SCENE}.apply":
            _applied(step.get("data"), resolver, fixed)
            continue
        domains, places, words = _command(step)
        for place in places:
            in_fixed, in_template = _place(hass, place, resolver, domains)
            for entities, result in ((in_fixed, fixed), (in_template, selected)):
                for entity_id in entities:
                    if (domain := entity_id.split(".", 1)[0]) in domains:
                        does = {_SCENE} if domain == _SCENE else words
                        result.setdefault(entity_id, set()).update(does)
    return fixed, selected


def _command(step: dict[str, Any]) -> tuple[tuple[str, ...], list[Any], set[str]]:
    """The domains that an action is for, the places with its targets, and what it does."""
    name = step.get("action") or step.get("service")
    if isinstance(name, str):
        domain, _, verb = name.partition(".")
        places = [step, step.get("target"), step.get("data")]
        words = _words(verb, step.get("data"))
        if domain == "homeassistant" and (verb in _ON_OFF or "{" in verb):
            more = (_SCENE,) if verb == "turn_on" else ()
            return (*GROUP_DOMAINS, *more), places, words
        if domain in GROUP_DOMAINS or (domain == _SCENE and verb == "turn_on"):
            return (domain,), places, words
    elif isinstance(scene := step.get(_SCENE), str):
        return (_SCENE,), [{"entity_id": scene}], {_SCENE}
    elif step.get("domain") in GROUP_DOMAINS:
        # a device action: the device is where the entity is, not a target of its own
        places = [{"entity_id": step.get("entity_id")}]
        return (step["domain"],), places, _words(str(step.get("type")), step)
    return (), [], set()


def _applied(data: Any, resolver: Resolver, fixed: dict[str, set[str]]) -> None:
    """scene.apply has the settings of each light in the action."""
    entities = data.get("entities") if isinstance(data, dict) else None
    for name, value in entities.items() if isinstance(entities, dict) else ():
        entity_id = resolver.entity(str(name))
        if entity_id is None or entity_id.split(".", 1)[0] not in GROUP_DOMAINS:
            continue
        state = value.get("state") if isinstance(value, dict) else value
        off = state is False or state == "off"
        fixed.setdefault(entity_id, set()).update(_words("turn_off" if off else "turn_on", value))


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
    hass: HomeAssistant, config: dict[str, Any], readers: Sequence[TriggerReader] = ()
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
            # Philips Hue numbers its buttons
            part = button_name(subtype) if isinstance(subtype, str) else ""
            part = f"Button {subtype}" if type(subtype) is int else part
            add(device_name(device), device, remote=bool(part), part=part, press=press)
        for reader in readers:
            for device, part in reader.started_by(hass, trigger):
                add(device_name(device), device, remote=part is not None, part=part or "")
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


# ---- for the readers in sources/ ----


@callback
def device_id(hass: HomeAssistant, **lookup: Any) -> str | None:
    """The device with this identifier or connection."""
    devices = dr.async_get(hass).async_get_devices(**lookup)
    return devices[0].id if devices else None


@callback
def device_targets(hass: HomeAssistant, **lookup: Any) -> list[str]:
    """The lights and switches of the device with this identifier or connection."""
    devices = dr.async_get(hass).async_get_devices(**lookup)
    return device_entities(hass, devices[0].id, GROUP_DOMAINS) if devices else []
