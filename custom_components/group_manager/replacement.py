"""Another light or switch in the place of one, two that have each other's id, and dead ones.

Three changes, all with the steps of show_as.py: async_preview changes nothing, async_start
makes the part that Home Assistant has no editor for, the panel saves the rest one by one,
and async_revert is the way back.

* replace, how "places": each place gets the id of the new one.
* replace, how "id": the new one gets the old id. Then only the places change that name the
  new one by its present id, or a piece of hardware and not an entity id.
  The other entities of the device change with it, if something uses them (parts.py).
* swap: two devices get each other's entity ids, names and areas.
* readable: entity ids in the place of internal ids, which belong to one piece of hardware.
* remove: dead ones go out of groups and scenes, and out of Home Assistant if nothing
  provides them any more.

The ids change one after the other. So the record has the ids that are wanted before the
first one changes, and async_resume completes them if Home Assistant stopped in between.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Collection, Iterable, Mapping
import contextlib
from copy import deepcopy
from dataclasses import asdict, replace as with_
import logging
from typing import Any
from uuid import uuid4

from homeassistant.const import ATTR_RESTORED
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.helpers.storage import Store

from .const import DOMAIN, GROUP_DOMAINS, SOURCE_HELPER, SOURCE_OWN
from .health import GONE, OK, ORPHAN, Health, same_device
from .helpers_flow import ERR_FLOW, ERR_INVALID, ERR_NOT_FOUND, HelperError
from .link import GroupLinks
from .model import Group, device_entities, device_name, entity_name
from .own_groups import OwnGroups
from .parts import Part, device_of, find
from .replace import Entities, replace
from .screens import KIND_TESSERA, Screen
from .show_as import SaveScreen
from .tiles import replace_on_tiles
from .usages import (
    Usage,
    async_usages,
    bindings,
    make_entities,
    plain,
    read_files,
    registry_names,
)

_LOGGER = logging.getLogger(__name__)
_STORAGE_VERSION = 1
_MOST_RECORDS = 20
_RENAME_TIMEOUT = 15
REPLACE, SWAP, REMOVE, READABLE = "replace", "swap", "remove", "readable"
PLACES, ID = "places", "id"
# what the new one can take over
AREA, NAME, LABELS = "area", "name", "labels"


class Replacements:
    """Replaces, swaps and removes lights and switches."""

    def __init__(
        self,
        hass: HomeAssistant,
        *,
        health: Health,
        own: OwnGroups,
        links: GroupLinks,
        groups: Callable[[], list[Group]],
        screens: Callable[[], Collection[Screen]],
        save_screen: SaveScreen,
    ) -> None:
        """Use what the index has."""
        self.hass = hass
        self._health = health
        self._own = own
        self._links = links
        self._groups = groups
        self._screens = screens
        self._save_screen = save_screen
        self._store: Store[dict[str, Any]] = Store(hass, _STORAGE_VERSION, f"{DOMAIN}.replaced")
        self._records: dict[str, dict[str, Any]] = {}
        self._lock = asyncio.Lock()

    async def async_load(self) -> None:
        """Read the records."""
        self._records = (await self._store.async_load() or {}).get("records", {})

    async def _async_save(self) -> None:
        for key in list(self._records)[:-_MOST_RECORDS]:
            del self._records[key]
        await self._store.async_save({"records": self._records})

    @callback
    def snapshot(self) -> list[dict[str, Any]]:
        """What the user can undo, the last one first."""
        return [
            {"record": key, "kind": r["kind"], "title": r["title"]}
            for key, r in reversed(self._records.items())
        ]

    async def async_resume(self) -> None:
        """Complete the ids of a change that stopped in the middle."""
        for record in self._records.values():
            if record.get("running"):
                _LOGGER.warning(
                    "Completing a change of entity ids that stopped: %s", record["title"]
                )
                try:
                    await self._async_ids(record["running"])
                    await self._async_groups(record["groups"], "after")
                except (HelperError, ValueError) as err:
                    _LOGGER.error("Could not complete the change of entity ids: %s", err)
                    continue
                record["running"] = None
                await self._async_save()

    # ---- replace ----

    async def async_preview(
        self,
        old: str,
        new: str,
        how: str | None = None,
        take: list[str] | None = None,
        *,
        parts: Mapping[str, str] | None = None,
    ) -> dict[str, Any]:
        """What the replacement does. It changes nothing.

        parts: for each other entity of the old device the one in its place, or nothing.
        """
        self._check(old, new)
        a, b = self._health.lamp(old), self._health.lamp(new)
        same = same_device(a, b)
        why_not = self._why_no_id(old, new)
        how = how or (ID if same and not why_not else PLACES)
        if how == ID and why_not:
            raise HelperError(ERR_INVALID, why_not)
        takes = self._takes(old, new)
        shown = await self._async_parts(old, new, how, parts)
        pairs = {old: new} | {p.entity_id: p.to for p in shown if p.to}
        groups, items = await self._async_changes(pairs, how)
        return {
            "old": self._about(old),
            "new": self._about(new),
            "same": same,
            "how": how,
            "no_id": why_not,
            "old_moves": self._free_id(old) if how == ID and self._entry(old) else None,
            "takes": [{"what": k, **v} for k, v in takes.items()],
            "parts": [asdict(p) for p in shown],
            "groups": groups,
            "native": self._native(old),
            "items": [asdict(i) for i in items],
            "names": self._names(items),
            "take": [k for k in takes if take is None or k in take],
        }

    async def async_start(
        self,
        old: str,
        new: str,
        how: str,
        take: Collection[str],
        skip: Collection[str],
        *,
        parts: Mapping[str, str] | None = None,
    ) -> dict[str, Any]:
        """Replace. skip: the places and groups that stay. Returns what the panel must save."""
        async with self._lock:
            self._check(old, new)
            if how == ID and (why := self._why_no_id(old, new)):
                raise HelperError(ERR_INVALID, why)
            shown = await self._async_parts(old, new, how, parts)
            pairs = {old: new} | {p.entity_id: p.to for p in shown if p.to}
            groups, items = await self._async_changes(pairs, how)
            # with the old id, a place that stays as it is would lose its light
            skip = set(skip) if how == PLACES else set()
            groups = [g for g in groups if g["id"] not in skip]
            items = [i for i in items if i.id not in skip]
            ids = {a: self._free_id(a) for a in pairs} | {b: a for a, b in pairs.items()}
            wanted = self._new_ids(ids) if how == ID else {}
            record = self._record(REPLACE, entity_name(self.hass, new), groups, items, ids, wanted)
            record |= {"old": old, "new": new, "how": how, "pairs": pairs}
            # these stay on purpose
            record["left"] = [p.entity_id for p in shown if not p.to]
            takes = {k: v for k, v in self._takes(old, new).items() if k in take}
            await self._async_save()
            await self._async_apply(record, "after")
            self._take(old if how == ID else new, takes)
            if how == PLACES:
                await self._links.async_rename(pairs)
            return self._result(record, items)

    async def _async_parts(
        self, old: str, new: str, how: str, wanted: Mapping[str, str] | None
    ) -> list[Part]:
        """The other entities of the old device that something uses, and what replaces them."""
        await self._health.async_read_uses()
        found, taken = self._find_parts(old, new), set()
        for part in found:
            to = (wanted or {}).get(part.entity_id, part.to)
            part.to = to if any(o["entity_id"] == to for o in part.options) else ""
            if how == ID and (
                part.to in taken
                or self._health.state_of(part.entity_id) == OK
                or (self._entry(part.entity_id) is None and self.hass.states.get(part.entity_id))
            ):
                part.to = ""  # two cannot have one id
            taken.add(part.to)
        return found

    @callback
    def _find_parts(self, old: str, new: str) -> list[Part]:
        registry = er.async_get(self.hass)
        uses = self._health.uses
        mains = {
            e.entity_id
            for e in (*registry.entities.values(), *registry.deleted_entities.values())
            if e.entity_id.split(".", 1)[0] in GROUP_DOMAINS
        }
        mains |= {e for e in uses if e.split(".", 1)[0] in GROUP_DOMAINS}
        mains |= {s.entity_id for s in self.hass.states.async_all(GROUP_DOMAINS)}
        mains |= {r["old"] for r in self._records.values() if "old" in r}
        return find(self.hass, old, new, uses, mains)

    @callback
    def rest(self) -> list[dict[str, Any]]:
        """Replaced lights and switches, if something still uses other entities of the old one."""
        found = {}
        for record in self._records.values():
            if record.get("how") != PLACES:
                continue
            old, new = record["old"], record["new"]
            if old in self._health.uses:
                continue  # the list has it as one that is gone
            left = record.get("left", ())
            parts = [
                p
                for p in self._find_parts(old, new)
                if p.entity_id not in left
                and not self._health.kept(p.entity_id)
                and self._health.state_of(p.entity_id) != OK
            ]
            found[old] = {
                "old": old,
                "new": new,
                "name": entity_name(self.hass, new),
                "parts": [p.entity_id for p in parts],
            }
        return [x for x in found.values() if x["parts"]]

    async def _async_changes(
        self, pairs: Mapping[str, str], how: str
    ) -> tuple[list[dict[str, Any]], list[Usage]]:
        """The groups and the other places."""
        ids = dict(pairs) if how == PLACES else {b: a for a, b in pairs.items()}
        groups = self._members(ids)
        kinds: dict[tuple[str, str], dict[str, str]] = {}
        for a, b in ids.items():
            kind = a.split(".", 1)[0], b.split(".", 1)[0]
            kinds.setdefault(kind, {})[a] = b
        every = []
        for some in kinds.values():
            entities = make_entities(self.hass, some)
            if how == ID:
                readable = make_entities(self.hass, {b: b for b in some.values()})
                entities = with_(
                    entities,
                    registry_ids={**readable.registry_ids, **entities.registry_ids},
                    devices={**readable.devices, **entities.devices},
                )
            hardware = {
                b: device
                for a, b in some.items()
                if (device := device_of(self.hass, b if how == PLACES else a))
            }
            every.append(with_(entities, hardware=hardware))
        return groups, await self._async_all_usages(every, groups)

    async def _async_all_usages(
        self, every: Iterable[Entities], groups: Collection[Mapping[str, Any]]
    ) -> list[Usage]:
        """The places for entities of more than one domain, each place one time."""
        found: dict[str, Usage] = {}
        for entities in every:
            for usage in await self._async_usages(entities, groups):
                first = found.get(usage.id)
                found[usage.id] = _both(first, usage, entities) if first else usage
        return list(found.values())

    @callback
    def _check(self, old: str, new: str) -> None:
        if old == new:
            raise HelperError(ERR_INVALID, "Select a different light or switch")
        for entity_id in (old, new):
            if entity_id.split(".", 1)[0] not in GROUP_DOMAINS:
                raise HelperError(ERR_INVALID, f"{entity_id} is not a light or a switch")
        if self._health.state_of(new) == GONE:
            raise HelperError(ERR_NOT_FOUND, f"{new} does not exist")
        if old.startswith("light.") and new.startswith("switch."):
            raise HelperError(ERR_INVALID, "Show the switch as a light first")

    @callback
    def _why_no_id(self, old: str, new: str) -> str | None:
        """Why the new one cannot get the old id."""
        if old.split(".", 1)[0] != new.split(".", 1)[0]:
            return "A light and a switch cannot have the same entity ID"
        if self._entry(new) is None:
            return f"Home Assistant cannot change the ID of {entity_name(self.hass, new)}"
        if self._health.state_of(old) == OK:
            return f"{entity_name(self.hass, old)} still works with this ID"
        if self._entry(old) is None and self.hass.states.get(old):
            return f"Home Assistant cannot change the ID of {entity_name(self.hass, old)}"
        return None

    @callback
    def _free_id(self, entity_id: str) -> str:
        wanted, number = f"{entity_id}_old", 1
        registry = er.async_get(self.hass)
        while wanted in registry.entities or self.hass.states.get(wanted):
            number += 1
            wanted = f"{entity_id}_old_{number}"
        return wanted

    @callback
    def _native(self, old: str) -> list[dict[str, Any]]:
        """The groups of other systems: only their own app can change the members."""
        return [
            {"id": g.id, "name": g.name, "source": g.source}
            for g in self._groups()
            if g.source not in (SOURCE_HELPER, SOURCE_OWN, "yaml")
            and any(m.entity_id == old for m in g.members)
        ]

    # ---- what the new one takes over ----

    @callback
    def _takes(self, old: str, new: str) -> dict[str, dict[str, Any]]:
        """Area, name, and labels: only what the old one has, and what is different."""
        a, b = self._health.lamp(old), self._health.lamp(new)
        if (entry := self._entry(new)) is None:
            return {}
        registry = er.async_get(self.hass)
        before = self._entry(old) or max(
            (e for e in registry.deleted_entities.values() if e.entity_id == old),
            key=lambda e: e.modified_at,
            default=None,
        )
        found: dict[str, dict[str, Any]] = {}
        if a.area_id and not b.area_id:
            found[AREA] = {"from": None, "to": a.area_id}
        if a.name and a.name != b.name:
            found[NAME] = {"from": b.name, "to": a.name}
        if before:
            extra = {
                "labels": sorted(set(before.labels) - set(entry.labels)),
                "icon": before.icon if before.icon != entry.icon else None,
                "aliases": [
                    x for x in before.aliases if isinstance(x, str) and x not in entry.aliases
                ],
            }
            if any(extra.values()):
                found[LABELS] = extra
        return found

    @callback
    def _take(self, entity_id: str, takes: Mapping[str, Mapping[str, Any]]) -> None:
        registry = er.async_get(self.hass)
        if (entry := registry.async_get(entity_id)) is None:
            return
        if NAME in takes:
            registry.async_update_entity(entity_id, name=takes[NAME]["to"])
        if extra := takes.get(LABELS):
            registry.async_update_entity(
                entity_id,
                labels={*entry.labels, *extra["labels"]},
                icon=extra["icon"] or entry.icon,
                aliases=[*entry.aliases, *extra["aliases"]],
            )
        if AREA in takes:
            self._set_area(entry, takes[AREA]["to"])

    @callback
    def _set_area(self, entry: er.RegistryEntry, area: str | None) -> None:
        """As the page Set areas does it: the device, if there is one."""
        if entry.device_id and dr.async_get(self.hass).async_get(entry.device_id):
            dr.async_get(self.hass).async_update_device(entry.device_id, area_id=area)
        else:
            er.async_get(self.hass).async_update_entity(entry.entity_id, area_id=area)

    # ---- swap ----

    async def async_swap_preview(self, one: str, two: str) -> dict[str, Any]:
        """What the swap does. It changes nothing."""
        pairs, alone = self._pairs(one, two)
        groups, items = await self._async_readable([e for p in pairs for e in p])
        return {
            "old": self._about(one),
            "new": self._about(two),
            "pairs": [{"one": self._about(a), "two": self._about(b)} for a, b in pairs],
            "alone": [self._about(e) for e in alone],
            "groups": groups,
            "native": [
                g
                for g in {n["id"]: n for p in pairs for e in p for n in self._native(e)}.values()
                # a native group with the two has the same members afterwards
                if not self._has_both(g["id"], pairs)
            ],
            "items": [asdict(i) for i in items],
            "names": self._names(items),
        }

    async def async_swap(self, one: str, two: str) -> dict[str, Any]:
        """Swap. Returns what the panel must save."""
        async with self._lock:
            pairs, _ = self._pairs(one, two)
            groups, items = await self._async_readable([e for p in pairs for e in p])
            wanted = self._new_ids({a: b for p in pairs for a, b in (p, p[::-1])})
            title = f"{entity_name(self.hass, one)}, {entity_name(self.hass, two)}"
            changed = [e for p in pairs for e in p]
            record = self._record(SWAP, title, groups, items, changed, wanted)
            look = {}
            for pair in pairs:
                a, b = (self._look(e) for e in pair)
                look |= {a["id"]: {**b, "id": a["id"]}, b["id"]: {**a, "id": b["id"]}}
            devices = [d for e in (one, two) if (d := self._device(e))]
            await self._async_save()
            await self._async_apply(record, "after")
            self._set_look(look.values())
            if len({d.id for d in devices}) == 2:
                a, b = devices
                registry = dr.async_get(self.hass)
                for device, other in ((a, b), (b, a)):
                    registry.async_update_device(
                        device.id, name_by_user=device_name(other), area_id=other.area_id
                    )
            return self._result(record, items)

    async def _async_readable(self, both: list[str]) -> tuple[list[dict[str, Any]], list[Usage]]:
        """The ids stay in each place. Only steps that name the hardware get the id."""
        every = []
        groups: dict[str, dict[str, Any]] = {}
        for domain in dict.fromkeys(e.split(".", 1)[0] for e in both):
            same = {e: e for e in both if e.startswith(f"{domain}.")}
            named = make_entities(self.hass, same)
            every.append(with_(named, ids={}))
            groups |= {g["id"]: g for g in self._members(same)}
        changed = list(groups.values())
        return changed, await self._async_all_usages(every, changed)

    @callback
    def _pairs(self, one: str, two: str) -> tuple[list[tuple[str, str]], list[str]]:
        """The entities that change places, and the ones of the two devices that cannot."""
        self._check(one, two)
        a, b = self._entry(one), self._entry(two)
        if a is None or b is None:
            raise HelperError(ERR_INVALID, "Home Assistant cannot change one of the two IDs")
        if a.domain != b.domain:
            raise HelperError(ERR_INVALID, "Select two lights or two switches")
        pairs = [(one, two)]
        if not a.device_id or not b.device_id or a.device_id == b.device_id:
            return pairs, []
        registry = er.async_get(self.hass)

        def rest(device_id: str) -> dict[tuple[Any, ...], list[str]]:
            found: dict[tuple[Any, ...], list[str]] = {}
            for e in er.async_entries_for_device(registry, device_id, True):
                if e.entity_id not in (one, two):
                    key = (e.domain, e.platform, e.original_name, e.translation_key)
                    found.setdefault((*key, e.original_device_class), []).append(e.entity_id)
            return found

        of_a, of_b = rest(a.device_id), rest(b.device_id)
        alone = []
        for key in dict.fromkeys([*of_a, *of_b]):
            x, y = of_a.get(key, []), of_b.get(key, [])
            if len(x) == len(y) == 1:
                pairs.append((x[0], y[0]))
            else:
                alone += [e for e in (*x, *y) if e.split(".", 1)[0] in GROUP_DOMAINS]
        return pairs, sorted(alone)

    @callback
    def _has_both(self, group_id: str, pairs: list[tuple[str, str]]) -> bool:
        members = {m.entity_id for g in self._groups() if g.id == group_id for m in g.members}
        return all((a in members) == (b in members) for a, b in pairs)

    # ---- readable ids ----

    async def async_readable_preview(self) -> dict[str, Any]:
        """Where internal ids become entity ids. Nothing works in a different way then."""
        groups, items = await self._async_all_readable()
        return {
            "groups": groups,
            "items": [asdict(i) for i in items],
            "names": self._names(items),
        }

    async def async_readable(self, skip: Collection[str]) -> dict[str, Any]:
        """Write entity ids. Returns what the panel must save."""
        async with self._lock:
            groups, items = await self._async_all_readable()
            groups = [g for g in groups if g["id"] not in skip]
            items = [i for i in items if i.id not in skip]
            record = self._record(READABLE, "", groups, items, [], {})
            await self._async_save()
            await self._async_apply(record, "after")
            return self._result(record, items)

    async def _async_all_readable(self) -> tuple[list[dict[str, Any]], list[Usage]]:
        await self._health.async_lights()
        groups, items = await self._async_readable(sorted(self._health.internal))
        return groups, [i for i in items if i.change]

    # ---- remove ----

    async def async_remove_preview(self, entity_ids: list[str]) -> dict[str, Any]:
        """What goes, and what the user must do."""
        groups, scenes, left = await self._async_remove_changes(entity_ids)
        return {
            "entities": [
                {
                    **self._about(e),
                    "state": self._health.state_of(e),
                    "deletes": self._deletes(e),
                }
                for e in entity_ids
            ],
            "groups": groups,
            "items": [asdict(i) for i in scenes],
            "left": left,
            "names": self._names(scenes),
        }

    async def async_remove(self, entity_ids: list[str]) -> dict[str, Any]:
        """Remove them. Returns the scenes that the panel must save."""
        async with self._lock:
            groups, scenes, _ = await self._async_remove_changes(entity_ids)
            title = ", ".join(entity_name(self.hass, e) for e in entity_ids)
            record = self._record(REMOVE, title, groups, scenes, [], {})
            record["deleted"] = [e for e in entity_ids if self._deletes(e)]
            await self._async_save()
            await self._async_apply(record, "after")
            registry = er.async_get(self.hass)
            for entity_id in record["deleted"]:
                registry.async_remove(entity_id)
            return self._result(record, scenes)

    @callback
    def _deletes(self, entity_id: str) -> bool:
        """Home Assistant can delete it, and its integration does not make it again."""
        return self._health.state_of(entity_id) == ORPHAN

    async def _async_remove_changes(
        self, entity_ids: list[str]
    ) -> tuple[list[dict[str, Any]], list[Usage], list[dict[str, Any]]]:
        gone = set(entity_ids)
        for entity_id in entity_ids:
            if self._health.state_of(entity_id) == OK:
                name = entity_name(self.hass, entity_id)
                raise HelperError(ERR_INVALID, f"{name} is available again")
        groups = []
        left: list[dict[str, Any]] = []
        for group in self._members({e: "" for e in entity_ids}):
            after = [m for m in group["after"] if m]
            if after:
                groups.append({**group, "after": after})
            else:
                # a group needs a member
                left.append({"kind": "group", "key": group["id"], "name": group["name"]})
        scenes = []
        files = await self.hass.async_add_executor_job(read_files, self.hass)
        for key, config in files["scene"].items():
            if not gone & (config.get("entities") or {}).keys():
                continue
            name, url = str(config.get("name") or key), f"/config/scene/edit/{key}"
            if after := _without(config, gone):
                both = {"before": plain(config), "after": plain(after)}
                scenes.append(Usage("scene", key, name, url, change=True, **both))
            else:
                left.append({"kind": "scene", "key": key, "name": name, "url": url})
        done = {("group", g["id"]) for g in groups} | {("scene", s.key) for s in scenes}
        done |= {(x["kind"], x["key"]) for x in left}
        rows = await self._health.async_lights()
        for use in (u for row in rows if row["entity_id"] in gone for u in row["uses"]):
            if (place := (use["kind"], use["key"])) not in done:
                done.add(place)
                left.append(use)
        return groups, scenes, left

    # ---- and back ----

    async def async_revert_preview(self, key: str) -> dict[str, Any]:
        """What the way back does."""
        record = self._find(key)
        return {
            "kind": record["kind"],
            "title": record["title"],
            "groups": [{**g, "before": g["after"], "after": g["before"]} for g in record["groups"]],
            "items": self._back(record),
            "deleted": record.get("deleted", []),
            "names": {},
        }

    async def async_revert(self, key: str) -> dict[str, Any]:
        """Undo. Returns what the panel must save."""
        async with self._lock:
            record = self._find(key)
            await self._async_apply(record, "before")
            self._set_look(record["look"])
            registry = dr.async_get(self.hass)
            for device in record["devices"]:
                if registry.async_get(device["id"]):
                    registry.async_update_device(
                        device["id"], name_by_user=device["name"], area_id=device["area"]
                    )
            if record.get("how") == PLACES:
                pairs = record.get("pairs") or {record["old"]: record["new"]}
                await self._links.async_rename({b: a for a, b in pairs.items()})
            return {"record": key, "items": self._back(record)}

    async def async_forget(self, key: str) -> None:
        """The way back is complete."""
        if self._records.pop(key, None):
            await self._async_save()

    @staticmethod
    def _back(record: Mapping[str, Any]) -> list[dict[str, Any]]:
        return [{**i, "before": i["after"], "after": i["before"]} for i in record["items"]]

    async def async_remote(self, key: str, subentry_id: str, *, back: bool) -> None:
        """Change the binding of a BILRESA remote."""
        item = self._item(key, "bilresa", subentry_id)
        new = item["before" if back else "after"]
        for entry, subentry in bindings(self.hass):
            if subentry.subentry_id == subentry_id:
                data = {**subentry.data, **new}
                self.hass.config_entries.async_update_subentry(entry, subentry, data=data)
                return
        raise HelperError(ERR_NOT_FOUND, "This binding does not exist any more")

    async def async_tiles(self, key: str, screen: str, user_id: str, *, back: bool) -> None:
        """Change the tiles of a Tessera screen, as this administrator."""
        item = self._item(key, KIND_TESSERA, screen)
        before, after = item["before"], item["after"]
        if back:
            before, after = after, before
        await self._save_screen(user_id, screen, [before], after)

    # ---- parts ----

    @callback
    def _find(self, key: str) -> dict[str, Any]:
        if key not in self._records:
            raise HelperError(ERR_NOT_FOUND, "Group Manager cannot undo this any more")
        return self._records[key]

    @callback
    def _item(self, key: str, kind: str, place: str) -> dict[str, Any]:
        for item in self._find(key)["items"]:
            if (item["kind"], item["key"]) == (kind, place):
                return item
        raise HelperError(ERR_NOT_FOUND, "This place changed a moment ago. Try again.")

    @callback
    def _record(  # noqa: PLR0917 - each part of the record
        self,
        kind: str,
        title: str,
        groups: list[dict[str, Any]],
        items: Iterable[Usage],
        entity_ids: Iterable[str],
        wanted: dict[str, str],
    ) -> dict[str, Any]:
        """What the way back needs: everything as it is now."""
        key = uuid4().hex
        registry = er.async_get(self.hass)
        entries = [e for i in entity_ids if (e := registry.async_get(i))]
        devices = {d.id: d for e in entries if (d := self._device(e.entity_id))}
        record = {
            "key": key,
            "kind": kind,
            "title": title,
            "groups": groups,
            "items": [asdict(i) for i in items if i.change],
            "ids": {"before": {e.id: e.entity_id for e in entries}, "after": wanted},
            "look": [self._look(e.entity_id) for e in entries],
            "devices": [
                {"id": d.id, "name": d.name_by_user, "area": d.area_id} for d in devices.values()
            ],
        }
        self._records[key] = record
        return record

    async def _async_apply(self, record: dict[str, Any], side: str) -> None:
        """The ids and the groups of this side of the change."""
        # without new ids, there is also nothing to change back
        if record["ids"]["after"]:
            ids = record["ids"][side]
            record["running"] = ids
            await self._async_save()
            await self._async_ids(ids)
        await self._async_groups(record["groups"], side)
        record["running"] = None
        await self._async_save()

    def _result(self, record: Mapping[str, Any], items: Iterable[Usage]) -> dict[str, Any]:
        return {"record": record["key"], "items": [asdict(i) for i in items]}

    async def _async_usages(
        self, entities: Entities, groups: Iterable[Mapping[str, Any]]
    ) -> list[Usage]:
        """The places, without the groups that change already."""
        mine = {g["entry_id"] for g in groups}
        found = await async_usages(self.hass, entities, self._screens())
        return [u for u in found if not (u.kind == "group" and u.key in mine)]

    @callback
    def _names(self, items: Iterable[Usage]) -> dict[str, str]:
        return registry_names(self.hass, [[i.before, i.after] for i in items])

    @callback
    def _entry(self, entity_id: str) -> er.RegistryEntry | None:
        return er.async_get(self.hass).async_get(entity_id)

    @callback
    def _device(self, entity_id: str) -> dr.DeviceEntry | None:
        entry = self._entry(entity_id)
        return (
            dr.async_get(self.hass).async_get(entry.device_id)
            if entry and entry.device_id
            else None
        )

    @callback
    def _about(self, entity_id: str) -> dict[str, Any]:
        lamp, device = self._health.lamp(entity_id), self._device(entity_id)
        return {
            "entity_id": entity_id,
            "name": lamp.name or entity_id,
            "area_id": lamp.area_id,
            "device": device_name(device) if device else None,
            "only": bool(
                device and device_entities(self.hass, device.id, GROUP_DOMAINS) == [entity_id]
            ),
        }

    # ---- groups ----

    @callback
    def _all_members(self) -> list[dict[str, Any]]:
        """The members of each Group helper and own group, also the ones that are gone."""
        registry = er.async_get(self.hass)
        found = []
        for entry in self.hass.config_entries.async_entries():
            if entry.domain == "group" and entry.options.get("group_type") in GROUP_DOMAINS:
                found.append((SOURCE_HELPER, entry.entry_id, entry.title, entry.options))
            elif entry.domain == DOMAIN:
                found += [(SOURCE_OWN, k, s.title, s.data) for k, s in entry.subentries.items()]
        return [
            {
                "id": f"{source}:{key}",
                "source": source,
                "entry_id": key,
                "name": name,
                "members": [
                    er.async_resolve_entity_id(registry, m) or m for m in data.get("entities", [])
                ],
                "stored": list(data.get("entities", [])),
                "domain": data.get("group_type") if source == SOURCE_HELPER else None,
            }
            for source, key, name, data in found
        ]

    @callback
    def _members(self, ids: Mapping[str, str]) -> list[dict[str, Any]]:
        """The groups that change: with the new members, each only one time."""
        found = []
        for group in self._all_members():
            after = list(dict.fromkeys(ids.get(m, m) for m in group["members"]))
            wrong = group["domain"] and any(
                a and a.split(".", 1)[0] != group["domain"] for a in after
            )
            if after != group["stored"] and ids.keys() & set(group["members"]) and not wrong:
                found.append(
                    {k: group[k] for k in ("id", "source", "entry_id", "name")}
                    | {"before": group["members"], "after": after}
                )
        return found

    async def _async_groups(self, groups: Iterable[Mapping[str, Any]], side: str) -> None:
        for group in groups:
            members = list(group[side])
            if group["source"] == SOURCE_OWN:
                self._own.async_set_members(group["entry_id"], members)
                continue
            entry = self.hass.config_entries.async_get_entry(group["entry_id"])
            if entry is None:
                continue
            options = {**entry.options, "entities": members}
            self.hass.config_entries.async_update_entry(entry, options=options)
            await self.hass.config_entries.async_reload(entry.entry_id)
            if entry.options.get("hide_members"):
                registry = er.async_get(self.hass)
                for member in members:
                    if (e := registry.async_get(member)) and e.hidden_by is None:
                        registry.async_update_entity(
                            member, hidden_by=er.RegistryEntryHider.INTEGRATION
                        )

    # ---- entity ids ----

    @callback
    def _new_ids(self, ids: Mapping[str, str]) -> dict[str, str]:
        """By registry id, which does not change."""
        return {e.id: new for old, new in ids.items() if (e := self._entry(old))}

    async def _async_ids(self, wanted: Mapping[str, str]) -> None:
        """Give these entities their ids. It can start again after a stop in the middle."""
        registry = er.async_get(self.hass)
        todo = {
            key: new
            for key, new in wanted.items()
            if (e := registry.entities.get_entry(key)) and e.entity_id != new
        }
        with self._own.keep_members():
            # first the ones whose id another one gets
            taken = set(todo.values())
            for key in todo:
                entity_id = registry.entities.get_entry(key).entity_id
                if entity_id in taken:
                    domain = entity_id.split(".", 1)[0]
                    await self._async_rename(entity_id, f"{domain}.group_manager_{key[:12]}")
            for key, new in todo.items():
                await self._async_rename(registry.entities.get_entry(key).entity_id, new)

    async def _async_rename(self, old: str, new: str) -> None:
        if old == new:
            return
        registry = er.async_get(self.hass)
        try:
            async with asyncio.timeout(_RENAME_TIMEOUT):
                while (state := self.hass.states.get(new)) and not state.attributes.get(
                    ATTR_RESTORED
                ):
                    await asyncio.sleep(0.05)  # its entity is still on its way to another id
        except TimeoutError as err:
            raise HelperError(ERR_FLOW, f"Something else has the ID {new}") from err
        if state and new not in registry.entities:
            self.hass.states.async_remove(new)
        try:
            registry.async_update_entity(old, new_entity_id=new)
        except ValueError as err:
            raise HelperError(ERR_FLOW, f"Could not change the ID {old}: {err}") from err
        with contextlib.suppress(TimeoutError):
            async with asyncio.timeout(_RENAME_TIMEOUT):
                while self.hass.states.get(old):
                    await asyncio.sleep(0.05)

    # ---- how an entity looks ----

    @callback
    def _look(self, entity_id: str) -> dict[str, Any]:
        entry = self._entry(entity_id)
        return {
            "id": entry.id,
            "name": entry.name,
            "icon": entry.icon,
            "area": entry.area_id,
            "labels": sorted(entry.labels),
            "aliases": [a for a in entry.aliases if isinstance(a, str)],
        }

    @callback
    def _set_look(self, looks: Iterable[Mapping[str, Any]]) -> None:
        registry = er.async_get(self.hass)
        for look in looks:
            if (entry := registry.entities.get_entry(look["id"])) is None:
                continue
            others = [a for a in entry.aliases if not isinstance(a, str)]
            registry.async_update_entity(
                entry.entity_id,
                name=look["name"],
                icon=look["icon"],
                labels=set(look["labels"]),
                aliases=[*others, *look["aliases"]],
            )
            with contextlib.suppress(ValueError):  # refused for an entity with no own name
                registry.async_update_entity(entry.entity_id, area_id=look["area"])


def _both(first: Usage, second: Usage, entities: Entities) -> Usage:
    """One place with entities of two domains, for example a plug and its power sensor."""
    if first.change and second.change and second.kind == KIND_TESSERA:
        second.after = plain(replace_on_tiles(first.after, entities.ids).layout)
    elif first.change and second.change:
        second.after = plain(replace(first.after, entities).config)
    elif first.change:
        second.change, second.after = True, first.after
    if first.change:
        second.before = first.before
    second.manual = second.manual or first.manual
    second.notes = sorted({*first.notes, *second.notes})
    return second


def _without(scene: Mapping[str, Any], gone: Collection[str]) -> dict[str, Any] | None:
    """The scene without these entities; None if nothing is left in it."""
    after = deepcopy(dict(scene))
    for part in ("entities", "metadata"):
        if isinstance(after.get(part), dict):
            after[part] = {k: v for k, v in after[part].items() if k not in gone}
    return after if after["entities"] else None
