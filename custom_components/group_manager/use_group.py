"""Put a group in place of its members in the actions of automations and scripts.

The first part changes a copy of one configuration and saves nothing. It is
stricter than suggestions.py: it replaces on, off and toggle actions only if
together they name each member of the group, with nothing between them that can
have an effect on the members. All else stays, and a note says why.

The panel shows the result to the user, and then saves it through the editor of
Home Assistant.
"""

from __future__ import annotations

from collections.abc import Collection
from dataclasses import dataclass, field
import json
import logging
from typing import Any

from homeassistant.core import HomeAssistant, callback

from .const import GROUP_DOMAINS
from .helpers_flow import ERR_INVALID, ERR_NOT_FOUND, HelperError
from .model import Group, entity_name
from .sources import WARNING_OTHER_MEMBERS
from .suggestions import (
    Resolver,
    actions_of,
    as_list,
    loaded_configurations,
    make_resolver,
    some_brightness,
    split_brightness,
    switched_together,
)
from .usages import plain, read_files

_LOGGER = logging.getLogger(__name__)

NOTE_BRIGHTNESS = "brightness"  # some lights had no brightness, and get the one of the others
NOTE_TOGGLE = "toggle"  # a group toggles all members to the same state
NOTE_APART = "apart"  # not replaced: something is between the actions, or they differ
NOTE_BLUEPRINT = "blueprint"  # not replaced: the blueprint has the actions
NOTE_YAML = "yaml"  # not replaced: the editor of Home Assistant cannot save it

_VERBS = frozenset({"turn_on", "turn_off", "toggle"})
_COMMON_KEYS = frozenset({"alias", "enabled", "continue_on_error", "metadata", "note"})
_ACTION_KEYS = _COMMON_KEYS | {"action", "service", "target", "data", "entity_id"}
# the fields of a device action that are the data of light.turn_on
_DEVICE_DATA = frozenset({"brightness_pct", "flash"})
_DEVICE_KEYS = _COMMON_KEYS | _DEVICE_DATA | {"type", "device_id", "domain", "entity_id"}
# actions that have no effect on a light or switch
_NO_EFFECT = frozenset({"notify", "persistent_notification", "logbook", "system_log", "tts"})


@dataclass(slots=True)
class Used:
    """A configuration with the group in it, and what is different."""

    config: Any
    notes: set[str] = field(default_factory=set)
    actions: int = 0  # how many actions the group replaces
    places: int = 0  # by how many actions for the group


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
    around: Collection[str] = (),
) -> Used:
    """The configuration with the group. The one given does not change.

    around: other groups that contain a member.
    """
    worker = _Worker(group, frozenset(members), resolver, frozenset(around) | {group})
    new = dict(config)
    for key in ("actions", "action", "sequence"):  # as in actions_of
        if key in config:
            new[key] = worker.steps(config[key])
            break
    return Used(new, worker.notes, worker.actions, worker.places)


class _Worker:
    def __init__(
        self, group: str, members: frozenset[str], resolver: Resolver, around: frozenset[str]
    ) -> None:
        self.group = group
        self.members = members
        self.resolver = resolver
        self.around = around
        self.notes: set[str] = set()
        self.actions = 0
        self.places = 0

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
        """The run is complete: one action for the group, if all members are in it."""
        commands = list(run)
        run.clear()
        if not self.members <= {e for c in commands for e in c.entities.values()}:
            return
        for command in commands:
            new[command.index] = self._others(command)
        first = commands[0]
        new[first.index].append(self._for_group(commands))
        self.actions += len(commands)
        self.places += 1
        bright = {e for c in commands if c.level for e in c.entities.values()}
        if bright and self.members - bright:
            self.notes.add(NOTE_BRIGHTNESS)
        if first.verb == "toggle":
            self.notes.add(NOTE_TOGGLE)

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


def _split(value: Any) -> list[str]:
    """The ids in a list, or in a text with commas."""
    return [
        part.strip() for v in as_list(value) for part in str(v).split(",") if part and part.strip()
    ]


def _harmless(step: Any) -> bool:
    """An action that has no effect on lights and switches, and takes no time."""
    name = (step.get("action") or step.get("service")) if isinstance(step, dict) else None
    return isinstance(name, str) and name.partition(".")[0] in _NO_EFFECT


# ---- Home Assistant ----


async def async_use_group(hass: HomeAssistant, group: Group | None) -> list[dict[str, Any]]:
    """The automations and scripts that switch the members of a group together."""
    if group is None or group.entity_id is None:
        raise HelperError(ERR_NOT_FOUND, "This group does not exist any more")
    members = frozenset(m.entity_id for m in group.members)
    if len(members) < 2 or WARNING_OTHER_MEMBERS in group.warnings:
        raise HelperError(ERR_INVALID, f"{group.name} cannot replace its members")
    files = await hass.async_add_executor_job(read_files, hass)
    resolver = make_resolver(hass)
    around = _around(hass, members)
    items = []
    for entity_id, config, url in loaded_configurations(hass):
        domain = entity_id.split(".", 1)[0]
        key = url.rsplit("/", 1)[1] if url else ""
        saved = files.get(domain, {}).get(key)
        try:
            if not _together(saved or config, members, resolver) and not _together(
                config, members, resolver
            ):
                continue
            item = {
                "kind": domain,
                "key": key or entity_id,
                "name": entity_name(hass, entity_id),
                "url": url if saved is not None else None,
            }
            if "use_blueprint" in (saved or config):
                used = Used(saved, {NOTE_BLUEPRINT})
            elif saved is None:
                used = Used(None, {NOTE_YAML})
            else:
                used = use_group(saved, group.entity_id, members, resolver, around)
                if _together(used.config, members, resolver):
                    used.notes.add(NOTE_APART)
        except Exception:
            _LOGGER.exception("Could not read the actions of %s", entity_id)
            continue
        change = used.places > 0
        items.append(
            {
                **item,
                "change": change,
                "notes": sorted(used.notes),
                "brightness": some_brightness(
                    switched_together(actions_of(saved or config), resolver), members
                ),
                "actions": used.actions,
                "places": used.places,
                "before": plain(saved) if change else None,
                "after": plain(used.config) if change else None,
            }
        )
    return sorted(items, key=lambda i: (i["kind"], i["name"].casefold(), i["key"]))


def _together(config: dict[str, Any], members: frozenset[str], resolver: Resolver) -> bool:
    return any(members <= found for found in switched_together(actions_of(config), resolver))


@callback
def _around(hass: HomeAssistant, members: frozenset[str]) -> set[str]:
    """The groups that contain one of these entities, also through other groups."""
    groups = {
        s.entity_id: {str(i) for i in inside}
        for s in hass.states.async_all()
        if isinstance(inside := s.attributes.get("entity_id"), (list, tuple))
    }
    found: set[str] = set()
    todo = set(members)
    while todo:
        todo = {g for g, inside in groups.items() if inside & todo} - found
        found |= todo
    return found - members
