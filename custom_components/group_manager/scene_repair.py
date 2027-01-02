"""Repair a scene: other lights in the place of the ones that are gone, and single lamps.

The first part is functions that make a new configuration from the old one.
They change only the entities that the user selected, and white tones that
Home Assistant does not read any more. The second part (SceneRepair) works as
group_usage.py does: async_preview changes nothing, async_start remembers the
scene as it is, and the panel saves it through the editor of Home Assistant.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from copy import deepcopy
from dataclasses import dataclass, field
from typing import Any

from homeassistant.const import STATE_OFF, STATE_ON
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.storage import Store

from .const import DOMAIN, GROUP_DOMAINS
from .helpers_flow import ERR_INVALID, ERR_NOT_FOUND, HelperError
from .model import Group, entity_name
from .scenes import (
    COLOR_KEYS,
    OLD_TONE,
    PROBLEM_MISSING,
    PROBLEM_NO_SETTING,
    SCENE_DOMAIN,
    TONE,
    exists,
    has_old_tone,
    kelvin_of,
    name_in_scene,
    own_scenes,
)
from .usages import plain, read_files

_STORAGE_VERSION = 1

# what a new light cannot do, so that the scene does not have it any more
LOST_BRIGHTNESS = "brightness"
LOST_TONE = "tone"
LOST_COLOR = "color"
LOST_EFFECT = "effect"

_COLOR_MODES = frozenset({"hs", "xy", "rgb", "rgbw", "rgbww"})
_WHITE_MODES = frozenset({"rgbw", "rgbww"})
_ONLY_ON = frozenset({"onoff"})
# the parts of a setting; all else in a scene is about the light that was there
_SETTING = ("state", "brightness", "color_mode", TONE, *COLOR_KEYS, "effect")


@dataclass(frozen=True, slots=True)
class Lamp:
    """A light that gets a setting: what it can do."""

    entity_id: str
    name: str
    modes: frozenset[str] = frozenset()  # none: not known, so it gets everything
    effects: tuple[str, ...] = ()


@dataclass(slots=True)
class Repaired:
    """A scene with its changes."""

    config: dict[str, Any]
    lost: dict[str, list[str]] = field(default_factory=dict)  # by new light: the LOST_ words
    tones: list[str] = field(default_factory=list)  # lights with a white tone in kelvin now


def with_new_tone(value: Any) -> Any:
    """The setting with its white tone in a form that Home Assistant reads."""
    if not isinstance(value, dict) or not has_old_tone(value):
        return value
    old = {OLD_TONE, "min_mireds", "max_mireds"}
    new = {k: v for k, v in value.items() if k not in old}
    return new | {TONE: kelvin_of(value[OLD_TONE]), "color_mode": "color_temp"}


def for_lamp(value: Any, lamp: Lamp) -> tuple[Any, list[str]]:
    """The same setting for another light, and what this light cannot do."""
    if not isinstance(value, dict):
        return value, []
    new = {k: v for k in _SETTING if (v := value.get(k)) is not None}
    lost: list[str] = []
    if not lamp.entity_id.startswith("light."):
        new = {k: v for k, v in new.items() if k == "state"}
    elif lamp.modes:
        if lamp.modes == _ONLY_ON and new.pop("brightness", None) is not None:
            lost.append(LOST_BRIGHTNESS)
        mode = new.get("color_mode")
        colored = mode in _COLOR_MODES or (mode is None and any(k in new for k in COLOR_KEYS))
        toned = not colored and TONE in new
        can_color = bool(lamp.modes & _COLOR_MODES)
        if (colored and not can_color) or (
            toned and not can_color and "color_temp" not in lamp.modes
        ):
            lost.append(LOST_COLOR if colored else LOST_TONE)
            colored = toned = False
        if not colored and not toned:
            for key in ("color_mode", TONE, *COLOR_KEYS):
                new.pop(key, None)
        elif mode in _WHITE_MODES and mode not in lamp.modes and new.get("rgb_color"):
            new["color_mode"] = "rgb"
        effect = new.get("effect")
        if effect is not None and effect not in lamp.effects:
            del new["effect"]
            if str(effect).casefold() not in ("", "none", "off"):
                lost.append(LOST_EFFECT)
    return new | {"friendly_name": lamp.name}, lost


def _owners(split: Mapping[str, list[Lamp]], stays: Mapping[str, Iterable[str]]) -> dict[str, str]:
    """By lamp: the group that sets it, if more than one does. The smallest one is the exact one."""
    groups = [(list(lamps), group) for group, lamps in stays.items()]
    groups += [([lamp.entity_id for lamp in lamps], group) for group, lamps in split.items()]
    owners: dict[str, str] = {}
    for lamps, group in sorted(groups, key=lambda x: len(x[0])):
        for lamp in lamps:
            owners.setdefault(lamp, group)
    return owners


def repair(
    config: Mapping[str, Any],
    choices: Mapping[str, Lamp | None],
    split: Mapping[str, list[Lamp]] | None = None,
    groups: Mapping[str, Iterable[str]] | None = None,
) -> Repaired:
    """The scene with other lights. None: without this entity. split: lamps for a group.

    groups: the lamps of each group in the scene, for lamps that are in more than one.
    """
    new = deepcopy(dict(config))
    done = Repaired(new)
    old = config.get("entities") or {}
    metadata = dict(new.get("metadata") or {})
    entities: dict[str, Any] = {}
    # what stays keeps its own setting
    stays = {e for e in old if e not in choices and e not in (split or {})}
    divided = {g: lamps for g, lamps in (split or {}).items() if g not in choices}
    owners = _owners(divided, {g: lamps for g, lamps in (groups or {}).items() if g in stays})

    def put(source: str, lamp: Lamp, value: Any) -> None:
        if lamp.entity_id in stays or lamp.entity_id in entities:
            return
        entities[lamp.entity_id], lost = for_lamp(value, lamp)
        if lost:
            done.lost[lamp.entity_id] = lost
        if source in metadata:
            metadata[lamp.entity_id] = metadata[source]

    for entity_id, saved in old.items():
        value = with_new_tone(saved)
        if entity_id in choices:
            if (lamp := choices[entity_id]) is not None:
                put(entity_id, lamp, value)
        elif split and entity_id in split:
            for lamp in split[entity_id]:
                if owners[lamp.entity_id] == entity_id:
                    put(entity_id, lamp, value)
        else:
            entities[entity_id] = value
            if value is not saved:
                done.tones.append(entity_id)
            continue
        metadata.pop(entity_id, None)
    new["entities"] = entities
    if "metadata" in new:
        new["metadata"] = metadata
    return done


def _states(config: Mapping[str, Any]) -> dict[str, tuple[str, dict[str, Any]]]:
    """The settings, in the form that two of them can be compared in."""
    found = {}
    for entity_id, value in (config.get("entities") or {}).items():
        rest = dict(value) if isinstance(value, dict) else {"state": value}
        state = rest.pop("state", None)
        state = (STATE_ON if state else STATE_OFF) if isinstance(state, bool) else str(state)
        found[entity_id] = (state, plain(rest))
    return found


class SceneRepair:
    """Repairs the scenes of Home Assistant, and goes back."""

    def __init__(self, hass: HomeAssistant, groups: Callable[[], Iterable[Group]]) -> None:
        """Ask the index for the groups."""
        self.hass = hass
        self._groups = groups
        self._store: Store[dict[str, Any]] = Store(hass, _STORAGE_VERSION, f"{DOMAIN}.scenes")
        self._records: dict[str, dict[str, Any]] = {}  # by id of the scene: {before, after}

    async def async_load(self) -> None:
        """Read the records."""
        self._records = (await self._store.async_load() or {}).get("scenes", {})

    @callback
    def can_undo(self) -> set[str]:
        """The scenes that are as Group Manager made them."""
        found = set()
        for entity_id, config in own_scenes(self.hass):
            if (record := self._records.get(config.id or "")) is None:
                continue
            now = {e: (s.state, plain(dict(s.attributes))) for e, s in config.states.items()}
            if now == _states(record["after"]):
                found.add(entity_id)
        return found

    async def async_preview(
        self, scene: str, choices: Mapping[str, str], split: Iterable[str] = ()
    ) -> dict[str, Any]:
        """What the change does, and what there is to select. It changes nothing."""
        key, config = await self._async_config(scene)
        result = self._repair(config, choices, split)
        before, after = plain(config), plain(result.config)
        entities = config.get("entities") or {}
        return {
            "item": self._item(key, config, before, after),
            "problems": [
                problem
                for entity_id, value in entities.items()
                if (problem := self._problem(entity_id, value, entities))
            ],
            "groups": [
                {"entity_id": e, "name": entity_name(self.hass, e), "lamps": lamps}
                for e in entities
                if (lamps := self._lamps_of(e))
            ],
            "tones": [e for e in result.tones if exists(self.hass, e)],
            "lost": result.lost,
            "empty": not any(exists(self.hass, e) for e in result.config["entities"]),
        }

    async def async_start(
        self, scene: str, choices: Mapping[str, str], split: Iterable[str] = ()
    ) -> dict[str, Any]:
        """Remember the scene as it is. Returns what the panel must save."""
        key, config = await self._async_config(scene)
        result = self._repair(config, choices, split)
        if not result.config["entities"]:
            raise HelperError(ERR_INVALID, "A scene without an entity is not possible")
        before, after = plain(config), plain(result.config)
        if before != after:
            self._records[key] = {"before": before, "after": after}
            await self._store.async_save({"scenes": self._records})
        return self._item(key, config, before, after)

    async def async_revert(self, scene: str) -> dict[str, Any]:
        """What the panel must save to go back. Only if nobody changed the scene since then."""
        key, config = await self._async_config(scene)
        if (record := self._records.get(key)) is None:
            raise HelperError(ERR_NOT_FOUND, "Group Manager did not change this scene")
        if plain(config) != record["after"]:
            raise HelperError(ERR_INVALID, "Somebody changed this scene after the repair")
        return self._item(key, config, record["after"], record["before"])

    # ---- parts ----

    async def _async_config(self, scene: str) -> tuple[str, dict[str, Any]]:
        key = next((c.id for e, c in own_scenes(self.hass) if e == scene), None)
        files = await self.hass.async_add_executor_job(read_files, self.hass)
        if key is None or (config := files[SCENE_DOMAIN].get(key)) is None:
            raise HelperError(ERR_NOT_FOUND, "The editor of Home Assistant cannot save this scene")
        return key, config

    @staticmethod
    def _item(key: str, config: Mapping[str, Any], before: Any, after: Any) -> dict[str, Any]:
        """In the form of a Usage (usages.py), which the panel can save."""
        change = before != after
        return {
            "id": f"{SCENE_DOMAIN}:{key}",
            "kind": SCENE_DOMAIN,
            "key": key,
            "name": str(config.get("name") or key).strip(),
            "url": f"/config/{SCENE_DOMAIN}/edit/{key}",
            "change": change,
            "before": before if change else None,
            "after": after if change else None,
        }

    @callback
    def _repair(
        self, config: Mapping[str, Any], choices: Mapping[str, str], split: Iterable[str]
    ) -> Repaired:
        entities = config.get("entities") or {}
        for entity_id, new in choices.items():
            if entity_id not in entities:
                raise HelperError(ERR_INVALID, "Somebody changed this scene. Open it again.")
            if new and (new.split(".", 1)[0] not in GROUP_DOMAINS or not exists(self.hass, new)):
                raise HelperError(ERR_NOT_FOUND, f"{new} does not exist")
        return repair(
            config,
            {old: self._lamp(new) if new else None for old, new in choices.items()},
            {
                group: [self._lamp(e) for e in lamps]
                for group in split
                if group in entities and (lamps := self._lamps_of(group))
            },
            {e: lamps for e in entities if (lamps := self._lamps_of(e))},
        )

    @callback
    def _lamp(self, entity_id: str) -> Lamp:
        state = self.hass.states.get(entity_id)
        entry = er.async_get(self.hass).async_get(entity_id)
        # an unavailable light has no attributes, but the registry knows what it can do
        can = {**((entry and entry.capabilities) or {}), **(state.attributes if state else {})}
        return Lamp(
            entity_id,
            entity_name(self.hass, entity_id),
            frozenset(str(mode) for mode in can.get("supported_color_modes") or ()),
            tuple(can.get("effect_list") or ()),
        )

    @callback
    def _lamps_of(self, entity_id: str) -> list[str]:
        """The single lights of a group, also of the groups in it; none: it is not a group."""
        members = {g.entity_id: [m.entity_id for m in g.members] for g in self._groups()}
        found: dict[str, None] = {}
        todo, seen = list(members.get(entity_id, ())), {entity_id}
        while todo:
            part = todo.pop(0)
            if part in seen:
                continue
            seen.add(part)
            if part in members:
                todo = [*members[part], *todo]
            elif exists(self.hass, part):
                found[part] = None
        return list(found)

    @callback
    def _problem(
        self, entity_id: str, value: Any, entities: Mapping[str, Any]
    ) -> dict[str, Any] | None:
        saved = value if isinstance(value, dict) else {"state": value}
        is_light = entity_id.split(".", 1)[0] in GROUP_DOMAINS
        state = saved.get("state")
        usable = isinstance(state, bool) or state in (STATE_ON, STATE_OFF)
        if not exists(self.hass, entity_id):
            problem = PROBLEM_MISSING
        elif is_light and not usable:
            problem = PROBLEM_NO_SETTING
        else:
            return None
        name = name_in_scene(self.hass, entity_id, saved)
        proposal = None
        if is_light and usable and name != entity_id:
            same = [
                s.entity_id
                for s in self.hass.states.async_all(GROUP_DOMAINS)
                if entity_name(self.hass, s.entity_id).strip().casefold() == name.casefold()
            ]
            # two with this name: the user must tell which one
            if len(same) == 1 and same[0] not in entities:
                proposal = same[0]
        return {
            "entity_id": entity_id,
            "name": name,
            "problem": problem,
            "light": is_light and usable,
            "proposal": proposal,
        }
