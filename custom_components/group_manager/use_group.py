"""Put a group in place of its members in the actions of automations and scripts.

This part changes a copy of one configuration and saves nothing; group_usage.py
does the rest. It is stricter than suggestions.py. It has two modes:

* ALL replaces on, off and toggle actions that together name each member of the
  group, with nothing between them that can have an effect on the members.
* SOME also replaces the ones that name only a part of the members. The other
  members then follow too, so only the user can select this.

use_in_templates() does this for a template that selects the target of an action.
It changes only templates where it is certain what each id is for.
"""

from __future__ import annotations

from collections.abc import Collection
from dataclasses import dataclass, field
import json
import re
from typing import Any

from .const import GROUP_DOMAINS
from .suggestions import Resolver, as_list, split_brightness

ALL = "all"
SOME = "some"
TEMPLATE = "template"

NOTE_BRIGHTNESS = "brightness"  # some lights had no brightness, and get the one of the others
NOTE_TOGGLE = "toggle"  # a group toggles all members to the same state
NOTE_IDS = "ids"  # the template has entity ids now, because a group has no device

_VERBS = frozenset({"turn_on", "turn_off", "toggle"})
_COMMON_KEYS = frozenset({"alias", "enabled", "continue_on_error", "metadata", "note"})
_ACTION_KEYS = _COMMON_KEYS | {"action", "service", "target", "data", "entity_id"}
# the fields of a device action that are the data of light.turn_on
_DEVICE_DATA = frozenset({"brightness_pct", "flash"})
_DEVICE_KEYS = _COMMON_KEYS | _DEVICE_DATA | {"type", "device_id", "domain", "entity_id"}
# actions that have no effect on a light or switch
# what only asks for a state: an entity in here is not controlled
_QUESTIONS = frozenset({"if", "conditions", "while", "until", "wait_template", "wait_for_trigger"})
_NO_EFFECT = frozenset({"notify", "persistent_notification", "logbook", "system_log", "tts"})


_ID = re.compile(r"\b[0-9a-f]{32}\b")  # of a device, or of an entity in the registry
_ANY_ID = re.compile(rf"(?<![\w.])(?:{'|'.join(GROUP_DOMAINS)})\.[a-z0-9_]+(?!\w)|{_ID.pattern}")
_TARGETS = frozenset({"entity_id", "device_id", "area_id", "floor_id", "label_id"})
# a template that reads something: an id in it is possibly not a target
_READS = re.compile(
    r"\b(?:states|is_state\w*|state_\w+|expand|has_value|closest|distance|is_device_attr"
    r"|config_entry\w*|(?:device|area|floor|label|integration)_\w+)\b"
)
# the device of a light, as replace.py writes it
_DEVICE_OF = re.compile(
    rf"\bdevice_id\(\s*((['\"])(?:{'|'.join(GROUP_DOMAINS)})\.[a-z0-9_]+\2)\s*\)"
)
_PRINTED = re.compile(r"\{\{-?\s*(['\"])([a-z_]+\.[a-z0-9_]+)\1\s*-?\}\}")
# an id that the template compares, or gives to a function
_BEFORE = re.compile(r"(?:==|!=|\bin|\()[\s\[(]*['\"]?$")
_AFTER = re.compile(r"^['\"]?[\s\])]*(?:==|!=|:|\bin\b|\bis\b|\bnot\b)")


@dataclass(slots=True)
class Used:
    """A configuration with the group in it, and what is different."""

    config: Any
    notes: set[str] = field(default_factory=set)
    actions: int = 0  # how many actions the group replaces
    places: int = 0  # by how many actions for the group
    levels: set[str] = field(default_factory=set)  # the brightness, for NOTE_BRIGHTNESS
    extra: set[str] = field(default_factory=set)  # the members that then follow too


@dataclass(slots=True)
class _Command:
    """An on, off or toggle action for a fixed list of entities."""

    index: int
    step: dict[str, Any]
    verb: str
    data: dict[str, Any]
    level: str | None  # the brightness
    key: str  # equal for actions that can become one
    entities: dict[str, str]  # by the id in the step: the entity


