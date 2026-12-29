"""Automations that make lights follow another light: "when the sofa turns on, turn on the shelf".

These lights belong in one group with the light that they follow. follow_of reads one
configuration, and knows Home Assistant only through a Resolver; async_followers makes the
suggestions. Only if the lights follow on and off: one direction is not a group.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import asdict, dataclass, field
import logging
from typing import Any

from homeassistant.core import HomeAssistant, callback

from .const import GROUP_DOMAINS
from .model import Group, entity_name, make_member
from .suggestions import (
    Resolver,
    actions_of,
    as_list,
    command_of,
    loaded_configurations,
    make_resolver,
)

_LOGGER = logging.getLogger(__name__)

_ON, _OFF = "turn_on", "turn_off"
_DEVICE_TRIGGERS = {"turned_on": _ON, "turned_off": _OFF}
_STATES = {"on": _ON, "off": _OFF}


@dataclass(slots=True)
class Follow:
    """What one automation does after another light."""

    leader: str
    verb: str  # turn_on or turn_off, for the leader and for the lights
    lights: set[str] = field(default_factory=set)
    exact: bool = True  # it does nothing else, so a group can replace it
    missing: set[str] = field(default_factory=set)  # it names them, but they do not exist


def follow_of(config: dict[str, Any], resolver: Resolver) -> Follow | None:
    """The lights that this automation makes follow; None if it does something else."""
    if "use_blueprint" in config:
        return None
    triggers = [t for t in as_list(config.get("triggers", config.get("trigger"))) if _is_enabled(t)]
    starts = {_start(t, resolver) for t in triggers}
    if len(starts) != 1 or (start := starts.pop()) is None:
        return None
    found = Follow(*start)
    found.exact = not as_list(config.get("conditions", config.get("condition"))) and not any(
        "for" in t for t in triggers
    )
    for step in as_list(actions_of(config)):
        if not _is_enabled(step):
            continue
        command = command_of(step, resolver) if isinstance(step, dict) else None
        if command is None:
            found.exact = False
            continue
        (verb, data), level, entities = command
        if verb != found.verb:
            return None  # the opposite, or toggle
        if level is not None or data != "{}":
            found.exact = False  # a look of its own
        missing = _missing(step, resolver)
        if not entities and not missing:
            found.exact = False  # an area, or a template
        found.lights |= entities
        found.missing |= missing
    found.lights.discard(found.leader)
    return found if found.lights else None


def _is_enabled(step: Any) -> bool:
    return not isinstance(step, dict) or step.get("enabled", True) is True


def _start(trigger: Any, resolver: Resolver) -> tuple[str, str] | None:
    """The one light or switch that starts the automation, and what it does then."""
    if not isinstance(trigger, dict):
        return None
    kind = str(trigger.get("trigger") or trigger.get("platform") or "")
    entities = trigger.get("entity_id")
    if kind == "device":
        verb = _DEVICE_TRIGGERS.get(str(trigger.get("type")))
    elif kind == "state":
        if "attribute" in trigger:
            return None
        to = as_list(trigger.get("to"))
        verb = _STATES.get(str(to[0])) if len(to) == 1 else None
    else:  # light.turned_on
        domain, _, name = kind.partition(".")
        verb = _DEVICE_TRIGGERS.get(name) if domain in GROUP_DOMAINS else None
        target = trigger.get("target")
        if not isinstance(target, dict) or target.keys() - {"entity_id"}:
            return None
        entities = target.get("entity_id")
    ids = as_list(entities)
    if verb is None or len(ids) != 1 or not isinstance(ids[0], str):
        return None
    leader = resolver.entity(ids[0])
    if leader is None or leader.split(".", 1)[0] not in GROUP_DOMAINS:
        return None
    return leader, verb


def _missing(step: dict[str, Any], resolver: Resolver) -> set[str]:
    """The entity ids in an action that do not exist."""
    places = [step, step.get("target"), step.get("data")]
    ids: Iterable[Any] = (
        i for place in places if isinstance(place, dict) for i in as_list(place.get("entity_id"))
    )
    return {
        i
        for i in ids
        if isinstance(i, str) and "{" not in i and "." in i
        if resolver.entity(i) is None
    }


@callback
def async_replaced(hass: HomeAssistant, leader: str, lights: set[str]) -> list[str]:
    """The automations that are off, and make these lights follow the leader when they are on."""
    resolver = make_resolver(hass)
    found = []
    for entity_id, config, _url in loaded_configurations(hass):
        if entity_id[:11] != "automation." or not hass.states.is_state(entity_id, "off"):
            continue
        try:
            follow = follow_of(config, resolver)
        except Exception:
            _LOGGER.exception("Could not read what starts %s", entity_id)
            continue
        if follow and follow.leader == leader and follow.lights & lights:
            found.append(entity_id)
    return sorted(found)


@callback
def async_followers(
    hass: HomeAssistant, groups: list[Group], dismissed: set[str]
) -> tuple[list[dict[str, Any]], set[str]]:
    """The lights to add to a group with the one that they follow, and all these automations."""
    resolver = make_resolver(hass)
    by_leader: dict[str, dict[str, Follow]] = {}
    urls: dict[str, str | None] = {}
    for entity_id, config, edit_url in loaded_configurations(hass):
        try:
            follow = follow_of(config, resolver) if entity_id[:11] == "automation." else None
        except Exception:
            _LOGGER.exception("Could not read what starts %s", entity_id)
            continue
        if follow:
            by_leader.setdefault(follow.leader, {})[entity_id] = follow
            urls[entity_id] = edit_url
    members_of = {g.entity_id: {m.entity_id for m in g.members} for g in groups if g.entity_id}
    found, known = [], set()
    for leader, follows in sorted(by_leader.items()):
        if len({f.verb for f in follows.values()}) < 2:
            continue
        known |= follows.keys()
        # one that is off is replaced already
        on = {k: f for k, f in follows.items() if (s := hass.states.get(k)) and s.state != "off"}
        together = {leader, *members_of.get(leader, ())}
        for ids in members_of.values():
            if leader in ids:
                together |= ids
        members = sorted({e for f in on.values() for e in f.lights} - together)
        if not members:
            continue
        exact = {k: f for k, f in on.items() if f.exact}
        suggestion_id = f"follow:{leader}:{','.join(members)}"
        found.append(
            {
                "id": suggestion_id,
                "domain": "light" if any(m.startswith("light.") for m in members) else "switch",
                "name": "",
                "members": [asdict(make_member(hass, e)) for e in members],
                "uses": [
                    {
                        "entity_id": key,
                        "name": entity_name(hass, key),
                        "edit_url": urls[key],
                        "brightness": None,
                    }
                    for key in sorted(on)
                ],
                "existing": None,
                "dismissed": suggestion_id in dismissed,
                "follow": {
                    "leader": leader,
                    "name": entity_name(hass, leader),
                    # the group does both directions, so it replaces only both
                    "replaces": sorted(exact) if len({f.verb for f in exact.values()}) == 2 else [],
                    "missing": sorted({e for f in on.values() for e in f.missing}),
                },
            }
        )
    return found, known
