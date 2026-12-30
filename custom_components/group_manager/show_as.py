"""Show a switch as a light, and use the light in its place.

Home Assistant's own helper (switch_as_x, "Show as" in the settings of a switch)
makes the light and hides the switch, which continues to work. So a change that
stops in the middle breaks nothing, and async_start can run again: it uses the
lights that are there, and finds what still uses the switches.

The panel saves automations, scripts, scenes and dashboards through the editor of
Home Assistant, one by one. The order is: async_preview (changes nothing),
async_start, the panel saves, async_finish. The way back has the same steps, from a
record with the configurations from before.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Collection, Iterable, Mapping
import contextlib
from dataclasses import asdict
import logging
from typing import Any
from uuid import uuid4

from homeassistant.config_entries import SOURCE_USER, ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.storage import Store

from .const import DOMAIN
from .group_usage import SaveScreen
from .helpers_flow import (
    ERR_FLOW,
    ERR_INVALID,
    ERR_NOT_FOUND,
    HelperError,
    async_create,
    async_delete,
)
from .model import Control, Group, entity_name
from .screens import KIND_TESSERA, Screen
from .usages import (
    GROUP_DOMAIN,
    SWITCH_AS_X_DOMAIN,
    Usage,
    async_usages,
    bindings,
    make_entities,
    registry_names,
    remote_data,
)

_LOGGER = logging.getLogger(__name__)

_STORAGE_VERSION = 1
DISMISSED_PREFIX = "show_as:"


class ShowAs:
    """Changes switches to lights, and back."""

    def __init__(
        self,
        hass: HomeAssistant,
        screens: Callable[[], Collection[Screen]],
        save_screen: SaveScreen,
    ) -> None:
        """screens: the Tessera screens that are known."""
        self.hass = hass
        self._save_screen = save_screen
        self._screens = screens
        self._store: Store[dict[str, Any]] = Store(hass, _STORAGE_VERSION, f"{DOMAIN}.show_as")
        # by id: {lights: {switch: light}, groups: [...], items: {id: {before, after}}}
        self._records: dict[str, dict[str, Any]] = {}
        self._lock = asyncio.Lock()

    async def async_load(self) -> None:
        """Read the records."""
        self._records = (await self._store.async_load() or {}).get("records", {})

    async def _async_save(self) -> None:
        # a first light that failed leaves an empty one
        self._records = {key: r for key, r in self._records.items() if r["lights"]}
        await self._store.async_save({"records": self._records})

    # ---- for the start page ----

    @callback
    def snapshot(
        self, controls: Iterable[Control], groups: Iterable[Group], dismissed: set[str]
    ) -> dict[str, Any]:
        """The switches that can be lights, and the ones that are."""
        shown = shown_as(self.hass)
        by_entity = {g.entity_id: g for g in groups if g.entity_id}
        registry = er.async_get(self.hass)
        found: dict[str, bool] = {}
        for control in controls:
            if control.warning:
                continue
            reached = _members(control.does, by_entity)
            with_lights = any(e.startswith("light.") for e in reached)
            for entity_id in reached:
                entry = registry.async_get(entity_id)
                if (
                    entity_id.startswith("switch.")
                    and entity_id not in shown
                    and not (entry and entry.entity_category)
                ):
                    found[entity_id] = found.get(entity_id, False) or with_lights
        return {
            "switches": [
                {
                    "entity_id": e,
                    "with_lights": found[e],
                    "dismissed": f"{DISMISSED_PREFIX}{e}" in dismissed,
                }
                for e in sorted(
                    found, key=lambda e: (not found[e], entity_name(self.hass, e).casefold(), e)
                )
            ],
            "lights": [
                {"switch": switch, "entity_id": light, "record": self._record_of(light)}
                for switch, (_, light) in sorted(shown.items())
                if light and light.startswith("light.")
            ],
        }

    @callback
    def _record_of(self, light: str) -> str | None:
        return next(
            (key for key, r in self._records.items() if light in r["lights"].values()), None
        )

    # ---- a switch to a light ----

    async def async_preview(self, switches: list[str], groups: list[str]) -> dict[str, Any]:
        """What the change does. It changes nothing."""
        switches, entries = self._selected(switches, groups)
        shown = shown_as(self.hass)
        ids = {s: self._light(shown, s) or _as_light(s) for s in switches}
        helpers = [e for e in map(self._group_entity, entries) if e]
        ids |= {e: _as_light(e) for e in helpers}
        items = await self._async_usages(ids, groups)
        return {
            "switches": [{"entity_id": s, "name": entity_name(self.hass, s)} for s in switches],
            "groups": self._groups_of(switches),
            "items": [asdict(i) for i in items],
            "names": self._names(items),
        }

    async def async_start(self, switches: list[str], groups: list[str]) -> dict[str, Any]:
        """Make the lights and the light groups. Returns what the panel must save."""
        async with self._lock:
            switches, entries = self._selected(switches, groups)
            key, record = self._open_record(switches)
            for switch in switches:
                light = self._light(shown_as(self.hass), switch)
                record["lights"][switch] = light or await self._async_show(switch)
                self._records[key] = record
                await self._async_save()
            for entry in entries:
                await self._async_light_group(entry, record)
            ids = _ids(record)
            items = await self._async_usages(ids, _group_entries(record))
            record["items"] |= {
                i.id: {"before": i.before, "after": i.after} for i in items if i.before is not None
            }
            await self._async_save()
            return {
                "record": key,
                "lights": dict(record["lights"]),
                "items": [asdict(i) for i in items],
            }

    async def async_finish(self, key: str) -> dict[str, Any]:
        """Delete the switch groups that nothing uses now. Returns what still uses the switches."""
        async with self._lock:
            record = self._record(key)
            kept = []
            for group in record["groups"]:
                if group["deleted"]:
                    continue
                ids = {group["entity_id"]: group["light"]}
                if _using(await self._async_usages(ids, _group_entries(record))):
                    kept.append(group["name"])
                    continue
                await async_delete(self.hass, group["entry_id"])
                group["deleted"] = True
                await self._async_save()
            # the group showed its members again when it went
            self._hide(record["lights"])
            left = _using(await self._async_usages(_ids(record), _group_entries(record)))
            return {"left": [_brief(i) for i in left], "kept_groups": kept}

    # ---- and back ----

    async def async_revert_preview(self, key: str) -> dict[str, Any]:
        """What the way back does. It changes nothing."""
        record = self._record(key)
        items = await self._async_usages(_back(_ids(record)), _group_entries(record))
        self._as_before(record, items)
        return {
            "switches": [
                {"entity_id": s, "name": entity_name(self.hass, light)}
                for s, light in record["lights"].items()
            ],
            "groups": [{"name": g["name"]} for g in record["groups"]],
            "items": [asdict(i) for i in items],
            "names": self._names(items),
        }

    async def async_revert(self, key: str) -> dict[str, Any]:
        """Make the switch groups again. Returns what the panel must save."""
        async with self._lock:
            record = self._record(key)
            for group in record["groups"]:
                if group["deleted"]:
                    await self._async_switch_group(group)
                    await self._async_save()
            items = await self._async_usages(_back(_ids(record)), _group_entries(record))
            self._as_before(record, items)
            return {"record": key, "items": [asdict(i) for i in items]}

    @staticmethod
    def _as_before(record: Mapping[str, Any], items: list[Usage]) -> None:
        """What nobody changed since then gets its configuration from before."""
        for item in items:
            saved = record["items"].get(item.id)
            if saved and item.before is not None and item.before == saved["after"]:
                item.after = saved["before"]

    @callback
    def _names(self, items: list[Usage]) -> dict[str, str]:
        return registry_names(self.hass, [[i.before, i.after] for i in items])

    async def async_revert_finish(self, key: str) -> dict[str, Any]:
        """Remove the lights, if nothing uses them now. Returns what still uses them."""
        async with self._lock:
            record = self._record(key)
            back = _back(_ids(record))
            if left := _using(await self._async_usages(back, _group_entries(record))):
                return {"left": [_brief(i) for i in left], "kept_groups": []}
            for group in record["groups"]:
                if self.hass.config_entries.async_get_entry(group["light_entry_id"]):
                    await async_delete(self.hass, group["light_entry_id"])
            shown = shown_as(self.hass)
            for switch in record["lights"]:
                if switch in shown:
                    await self.hass.config_entries.async_remove(shown[switch][0].entry_id)
            for group in record["groups"]:
                if group["options"]["hide_members"]:
                    self._hide(group["members"])
            del self._records[key]
            await self._async_save()
            return {"left": [], "kept_groups": []}

    async def async_remote(self, key: str, subentry_id: str, *, back: bool) -> None:
        """Change the binding of a BILRESA remote."""
        record = self._record(key)
        ids = _back(_ids(record)) if back else _ids(record)
        for entry, subentry in bindings(self.hass):
            if subentry.subentry_id == subentry_id:
                data = remote_data(subentry.data, make_entities(self.hass, ids))
                self.hass.config_entries.async_update_subentry(entry, subentry, data=data)
                return
        raise HelperError(ERR_NOT_FOUND, "This binding does not exist any more")

    async def async_tiles(self, key: str, screen: str, user_id: str, *, back: bool) -> None:
        """Change the tiles of a Tessera screen, as this administrator."""
        record = self._record(key)
        ids = _back(_ids(record)) if back else _ids(record)
        items = await self._async_usages(ids, _group_entries(record))
        if back:
            self._as_before(record, items)
        for item in items:
            if item.kind == KIND_TESSERA and item.key == screen and item.change:
                await self._save_screen(user_id, screen, [item.before], item.after)
                return
        raise HelperError(ERR_NOT_FOUND, "This screen changed a moment ago. Try again.")

    # ---- parts ----

    async def _async_usages(self, ids: Mapping[str, str], groups: Collection[str]) -> list[Usage]:
        return await async_usages(
            self.hass, make_entities(self.hass, ids), self._screens(), set(groups)
        )

    @callback
    def _record(self, key: str) -> dict[str, Any]:
        if key not in self._records:
            raise HelperError(ERR_NOT_FOUND, "Group Manager did not make this light")
        return self._records[key]

    @callback
    def _open_record(self, switches: list[str]) -> tuple[str, dict[str, Any]]:
        """The record that has one of these switches already, or a new one."""
        for key, record in self._records.items():
            if record["lights"].keys() & set(switches):
                return key, record
        key = uuid4().hex
        self._records[key] = {"lights": {}, "groups": [], "items": {}}
        return key, self._records[key]

    @callback
    def _selected(
        self, switches: list[str], groups: list[str]
    ) -> tuple[list[str], list[ConfigEntry]]:
        """These switches and the members of these groups; the config entries of the groups."""
        entries = []
        found = list(switches)
        for entry_id in groups:
            entry = self.hass.config_entries.async_get_entry(entry_id)
            if entry is None or not _is_switch_group(entry):
                raise HelperError(ERR_NOT_FOUND, f"No switch group {entry_id}")
            if self._nested(entry):
                raise HelperError(ERR_INVALID, f"{entry.title} contains another group")
            entries.append(entry)
            found += self._group_members(entry)
        for switch in found:
            if not switch.startswith("switch."):
                raise HelperError(ERR_INVALID, f"{switch} is not a switch")
            if self.hass.states.get(switch) is None:
                raise HelperError(ERR_NOT_FOUND, f"{switch} does not exist")
        return list(dict.fromkeys(found)), entries

    @callback
    def _group_members(self, entry: ConfigEntry) -> list[str]:
        registry = er.async_get(self.hass)
        members = entry.options.get("entities", [])
        return [e for m in members if (e := er.async_resolve_entity_id(registry, m))]

    @callback
    def _nested(self, entry: ConfigEntry) -> bool:
        return any(
            (state := self.hass.states.get(m)) and "entity_id" in state.attributes
            for m in self._group_members(entry)
        )

    @callback
    def _group_entity(self, entry: ConfigEntry) -> str | None:
        entries = er.async_entries_for_config_entry(er.async_get(self.hass), entry.entry_id)
        return entries[0].entity_id if entries else None

    @callback
    def _groups_of(self, switches: list[str]) -> list[dict[str, Any]]:
        """The switch groups that have one of these switches."""
        return [
            {
                "entry_id": entry.entry_id,
                "name": entry.title,
                "members": [entity_name(self.hass, m) for m in members],
                "nested": self._nested(entry),
            }
            for entry in self.hass.config_entries.async_entries(GROUP_DOMAIN)
            if _is_switch_group(entry)
            and set(members := self._group_members(entry)) & set(switches)
        ]

    @callback
    def _light(
        self, shown: Mapping[str, tuple[ConfigEntry, str | None]], switch: str
    ) -> str | None:
        """The light of a switch that is shown as one."""
        if switch not in shown:
            return None
        light = shown[switch][1]
        if light is None or not light.startswith("light."):
            raise HelperError(ERR_INVALID, f"{switch} is already shown as something else")
        return light

    async def _async_show(self, switch: str) -> str:
        """Home Assistant's "Show as: Light"; the entity id of the light."""
        flow = self.hass.config_entries.flow
        result = await flow.async_init(SWITCH_AS_X_DOMAIN, context={"source": SOURCE_USER})
        try:
            result = await flow.async_configure(
                result["flow_id"],
                {"entity_id": switch, "invert": False, "target_domain": "light"},
            )
        except Exception as err:
            flow.async_abort(result["flow_id"])
            raise HelperError(ERR_FLOW, f"Could not show {switch} as a light: {err}") from err
        if result["type"] is not FlowResultType.CREATE_ENTRY:
            raise HelperError(ERR_FLOW, f"Could not show {switch} as a light")
        light = self._light(shown_as(self.hass), switch)
        if light is None or self.hass.states.get(light) is None:
            # it failed to start: show the switch again
            await self.hass.config_entries.async_remove(result["result"].entry_id)
            raise HelperError(ERR_FLOW, f"Home Assistant could not start the light for {switch}")
        self._copy(switch, light)
        return self._rename(light, _as_light(switch))

    @callback
    def _rename(self, entity_id: str, wanted: str) -> str:
        """The id that the preview showed, if it is free. Returns the id that it has now."""
        registry = er.async_get(self.hass)
        if entity_id == wanted:
            return entity_id
        if registry.async_is_registered(wanted) or self.hass.states.get(wanted):
            return entity_id
        return registry.async_update_entity(entity_id, new_entity_id=wanted).entity_id

    @callback
    def _copy(self, old: str, new: str) -> None:
        """The settings that Home Assistant does not copy."""
        registry = er.async_get(self.hass)
        if (entry := registry.async_get(old)) and registry.async_get(new):
            registry.async_update_entity(
                new, labels=set(entry.labels), icon=entry.icon, aliases=entry.aliases
            )
            if entry.area_id:
                # refused for an entity with no name of its own: it is in the area of its device
                with contextlib.suppress(ValueError):
                    registry.async_update_entity(new, area_id=entry.area_id)

    @callback
    def _hide(self, switches: Iterable[str]) -> None:
        registry = er.async_get(self.hass)
        for switch in switches:
            entry = registry.async_get(switch)
            if entry and entry.hidden_by is None:
                registry.async_update_entity(switch, hidden_by=er.RegistryEntryHider.INTEGRATION)

    async def _async_light_group(self, entry: ConfigEntry, record: dict[str, Any]) -> None:
        """A light group with the name, options and members of a switch group."""
        if any(g["entry_id"] == entry.entry_id for g in record["groups"]):
            return
        members = self._group_members(entry)
        options = {k: bool(entry.options.get(k, False)) for k in ("hide_members", "all")}
        old = self._group_entity(entry)
        light_entry_id, light = await self._async_group(
            "light", entry.title, [record["lights"][m] for m in members], options
        )
        if old:
            self._copy(old, light)
            light = self._rename(light, _as_light(old))
        record["groups"].append(
            {
                "entry_id": entry.entry_id,
                "name": entry.title,
                "entity_id": old,
                "members": members,
                "options": options,
                "light_entry_id": light_entry_id,
                "light": light,
                "deleted": False,
            }
        )
        await self._async_save()

    async def _async_switch_group(self, group: dict[str, Any]) -> None:
        """The switch group from before, with its entity id."""
        group["entry_id"], entity_id = await self._async_group(
            "switch", group["name"], group["members"], group["options"]
        )
        group["deleted"] = False
        self._copy(group["light"], entity_id)
        # another one, if something else has the old id now
        group["entity_id"] = self._rename(entity_id, group["entity_id"])

    async def _async_group(
        self, domain: str, name: str, members: list[str], options: Mapping[str, bool]
    ) -> tuple[str, str]:
        entry_id = await async_create(
            self.hass,
            domain=domain,
            name=name,
            entities=members,
            hide_members=options["hide_members"],
            all_on=options["all"],
        )
        entry = self.hass.config_entries.async_get_entry(entry_id)
        if entry is None or (entity_id := self._group_entity(entry)) is None:
            raise HelperError(ERR_FLOW, f"Home Assistant made no group {name}")
        return entry_id, entity_id


