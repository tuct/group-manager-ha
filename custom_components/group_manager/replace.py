"""Replace entities in a configuration, for example a switch with the light that shows it.

This part changes a copy and saves nothing. It knows Home Assistant only through
an Entities. The entity that is replaced continues to work, so a step that is not
certain stays as it is, and a note says why. Certain is:

* the id itself, anywhere: a trigger, a condition, a card, a scene, a list;
* on, off and toggle actions. If only some targets are replaced, the action
  becomes homeassistant.turn_on, which takes lights and switches;
* a device step of the entity: it becomes the same step without the device;
* the id in a template. A note asks the user to check it;
* the device id in a template that selects the device of an action, if the device has
  only this entity: it becomes device_id('light.shelf'), which gives the same id.

The new configuration always has the entity id, and never the registry id or the device
id: these belong to one piece of hardware, so they are wrong after the next replacement.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
import re
from typing import Any

from .const import GROUP_DOMAINS

# what the user must do or know, for the panel
NOTE_TEMPLATE = "template"  # replaced in a template
NOTE_ACTION = "action"  # not replaced: an action that can need the old entity
NOTE_DYNAMIC = "dynamic"  # not replaced: a template selects the action or its targets
NOTE_MIXED = "mixed"  # not replaced: a trigger or condition also names other entities
NOTE_INDIRECT = "indirect"  # an area, floor, label or device: no longer reaches the entity
NOTE_REACHED = "reached"  # an area, floor, label or device: now reaches the new entity
NOTE_BLUEPRINT = "blueprint"  # not replaced: the blueprint can need the old entity
NOTE_TEXT = "text"  # not replaced: only in a text

# notes about something that still names the old entity
LEFT = frozenset({NOTE_ACTION, NOTE_DYNAMIC, NOTE_MIXED, NOTE_BLUEPRINT, NOTE_TEXT})

_VERBS = frozenset({"turn_on", "turn_off", "toggle"})
_ACTION_KEYS = ("perform_action", "action", "service")
# triggers and conditions of the entity's domain, which lights and switches both have
_STATE_WORDS = {
    "trigger": frozenset({"turned_on", "turned_off"}),
    "condition": frozenset({"is_on", "is_off"}),
}
# what the steps of a device do: the state, or the action and its data
_DEVICE_TRIGGERS = {"turned_on": "on", "turned_off": "off"}
_DEVICE_CONDITIONS = {"is_on": "on", "is_off": "off"}
_DEVICE_ACTIONS: dict[str, tuple[str, dict[str, Any]]] = {
    "turn_on": ("turn_on", {}),
    "turn_off": ("turn_off", {}),
    "toggle": ("toggle", {}),
    "brightness_increase": ("turn_on", {"brightness_step_pct": 10}),
    "brightness_decrease": ("turn_on", {"brightness_step_pct": -10}),
    "flash": ("turn_on", {"flash": "short"}),
}
_DEVICE_KEYS = frozenset({"type", "device_id", "domain", "entity_id", "metadata"})
_DATA_KEYS = ("data", "service_data")
INDIRECT_TARGETS = ("area_id", "floor_id", "label_id", "device_id")
# actions that take any entity
_NEUTRAL_DOMAINS = frozenset({"homeassistant", "scene"})
_TEMPLATE_MARKS = ("{{", "{%", "[[[")
# the parts of a Jinja template that are no text
_JINJA = re.compile(r"(\{\{.*?\}\}|\{%.*?%\}|\{#.*?#\})", re.DOTALL)
_RAW = re.compile(r"\{%-?\s*raw\b")


@dataclass(frozen=True, slots=True)
class Entities:
    """What to replace. All old ones are of one domain, and all new ones too.

    With only registry_ids and devices, it makes the same steps readable: the entity ids stay.
    """

    ids: Mapping[str, str]  # entity ids: old to new
    registry_ids: Mapping[str, str] = field(default_factory=dict)  # registry ids to entity ids
    # devices with only one light or switch, which is replaced: the device id to its entity id now
    devices: Mapping[str, str] = field(default_factory=dict)
    # the entities of a domain that an area, floor, label or device target reaches
    indirect: Callable[[Mapping[str, Any]], set[str]] = lambda _target: set()
    # the device of a new entity that is no light or switch: its device steps stay device steps
    hardware: Mapping[str, str] = field(default_factory=dict)

    @property
    def old_domain(self) -> str:
        """The domain of the entities to replace."""
        # without ids, the entities stay the same
        return next(iter(self.ids or self.registry_ids.values())).split(".", 1)[0]

    @property
    def new_domain(self) -> str:
        """The domain of the new entities."""
        return next(iter((self.ids or self.registry_ids).values())).split(".", 1)[0]

    def new(self, value: str) -> str | None:
        """The new id for an old entity id or registry id."""
        return self.ids.get(value) or self.registry_ids.get(value)


@dataclass(slots=True)
class Replaced:
    """A configuration with the new entities, and notes about it."""

    config: Any
    changed: bool
    notes: set[str]

    @property
    def left(self) -> bool:
        """Something still names the old entity."""
        return bool(self.notes & LEFT)


def replace(config: Any, entities: Entities) -> Replaced:
    """The configuration with the new entities. The one given does not change."""
    worker = _Worker(entities)
    if isinstance(config, dict) and "use_blueprint" in config:
        notes = {NOTE_BLUEPRINT} if worker.names(config) else set()
        return Replaced(config, False, notes)
    named = worker.device_templates(config)
    if worker.notes:
        return Replaced(config, False, worker.notes)
    if entities.ids and worker.names(named) and worker.dynamic(named):
        # the id can be in a variable, and go from there to an action for the old domain
        worker.notes.add(NOTE_DYNAMIC)
        return Replaced(config, False, worker.notes)
    new = worker.value(named)
    return Replaced(new, new != config, worker.notes)


class _Worker:
    def __init__(self, entities: Entities) -> None:
        self.entities = entities
        self.notes: set[str] = set()
        ids = "|".join(re.escape(e) for e in sorted(entities.ids, key=len, reverse=True))
        # a whole id, also in states.switch.desk.state, but not in switch.desk_2
        self._id = re.compile(rf"(?:(?<=\bstates\.)|(?<![\w.]))(?:{ids or '(?!)'})(?!\w)")

    # ---- questions ----

    def names(self, value: Any) -> bool:
        """An old entity is somewhere in here."""
        if isinstance(value, dict):
            return any(self.names(k) or self.names(v) for k, v in value.items())
        if isinstance(value, (list, tuple)):
            return any(self.names(v) for v in value)
        return isinstance(value, str) and (
            value in self.entities.registry_ids
            or value in self.entities.devices
            or self._id.search(value) is not None
        )

    def dynamic(self, value: Any) -> bool:
        """An action for the old domain has a template as its target, or is a template."""
        if isinstance(value, (list, tuple)):
            return any(self.dynamic(v) for v in value)
        if not isinstance(value, dict):
            return False
        if (name := _action(value)) is not None:
            if _is_template(name):
                return True
            if name.startswith(f"{self.entities.old_domain}.") and any(
                _is_template(t) for t in _targets(value)
            ):
                return True
        return any(self.dynamic(v) for v in value.values())

    # ---- devices in templates ----

    def device_templates(self, value: Any) -> Any:
        """The templates that select a device of an action, with device_id('light.shelf').

        The result of the template is the same. Notes it if the new entity has no device.
        """
        if isinstance(value, (list, tuple)):
            return [self.device_templates(v) for v in value]
        if not isinstance(value, dict) or not self.entities.devices:
            return value
        new = {k: self.device_templates(v) for k, v in value.items()}
        if (name := _action(value)) is None or "." not in name:
            return new
        if self.entities.ids and name.split(".", 1)[0] not in (
            self.entities.old_domain,
            "homeassistant",
        ):
            return new
        for key in ("target", *_DATA_KEYS, None):
            place = new.get(key) if key else new
            if isinstance(place, dict) and "device_id" in place:
                devices = place["device_id"]
                many = isinstance(devices, list)
                changed = [self._by_entity(d) for d in (devices if many else [devices])]
                place["device_id"] = changed if many else changed[0]
        return new

    def _by_entity(self, text: Any) -> Any:
        if not _is_template(text) or _RAW.search(text):
            return text
        devices = "|".join(map(re.escape, self.entities.devices))
        plain = re.compile(rf"(?<!\w)({devices})(?!\w)")
        quoted = re.compile(rf"(['\"])({devices})\1")

        def call(device: str) -> str:
            entity = self.entities.devices[device]
            if self.entities.ids and not self._has_device(self.entities.ids.get(entity, entity)):
                self.notes.add(NOTE_DYNAMIC)
            return f"device_id('{entity}')"

        parts = _JINJA.split(text)
        for index, part in enumerate(parts):
            if index % 2 == 0:
                parts[index] = plain.sub(lambda m: f"{{{{ {call(m[1])} }}}}", part)
            elif not part.startswith("{#"):
                parts[index] = quoted.sub(lambda m: call(m[2]), part)
        return "".join(parts)

    def _has_device(self, entity_id: str) -> bool:
        """An action for the old domain can go to the device of this entity."""
        return entity_id in self.entities.hardware and (
            self.entities.old_domain == self.entities.new_domain
        )

    # ---- the new configuration ----

    def value(self, value: Any) -> Any:
        """Any part of a configuration."""
        if isinstance(value, dict):
            return self._dict(value)
        if isinstance(value, (list, tuple)):
            return self._list(value)
        return self._text(value) if isinstance(value, str) else value

    def _text(self, text: str) -> str:
        if (new := self.entities.new(text)) is not None:
            return new
        if self._id.search(text) is None:
            return text
        if _is_template(text):
            asked = re.findall(r"\bdevice_id\(\s*['\"]([^'\"]+)['\"]", text)
            new_ids = [self.entities.ids[e] for e in asked if e in self.entities.ids]
            if not all(map(self._has_device, new_ids)):
                self.notes.add(NOTE_DYNAMIC)
                return text
            self.notes.add(NOTE_TEMPLATE)
        elif any(not re.fullmatch(r"[a-z_]+\.\w+", part.strip()) for part in text.split(",")):
            self.notes.add(NOTE_TEXT)
            return text
        return self._id.sub(lambda m: self.entities.ids[m[0]], text)

    def _list(self, values: list[Any] | tuple[Any, ...]) -> list[Any]:
        new: list[Any] = []
        for value in values:
            item = self.value(value)
            # the new entity can be in the list already
            if item != value and isinstance(item, str) and (item in new or item in values):
                continue
            new.append(item)
        return new

    def _dict(self, part: dict[Any, Any]) -> dict[Any, Any]:
        if (name := _action(part)) is not None:
            named = self._without_device(part, name)
            new = self._action(named, name)
            return part if new == named and self.entities.ids else new
        for key, words in _STATE_WORDS.items():
            name = part.get(key, part.get("platform") if key == "trigger" else None)
            if isinstance(name, str) and name.startswith(f"{self.entities.old_domain}."):
                return self._state(part, name, words)
        if part.get("domain") == self.entities.old_domain and "device_id" in part:
            return self._device(part)
        return self._plain(part)

    def _plain(self, part: dict[Any, Any], skip: tuple[str, ...] = ()) -> dict[Any, Any]:
        new: dict[Any, Any] = {}
        for key, value in part.items():
            new_key = self.entities.ids.get(key, key) if isinstance(key, str) else key
            if new_key != key and new_key in part:  # a scene with the two entities
                continue
            new[new_key] = value if key in skip else self.value(value)
        return new

    def _keep(self, part: dict[Any, Any], note: str) -> dict[Any, Any]:
        if self.names(part):
            self.notes.add(note)
        return part

    def _reach(self, part: dict[Any, Any], domain: str) -> bool:
        """The step has a target that is not an entity. Notes what changes for the entities."""
        places = [p for p in _places(part) if any(p.get(k) for k in INDIRECT_TARGETS)]
        for place in places:
            reached = self.entities.indirect(place)
            if domain == self.entities.old_domain and reached & self.entities.ids.keys():
                self.notes.add(NOTE_INDIRECT)
            if domain == self.entities.new_domain and reached & self.entities.ids.keys():
                self.notes.add(NOTE_REACHED)
        return bool(places)

    def _without_device(self, part: dict[Any, Any], name: str) -> dict[Any, Any]:
        """The step with the entity id, if its target is a device with only this entity."""
        if not self.entities.devices or name.split(".", 1)[0] != self.entities.old_domain:
            return part
        new = part
        for key in ("target", *_DATA_KEYS, None):
            place = part.get(key) if key else part
            if not isinstance(place, dict) or "device_id" not in place:
                continue
            devices = _strings(place["device_id"])
            found = [self.entities.devices[d] for d in devices if d in self.entities.devices]
            if not found or any(_is_template(t) for t in _targets(part)):
                continue
            others = [d for d in devices if d not in self.entities.devices]
            changed = {k: v for k, v in place.items() if k not in ("device_id", "entity_id")}
            changed["entity_id"] = list(dict.fromkeys([*_strings(place.get("entity_id")), *found]))
            if others:
                changed["device_id"] = others
            new = {**new, key: changed} if key else changed
        return new

    def _action(self, part: dict[Any, Any], name: str) -> dict[Any, Any]:
        domain, _, verb = name.partition(".")
        indirect = self._reach(part, domain) if verb in _VERBS else False
        if not self.names(part):
            return part
        if _is_template(name):
            return self._keep(part, NOTE_DYNAMIC)
        if domain == self.entities.old_domain == self.entities.new_domain:
            return self._plain(part)  # a group takes each action of its members
        if domain != self.entities.old_domain:
            # an integration or a script can need the old entity
            return self._plain(part) if domain in _NEUTRAL_DOMAINS else self._other(part)
        data = {k for p in _data(part) for k in p} - {"entity_id"}
        if verb not in _VERBS or indirect or data:
            return self._keep(part, NOTE_ACTION)
        targets = _entity_ids(part)
        if not any(t in self.entities.ids or t in self.entities.registry_ids for t in targets):
            return self._plain(part)  # the entity is in another place, for example a text
        every = all(self.entities.new(t) is not None for t in targets)
        new = self._plain(part)
        for key in _ACTION_KEYS:
            if new.get(key) == name:
                new[key] = f"{self.entities.new_domain if every else 'homeassistant'}.{verb}"
        return new

    def _other(self, part: dict[Any, Any]) -> dict[Any, Any]:
        """An action of another integration. A template in its data only reads the entity."""
        exact = any(
            value in self.entities.ids or value in self.entities.registry_ids
            for value in _strings([_places(part), list(_data(part))])
        )
        return self._keep(part, NOTE_ACTION) if exact else self._plain(part)

    def _state(self, part: dict[Any, Any], name: str, words: frozenset[str]) -> dict[Any, Any]:
        word = name.split(".", 1)[1]
        indirect = self._reach(part, self.entities.old_domain)
        if not self.names(part):
            return part
        targets = _entity_ids(part)
        if self.entities.old_domain == self.entities.new_domain:
            return self._plain(part)
        if (
            word not in words
            or indirect
            or not targets
            or any(self.entities.new(t) is None for t in targets)
        ):
            return self._keep(part, NOTE_MIXED)
        new = self._plain(part)
        for key in ("trigger", "platform", "condition"):
            if new.get(key) == name:
                new[key] = f"{self.entities.new_domain}.{word}"
        return new

    def _device(self, part: dict[Any, Any]) -> dict[Any, Any]:
        new = self.entities.new(str(part.get("entity_id")))
        if new is None:
            return self._plain(part)
        if self.entities.old_domain not in GROUP_DOMAINS:
            # for example the power sensor of a plug
            device = self.entities.hardware.get(new)
            return self._plain(part) | ({"device_id": device} if device else {})
        kind = part.get("type")
        step = {k: v for k, v in part.items() if k not in _DEVICE_KEYS}
        for key in ("trigger", "platform"):
            if part.get(key) == "device" and (kind in _DEVICE_TRIGGERS or kind == "changed_states"):
                # a state trigger without "to" also starts when an attribute changes
                to = _DEVICE_TRIGGERS.get(str(kind))
                return step | {key: "state", "entity_id": [new], "to": to}
        if part.get("condition") == "device" and kind in _DEVICE_CONDITIONS:
            state = _DEVICE_CONDITIONS[str(kind)]
            return step | {"condition": "state", "entity_id": new, "state": state}
        if {"trigger", "platform", "condition"} & part.keys() or kind not in _DEVICE_ACTIONS:
            return self._keep(part, NOTE_ACTION)
        verb, data = _DEVICE_ACTIONS[str(kind)]
        data = data | {k: step.pop(k) for k in ("brightness_pct", "flash") if k in step}
        if data and self.entities.new_domain != "light":
            return self._keep(part, NOTE_ACTION)
        step |= {"action": f"{self.entities.new_domain}.{verb}", "target": {"entity_id": new}}
        return step | {"data": data} if data else step


# ---- the parts of a step ----


def _is_template(text: Any) -> bool:
    return isinstance(text, str) and any(mark in text for mark in _TEMPLATE_MARKS)


def _action(part: Mapping[Any, Any]) -> str | None:
    """The action of a step or a card ("light.turn_on"); none for "action: toggle" of a card."""
    for key in _ACTION_KEYS:
        name = part.get(key)
        if isinstance(name, str) and ("." in name or _is_template(name)):
            return name
    return None


def _data(part: Mapping[Any, Any]) -> list[Mapping[Any, Any]]:
    return [part[key] for key in _DATA_KEYS if isinstance(part.get(key), dict)]


def _places(part: Mapping[Any, Any]) -> list[Mapping[Any, Any]]:
    """Where a step can have its targets."""
    own = {k: part[k] for k in ("entity_id", *INDIRECT_TARGETS) if k in part}
    target = part.get("target")
    return [own, *([target] if isinstance(target, dict) else []), *_data(part)]


def _targets(part: Mapping[Any, Any]) -> list[str]:
    """The entity ids of a step, and the templates in place of them."""
    found = [part[key] for key in ("target", *_DATA_KEYS) if isinstance(part.get(key), str)]
    return found + _entity_ids(part)


def _entity_ids(part: Mapping[Any, Any]) -> list[str]:
    found: list[str] = []
    for place in _places(part):
        for value in _strings(place.get("entity_id")):
            found += [value] if _is_template(value) else [v.strip() for v in value.split(",")]
    return [value for value in found if value]


def _strings(value: Any) -> list[str]:
    if isinstance(value, dict):
        return [s for v in value.values() for s in _strings(v)]
    if isinstance(value, (list, tuple)):
        return [s for v in value for s in _strings(v)]
    return [value] if isinstance(value, str) else []
