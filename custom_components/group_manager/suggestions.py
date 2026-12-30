"""Groups to suggest: lights or switches that automations and scripts switch together.

The first part reads one configuration and finds the sets of entities that it
switches together; it knows Home Assistant only through a Resolver. The second
part (async_suggestions) reads the automations and scripts that are loaded.
This part only reads; group_usage.py puts a group in place of the members.
The third part (async_on_screens) looks at the tiles of touch screens.

Switched together means: in one sequence, with the same command (on, off,
toggle) and the same data, and with no delay, wait or condition in between.
One brightness for some of the lights is no difference: a group turns on with
it, and lights that cannot dim ignore it. Two brightnesses are one.
An action whose entities are not fixed (a template) or that has a grouping
already (an area, floor or label) does not count.
"""

from __future__ import annotations

from collections.abc import Callable, Collection, Iterable, Iterator, Mapping
from dataclasses import asdict, dataclass, field
from itertools import combinations
import json
import logging
from typing import TYPE_CHECKING, Any

from homeassistant.const import STATE_OFF
from homeassistant.core import HomeAssistant, callback, valid_entity_id
from homeassistant.helpers import area_registry as ar, entity_registry as er
from homeassistant.helpers.target import TargetSelection, async_extract_referenced_entity_ids

from .const import GROUP_DOMAINS
from .model import Group, area_of, entity_name, make_member
from .sources import WARNING_OTHER_MEMBERS
from .tiles import shown_together

if TYPE_CHECKING:
    from .screens import Screen

_LOGGER = logging.getLogger(__name__)

_VERBS = frozenset({"turn_on", "turn_off", "toggle"})
_PAUSES = ("delay", "wait_template", "wait_for_trigger")
CONDITIONS = ("condition", "and", "or", "not")
NESTED = ("sequence", "choose", "default", "then", "else", "repeat", "parallel")
_TARGETS = ("entity_id", "device_id")
_GROUPED_TARGETS = ("area_id", "floor_id", "label_id", "exclude")
# the keys of a device action that are not data of the command
_DEVICE_ACTION_KEYS = frozenset(
    {"device_id", "entity_id", "domain", "type", "metadata", "alias", "id", "enabled"}
    | {"continue_on_error", "note"}
)
# first words that automation names share but that name no group
_NO_NAMES = frozenset({"turn", "switch", "toggle", "all", "the", "lights", "light", "auto"})


# ---- one configuration: the sets it switches together ----


@dataclass(frozen=True, slots=True)
class Resolver:
    """Ids in a configuration to entity ids that exist."""

    entity: Callable[[str], str | None]  # an entity id or registry id
    device: Callable[[str], Iterable[str]]  # a device's entities


@dataclass(slots=True)
class _Together:
    """The entities of one sequence, by command and data, until something ends the sets."""

    found: Found
    # for each command: the entities by brightness, None for no brightness
    open: dict[tuple[str, str], dict[str | None, set[str]]] = field(default_factory=dict)

    def add(self, key: tuple[str, str], level: str | None, entities: set[str]) -> None:
        self.open.setdefault(key, {}).setdefault(level, set()).update(entities)

    def end(self) -> None:
        for by_level in self.open.values():
            for domain in GROUP_DOMAINS:
                self._add(
                    {
                        level: own
                        for level, entities in by_level.items()
                        if (own := {e for e in entities if e.split(".", 1)[0] == domain})
                    }
                )
        self.open.clear()

    def _add(self, by_level: dict[str | None, set[str]]) -> None:
        levels = [level for level in by_level if level is not None]
        if len(levels) == 1:
            entities = frozenset().union(*by_level.values())
            self.found[entities] = levels[0] if None in by_level else self.found.get(entities)
            return
        for entities in by_level.values():
            self.found.setdefault(frozenset(entities), None)


# the sets, each with the brightness that only some of its lights get
type Found = dict[frozenset[str], str | None]


def switched_together(actions: Any, resolver: Resolver) -> Found:
    """The sets of two or more entities of one domain that these actions switch together."""
    found: Found = {}
    _sequence(actions, resolver, found)
    return {entities: level for entities, level in found.items() if len(entities) > 1}