def use_group(
    config: dict[str, Any],
    group: str,
    members: Collection[str],
    resolver: Resolver,
    *,
    around: Collection[str] = (),
    modes: Collection[str] = (ALL,),
) -> Used:
    """The configuration with the group. The one given does not change.

    around: other groups that contain a member.
    """
    key = next((k for k in ("actions", "action", "sequence") if k in config), None)
    if key is None:
        return Used(config)
    all_around = frozenset(around) | {group}
    if SOME in modes:
        look = _Worker(group, frozenset(members), resolver, all_around, frozenset())
        look.steps(config[key])
        if not look.consistent():
            modes = set(modes) - {SOME}
    worker = _Worker(group, frozenset(members), resolver, all_around, frozenset(modes))
    worker.used.config = {**config, key: worker.steps(config[key])}
    return worker.used


def use_in_templates(
    config: dict[str, Any], group: str, members: Collection[str], resolver: Resolver
) -> Used:
    """The configuration with the group in the templates that select one of the members.

    Not if they select different members: these are then different commands.
    """
    key = next((k for k in ("actions", "action", "sequence") if k in config), None)
    if key is None:
        return Used(config)
    worker = _Templates(group, frozenset(members), resolver, frozenset(), frozenset())
    steps = worker.steps(config[key])
    if len(worker.named) != 1:
        return Used(config)
    worker.used.config = {**config, key: steps}
    worker.used.extra = set(members) - worker.named
    return worker.used


def controls(
    actions: Any, members: Collection[str], resolver: Resolver, *, templates_only: bool = False
) -> bool:
    """An action names one of these entities, in any way; conditions and messages do not count."""
    if not members:
        return False
    ids = "|".join(re.escape(m) for m in sorted(members, key=len, reverse=True))
    members = frozenset(members)
    in_text = re.compile(rf"(?:(?<=\bstates\.)|(?<![\w.]))(?:{ids})(?!\w)")

    def named(value: Any) -> bool:
        if isinstance(value, dict):
            if value.get("enabled", True) is False or "condition" in value or _harmless(value):
                return False
            return any(named(v) for k, v in value.items() if k not in _QUESTIONS)
        if isinstance(value, (list, tuple)):
            return any(named(v) for v in value)
        if not isinstance(value, str) or (templates_only and "{" not in value):
            return False
        if in_text.search(value) is not None or resolver.entity(value) in members:
            return True
        # a template can also select a device, or an entity by its registry id
        return "{" in value and any(
            resolver.entity(key) in members or not members.isdisjoint(resolver.device(key))
            for key in _ID.findall(value)
        )

    return named(actions)