@callback
def shown_as(hass: HomeAssistant) -> dict[str, tuple[ConfigEntry, str | None]]:
    """The switches that are shown as something else: the helper, and its entity."""
    registry = er.async_get(hass)
    found: dict[str, tuple[ConfigEntry, str | None]] = {}
    for entry in hass.config_entries.async_entries(SWITCH_AS_X_DOMAIN):
        switch = er.async_resolve_entity_id(registry, entry.options.get("entity_id", ""))
        entities = er.async_entries_for_config_entry(registry, entry.entry_id)
        if switch:
            found[switch] = (entry, entities[0].entity_id if entities else None)
    return found


def _members(entity_ids: Iterable[str], groups: Mapping[str, Group]) -> set[str]:
    """The entities, with the members in place of a group, also of groups in groups."""
    found: set[str] = set()
    seen: set[str] = set()
    todo = list(entity_ids)
    while todo:
        if (entity_id := todo.pop()) in seen:
            continue
        seen.add(entity_id)
        if entity_id in groups:
            todo += [m.entity_id for m in groups[entity_id].members]
        else:
            found.add(entity_id)
    return found


def _is_switch_group(entry: ConfigEntry) -> bool:
    return entry.domain == GROUP_DOMAIN and entry.options.get("group_type") == "switch"


def _as_light(entity_id: str) -> str:
    """The id that the light gets, if it is free."""
    return f"light.{entity_id.split('.', 1)[1]}"


def _ids(record: Mapping[str, Any]) -> dict[str, str]:
    groups = {g["entity_id"]: g["light"] for g in record["groups"] if g["entity_id"]}
    return {**record["lights"], **groups}


def _back(ids: Mapping[str, str]) -> dict[str, str]:
    return {new: old for old, new in ids.items()}


def _group_entries(record: Mapping[str, Any]) -> set[str]:
    """The groups that have the entities on purpose."""
    return {g[key] for g in record["groups"] for key in ("entry_id", "light_entry_id")}


def _using(items: list[Usage]) -> list[Usage]:
    return [i for i in items if i.names_old]


def _brief(item: Usage) -> dict[str, Any]:
    """Without the configurations."""
    data = asdict(item)
    del data["before"], data["after"]
    return data