def _sequence(actions: Any, resolver: Resolver, found: Found) -> None:
    together = _Together(found)
    for step in as_list(actions):
        _step(step, resolver, together)
    together.end()


def _step(step: Any, resolver: Resolver, together: _Together) -> None:
    if not isinstance(step, dict):  # a template condition
        together.end()
        return
    if step.get("enabled", True) is not True:
        return
    if any(key in step for key in CONDITIONS):  # a device condition has a device_id too
        together.end()
        return
    if (command := command_of(step, resolver)) is not None:
        together.add(*command)
        return
    if "action" in step or "service" in step or "device_id" in step:
        return  # another action, for example a notification
    _branches(step, resolver, together)
    if _pauses(step):
        together.end()


def _branches(step: dict[str, Any], resolver: Resolver, together: _Together) -> None:
    """The sequences in a step, each on its own; single parallel actions belong to the step's."""
    for branch in as_list(step.get("parallel")):
        inner = branch.get("sequence") if isinstance(branch, dict) else branch
        steps = as_list(branch if inner is None else inner)
        if len(steps) == 1 and isinstance(steps[0], dict) and not _nested(steps[0]):
            _step(steps[0], resolver, together)
        else:
            _sequence(steps, resolver, together.found)
    for option in as_list(step.get("choose")):
        if isinstance(option, dict):
            _sequence(option.get("sequence"), resolver, together.found)
    if isinstance(repeat := step.get("repeat"), dict):
        _sequence(repeat.get("sequence"), resolver, together.found)
    for key in ("sequence", "default", "then", "else"):
        _sequence(step.get(key), resolver, together.found)


def command_of(
    step: dict[str, Any], resolver: Resolver
) -> tuple[tuple[str, str], str | None, set[str]] | None:
    """An on, off or toggle action: its command with its data, brightness, and entities."""
    name = step.get("action") or step.get("service")
    if isinstance(name, str):
        domain, _, verb = name.partition(".")
        if domain not in (*GROUP_DOMAINS, "homeassistant") or verb not in _VERBS:
            return None
        data = step.get("data") or {}
        target = step.get("target") or {}
        if not isinstance(data, dict) or not isinstance(target, dict):
            return None  # a template
        entities = _targets([step, target, data], resolver)
        data = {k: v for k, v in data.items() if k not in _TARGETS}
    elif step.get("domain") in GROUP_DOMAINS and step.get("type") in _VERBS:
        domain, verb = step["domain"], step["type"]
        # the device is where the entity is, not a target of its own
        entities = _targets([{"entity_id": step.get("entity_id")}], resolver)
        data = {k: v for k, v in step.items() if k not in _DEVICE_ACTION_KEYS}
    else:
        return None
    domains = GROUP_DOMAINS if domain == "homeassistant" else (domain,)
    entities = {e for e in entities if e.split(".", 1)[0] in domains}
    level, data = split_brightness(verb, data)
    return (verb, json.dumps(data, sort_keys=True, default=str)), level, entities


def split_brightness(verb: str, data: dict[str, Any]) -> tuple[str | None, dict[str, Any]]:
    """The brightness that lights turn on with ("45%", or a template), and the other data."""
    if verb != "turn_on":
        return None, data
    for key, full in (("brightness_pct", 100), ("brightness", 255)):
        if not (value := data.get(key)):  # 0 turns a light off
            continue
        try:
            level = f"{round(float(value) / full * 100)}%"
        except (TypeError, ValueError):
            level = str(value)
        return level, {k: v for k, v in data.items() if k != key}
    return None, data


def _targets(places: list[dict[str, Any]], resolver: Resolver) -> set[str]:
    """The entities an action names; none if they are not fixed or come from a grouping."""
    if any(place.get(key) for place in places for key in _GROUPED_TARGETS):
        return set()
    entities: set[str] = set()
    for place in places:
        for key in _TARGETS:
            for value in as_list(place.get(key)):
                if not isinstance(value, str) or "{" in value or value == "all":
                    return set()
                for part in filter(None, (p.strip() for p in value.split(","))):
                    if key == "device_id":
                        entities.update(resolver.device(part))
                    elif (entity_id := resolver.entity(part)) is not None:
                        entities.add(entity_id)
    return entities