class _Worker:
    def __init__(
        self,
        group: str,
        members: frozenset[str],
        resolver: Resolver,
        around: frozenset[str],
        modes: frozenset[str],
    ) -> None:
        self.group = group
        self.members = members
        self.resolver = resolver
        self.around = around
        self.modes = modes
        self.used = Used(None)
        # what each run does, and with which members
        self.runs: set[tuple[str, str | None, frozenset[str]]] = set()

    def consistent(self) -> bool:
        """Different commands go to the same members.

        If not, as in "the tree on, the door off", a group would do the one and then the other.
        """
        commands = {(key, level) for key, level, _ in self.runs}
        return len(commands) < 2 or len({members for *_, members in self.runs}) == 1

    def steps(self, value: Any) -> Any:
        """A sequence, or the branches of a parallel step."""
        steps = as_list(value)
        new: list[list[Any]] = [[self._inside(step)] for step in steps]
        run: list[_Command] = []
        for index, step in enumerate(steps):
            if isinstance(step, dict) and step.get("enabled", True) is False:
                continue
            command = self._command(index, step)
            if command is None:
                if not _harmless(step):
                    self._end(run, new)
                continue
            entities = set(command.entities.values())
            if entities & self.around:
                self._end(run, new)
            elif entities & self.members:
                levels = {c.level for c in [*run, command]} - {None}
                if run and (command.key != run[0].key or len(levels) > 1):
                    self._end(run, new)
                run.append(command)
        self._end(run, new)
        result = [step for part in new for step in part]
        return value if result == steps else result

    def _inside(self, step: Any) -> Any:
        """The step with its own sequences changed."""
        if not isinstance(step, dict):
            return self.steps(step) if isinstance(step, list) else step
        if step.get("enabled", True) is False:
            return step
        new = dict(step)
        for key in ("sequence", "default", "then", "else", "parallel"):
            if key in step:
                new[key] = self.steps(step[key])
        if isinstance(repeat := step.get("repeat"), dict) and "sequence" in repeat:
            new["repeat"] = {**repeat, "sequence": self.steps(repeat["sequence"])}
        if "choose" in step:
            options = [
                {**o, "sequence": self.steps(o["sequence"])}
                if isinstance(o, dict) and "sequence" in o
                else o
                for o in as_list(step["choose"])
            ]
            if options != as_list(step["choose"]):
                new["choose"] = options
        return new

    def _command(self, index: int, step: Any) -> _Command | None:
        """The action, if it is certain what it does and to which entities."""
        if not isinstance(step, dict) or step.get("enabled", True) is not True:
            return None
        name = step.get("action") or step.get("service")
        if isinstance(name, str):
            domain, _, verb = name.partition(".")
            data, target = step.get("data") or {}, step.get("target") or {}
            if (
                domain not in (*GROUP_DOMAINS, "homeassistant")
                or not step.keys() <= _ACTION_KEYS
                or not isinstance(data, dict)
                or not isinstance(target, dict)
                or target.keys() - {"entity_id"}
                or data.keys() & {"device_id", "area_id", "floor_id", "label_id"}
            ):
                return None
            places = (step, target, data)
            ids = [i for place in places for i in _split(place.get("entity_id"))]
            data = {k: v for k, v in data.items() if k != "entity_id"}
        elif step.get("domain") in GROUP_DOMAINS and "device_id" in step and "type" in step:
            domain, verb = step["domain"], step["type"]
            if not step.keys() <= _DEVICE_KEYS:
                return None
            ids = _split(step.get("entity_id"))
            data = {k: step[k] for k in _DEVICE_DATA if k in step}
        else:
            return None
        if verb not in _VERBS or not ids or any("{" in i or i == "all" for i in ids):
            return None
        if domain != "homeassistant" and any(
            not (self.resolver.entity(i) or i).startswith(f"{domain}.") for i in ids
        ):
            return None
        level, rest = split_brightness(verb, data)
        key = json.dumps([verb, rest, step.get("continue_on_error")], sort_keys=True, default=str)
        entities = {i: self.resolver.entity(i) or i for i in ids}
        return _Command(index, step, verb, data, level, key, entities)

    def _end(self, run: list[_Command], new: list[list[Any]]) -> None:
        """The run is complete: one action for the group, if the mode allows it."""
        commands = list(run)
        run.clear()
        if not commands:
            return
        named = self.members & {e for c in commands for e in c.entities.values()}
        level = next((c.level for c in commands if c.level), None)
        self.runs.add((commands[0].key, level, named))
        if (ALL if named == self.members else SOME) not in self.modes:
            return
        for command in commands:
            new[command.index] = self._others(command)
        first = commands[0]
        new[first.index].append(self._for_group(commands))
        self.used.actions += len(commands)
        self.used.places += 1
        self.used.extra |= self.members - named
        bright = {e for c in commands if c.level for e in c.entities.values()}
        if bright and self.members - bright:
            self.used.notes.add(NOTE_BRIGHTNESS)
            self.used.levels.add(level or "")
        if first.verb == "toggle":
            self.used.notes.add(NOTE_TOGGLE)

    def _others(self, command: _Command) -> list[Any]:
        """The action for the entities that are not in the group."""
        others = [i for i, entity in command.entities.items() if entity not in self.members]
        if not others:
            return []
        step = {k: v for k, v in command.step.items() if k != "entity_id"}
        if isinstance(step.get("data"), dict):
            step["data"] = {k: v for k, v in step["data"].items() if k != "entity_id"}
        return [{**step, "target": {"entity_id": others}}]

    def _for_group(self, commands: list[_Command]) -> dict[str, Any]:
        step: dict[str, Any] = {}
        for key, between in (("alias", ", "), ("note", "\n")):
            texts = dict.fromkeys(str(c.step[key]) for c in commands if c.step.get(key))
            if texts:
                step[key] = between.join(texts)
        step["action"] = f"{self.group.split('.', 1)[0]}.{commands[0].verb}"
        step["target"] = {"entity_id": self.group}
        if data := next((c.data for c in commands if c.level), commands[0].data):
            step["data"] = data
        if "continue_on_error" in commands[0].step:
            step["continue_on_error"] = commands[0].step["continue_on_error"]
        return step


class _Templates(_Worker):
    """Changes the ids in the templates that select a target."""

    named: set[str]
    _last = True  # nothing comes after this step

    def steps(self, value: Any) -> Any:
        self.named = getattr(self, "named", set())
        steps, outer = as_list(value), self._last
        result = []
        for index, step in enumerate(steps):
            repeats = isinstance(step, dict) and "repeat" in step
            self._last = outer and index == len(steps) - 1 and not repeats
            result.append(self._target(self._inside(step)))
        self._last = outer
        return value if result == steps else result

    def _target(self, step: Any) -> Any:
        if not isinstance(step, dict) or step.get("enabled", True) is not True:
            return step
        domain, _, verb = str(step.get("action") or step.get("service")).partition(".")
        if (
            domain != self.group.split(".", 1)[0]
            or verb not in _VERBS
            or not step.keys() <= _ACTION_KEYS
        ):
            return step
        places = {"": step, "target": step.get("target"), "data": step.get("data")}
        found = [
            (name, key, place[key])
            for name, place in places.items()
            if isinstance(place, dict)
            for key in place.keys() & _TARGETS
        ]
        if len(found) != 1:
            return step
        name, key, value = found[0]
        texts = as_list(value)
        if len(texts) != 1 or not isinstance(texts[0], str) or "{" not in texts[0]:
            return step
        if (text := self._text(texts[0], key, domain)) is None:
            return step
        self.used.actions += 1
        self.used.places += 1
        if verb == "toggle":
            self.used.notes.add(NOTE_TOGGLE)
        if key == "device_id":
            self.used.notes.add(NOTE_IDS)
        place = {k: v for k, v in places[name].items() if k != key} | {"entity_id": text}
        return {**step, name: place} if name else place

    def _text(self, text: str, key: str, domain: str) -> str | None:
        """The template with the group, or None if it is not certain what an id is for."""
        lights: set[str] = set()
        if key == "device_id" and _DEVICE_OF.search(text):
            lights = {m[1].strip("'\"") for m in _DEVICE_OF.finditer(text)}
            text = _PRINTED.sub(r"\2", _DEVICE_OF.sub(r"\1", text))
        if key not in ("entity_id", "device_id") or _READS.search(text):
            return None
        new: dict[str, str] = {}
        named = set()
        for match in _ANY_ID.finditer(text):
            if _BEFORE.search(text[: match.start()]) or _AFTER.search(text[match.end() :]):
                return None
            entity = self.resolver.entity(match[0])
            if match[0] in lights:
                if not match[0].startswith(f"{domain}.") or not self._last:
                    return None
            elif key == "device_id":
                # each device must be one light. No device is not an error, but no entity is
                # one: only if no other action comes after it
                own = [e for e in self.resolver.device(match[0]) if e.startswith(f"{domain}.")]
                if entity is not None or len(own) != 1 or not self._last:
                    return None
                [entity] = own
                new[match[0]] = entity
            if entity in self.members:
                named.add(entity)
                new[match[0]] = self.group
        if not named:
            return None
        self.named |= named
        return _ANY_ID.sub(lambda m: new.get(m[0], m[0]), text)


def _split(value: Any) -> list[str]:
    """The ids in a list, or in a text with commas."""
    return [
        part.strip() for v in as_list(value) for part in str(v).split(",") if part and part.strip()
    ]


def _harmless(step: Any) -> bool:
    """An action that has no effect on lights and switches, and takes no time."""
    name = (step.get("action") or step.get("service")) if isinstance(step, dict) else None
    return isinstance(name, str) and name.partition(".")[0] in _NO_EFFECT