def _nested(step: dict[str, Any]) -> bool:
    return any(key in step for key in (*NESTED, "if"))


def _pauses(step: Any) -> bool:
    """A delay or wait in the step, at any depth."""
    if isinstance(step, list):
        return any(_pauses(s) for s in step)
    if not isinstance(step, dict) or step.get("enabled", True) is not True:
        return False
    return any(key in step for key in _PAUSES) or any(_pauses(step.get(k)) for k in NESTED)


def as_list(value: Any) -> list[Any]:
    if value is None:
        return []
    return value if isinstance(value, list) else [value]


# ---- all configurations: which sets to suggest ----


def candidates(
    switched: Mapping[str, Collection[frozenset[str]]],
) -> list[tuple[frozenset[str], list[str]]]:
    """The sets worth a group, each with who switches it; the most used and largest first.

    These are the sets found and the common part of any two. A set inside a
    larger one that the same automations switch adds nothing.
    """
    sets = {entities for found in switched.values() for entities in found}
    sets |= {a & b for a, b in combinations(sets, 2) if len(a & b) > 1}
    # sets of different domains share nothing, so a common part has one domain too
    uses = {
        entities: frozenset(
            source for source, found in switched.items() if any(entities <= f for f in found)
        )
        for entities in sets
    }
    kept = [
        entities
        for entities in sets
        if not any(entities < other and uses[entities] == uses[other] for other in sets)
    ]
    kept.sort(key=lambda e: (-len(uses[e]), -len(e), sorted(e)))
    return [(entities, sorted(uses[entities])) for entities in kept]


def common_name(names: list[str]) -> str:
    """The first words that all these names share, up to a dash; empty if they say nothing."""
    if len(names) < 2:
        return ""
    words: list[str] = []
    for column in zip(*(name.split() for name in names), strict=False):
        if len({word.casefold() for word in column}) > 1 or not any(c.isalnum() for c in column[0]):
            break
        words.append(column[0])
    name = " ".join(words).rstrip(":,;- ")
    return "" if len(name) < 3 or name.split()[0].casefold() in _NO_NAMES else name


# ---- Home Assistant ----


@callback
def loaded_configurations(
    hass: HomeAssistant,
) -> Iterator[tuple[str, dict[str, Any], str | None]]:
    """Each automation and script that is loaded: its entity id, configuration and edit page."""
    for domain in ("automation", "script"):
        if (component := hass.data.get(domain)) is None:
            continue
        for entity in component.entities:
            # blueprints are filled in here
            if config := getattr(entity, "raw_config", None):
                key = entity.unique_id
                yield entity.entity_id, config, f"/config/{domain}/edit/{key}" if key else None


def actions_of(config: dict[str, Any]) -> Any:
    """The actions of an automation or script."""
    return config.get("actions", config.get("action", config.get("sequence")))


@callback
def async_suggestions(
    hass: HomeAssistant, groups: list[Group], dismissed: set[str], skip: Collection[str] = ()
) -> list[dict[str, Any]]:
    """The groups to suggest, for the panel. skip: automations with a better suggestion."""
    resolver = make_resolver(hass)
    switched: dict[str, Found] = {}
    urls: dict[str, str | None] = {}
    for entity_id, config, edit_url in loaded_configurations(hass):
        # an automation that is off switches nothing
        off = entity_id.startswith("automation.") and hass.states.is_state(entity_id, STATE_OFF)
        if off or entity_id in skip:
            continue
        try:
            found = switched_together(actions_of(config), resolver)
        except Exception:
            _LOGGER.exception("Could not read the actions of %s", entity_id)
            continue
        if found:
            switched[entity_id] = found
            urls[entity_id] = edit_url
    existing = {
        frozenset(m.entity_id for m in g.members): g.id
        for g in groups
        if g.entity_id and WARNING_OTHER_MEMBERS not in g.warnings
    }
    result = []
    for entities, sources in candidates(switched):
        members = sorted(entities)
        domain = members[0].split(".", 1)[0]
        suggestion_id = f"{domain}:{','.join(members)}"
        uses = [
            {
                "entity_id": s,
                "name": entity_name(hass, s),
                "edit_url": urls[s],
                "brightness": some_brightness(switched[s], entities),
            }
            for s in sources
        ]
        result.append(
            {
                "id": suggestion_id,
                "domain": domain,
                "name": _shared_area(hass, members) or common_name([u["name"] for u in uses]),
                "members": [asdict(make_member(hass, e)) for e in members],
                "uses": uses,
                "existing": existing.get(entities),
                "dismissed": suggestion_id in dismissed,
            }
        )
    return result


@callback
def async_on_screens(
    hass: HomeAssistant,
    groups: Iterable[Group],
    dismissed: set[str],
    screens: Iterable[Screen],
    others: Iterable[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """The lights of one area that have separate tiles on one page of a touch screen.

    This says less than an automation that switches them together. So only lights count, and
    none if a group or another suggestion (others) has them all already. Plugs that are
    adjacent to each other on a screen are seldom for one thing.
    """
    registry = er.async_get(hass)
    inside = {g.entity_id: {m.entity_id for m in g.members} for g in groups if g.entity_id}
    known = [*inside.values(), *({m["entity_id"] for m in s["members"]} for s in others)]
    found: dict[frozenset[str], dict[str, Any]] = {}
    for screen in screens:
        for page, section, entities in shown_together(screen.layout or {}):
            by_area: dict[str, set[str]] = {}
            for entity_id in entities:
                state = hass.states.get(entity_id)
                if state is None or not entity_id.startswith("light."):
                    continue
                if entity_id in inside or "entity_id" in state.attributes:
                    continue  # a group has its own tile
                if area := area_of(hass, registry.async_get(entity_id)):
                    by_area.setdefault(area, set()).add(entity_id)
            for lights in by_area.values():
                if len(lights) < 2 or any(lights <= members for members in known):
                    continue
                members = sorted(lights)
                suggestion = found.setdefault(
                    frozenset(lights),
                    {
                        "id": f"light:{','.join(members)}",
                        "domain": "light",
                        "name": section or _shared_area(hass, members),
                        "members": [asdict(make_member(hass, e)) for e in members],
                        "uses": [],
                        "screens": [],
                        "existing": None,
                        "dismissed": f"light:{','.join(members)}" in dismissed,
                    },
                )
                suggestion["screens"].append({"name": screen.name, "page": page, "url": screen.url})
    return list(found.values())


def some_brightness(found: Found, entities: frozenset[str]) -> str | None:
    """The brightness that only some of these lights get now; none if a template has it."""
    levels = {level for f, level in found.items() if entities <= f and level and "{" not in level}
    return levels.pop() if len(levels) == 1 else None


@callback
def make_resolver(hass: HomeAssistant) -> Resolver:
    registry = er.async_get(hass)

    def entity(entity_or_registry_id: str) -> str | None:
        if (entry := registry.async_get(entity_or_registry_id)) is not None:
            return entry.entity_id
        if valid_entity_id(entity_or_registry_id) and hass.states.get(entity_or_registry_id):
            return entity_or_registry_id
        return None

    def device(device_id: str) -> set[str]:
        selected = async_extract_referenced_entity_ids(
            hass, TargetSelection({"device_id": [device_id]}), expand_group=False
        )
        return selected.referenced | selected.indirectly_referenced

    return Resolver(entity, device)


@callback
def _shared_area(hass: HomeAssistant, members: list[str]) -> str:
    """The name of the area that all members are in."""
    registry = er.async_get(hass)
    areas = {area_of(hass, registry.async_get(e)) for e in members}
    area_id = areas.pop() if len(areas) == 1 else None
    area = ar.async_get(hass).async_get_area(area_id) if area_id else None
    return area.name if area else ""
