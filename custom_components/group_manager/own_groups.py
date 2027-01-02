"""Group Manager's own groups: a light for lights, switches and native groups together.

A Group helper cannot contain a switch, and shows a native group as one light. An own
group can contain both, and its light lists each lamp. It is a config subentry of Group
Manager, and light.py has its entity.

A layout says how to switch a group: one command for each native group that has all its
lights in it, and one for each light or switch that is left.

A Group helper becomes an own group, and back, with the same entry in the entity
registry. So its entity ID, area, labels and voice settings stay, and nothing that uses
the group must change.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Iterable, Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass
import logging
from types import MappingProxyType
from typing import TYPE_CHECKING, Any

from homeassistant.config_entries import ConfigEntry, ConfigSubentry
from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import CALLBACK_TYPE, Event, HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.util import slugify

from .const import (
    DOMAIN,
    GROUP_DOMAINS,
    MECHANISM_NATIVE,
    MECHANISM_PER_MEMBER,
    SOURCE_OWN,
)
from .helpers_flow import (
    ERR_FLOW,
    ERR_INVALID,
    ERR_NOT_FOUND,
    HelperError,
    async_create as async_create_helper,
    helper_entry,
    id_name,
)
from .model import Group, area_of, make_member
from .sources import WARNING_OTHER_MEMBERS

if TYPE_CHECKING:
    from .light import OwnLight

_LOGGER = logging.getLogger(__name__)

SUBENTRY_TYPE = "group"
_HELPER_PLATFORM = "group"
_START_TIMEOUT = 10  # seconds for a new entity to start


@dataclass(frozen=True, slots=True)
class Layout:
    """How to switch a group."""

    shown: tuple[str, ...]  # the members, with a native group in place of its lights
    leaves: tuple[str, ...]  # each light and switch, also the ones in groups
    # what gets a command; with the lights in it, if it is a native group
    parts: tuple[tuple[str, tuple[str, ...]], ...]

    @callback
    def targets(self, hass: HomeAssistant) -> list[str]:
        """What gets a command now: the lights of a native group that is not available."""
        found: dict[str, None] = {}
        for entity_id, lights in self.parts:
            state = hass.states.get(entity_id)
            alone = lights and (state is None or state.state == STATE_UNAVAILABLE)
            found |= dict.fromkeys(lights if alone else (entity_id,))
        return list(found)


def make_layout(members: Iterable[str], groups: Mapping[str, Group]) -> Layout:
    """The layout of these members. groups: all groups by their entity."""
    lights = {key: tuple(m.entity_id for m in g.members) for key, g in groups.items()}
    native = {key for key, g in groups.items() if g.mechanism == MECHANISM_NATIVE}
    # these control only the lights that they show, so they can replace them
    whole = sorted(
        (
            key
            for key in native
            if len(lights[key]) > 1 and WARNING_OTHER_MEMBERS not in groups[key].warnings
        ),
        key=lambda key: (-len(lights[key]), key),
    )

    def with_native(ids: Iterable[str]) -> list[str]:
        ids = list(dict.fromkeys(ids))
        inside = {light for i in ids if i in native for light in lights[i]}
        rest = {i for i in ids if i not in groups} - inside
        home: dict[str, str] = {}
        for key in whole:
            if key not in ids and rest.issuperset(lights[key]):
                rest -= set(lights[key])
                home |= dict.fromkeys(lights[key], key)
        found = (i if i in groups or i in rest else home.get(i) for i in ids)
        return list(dict.fromkeys(i for i in found if i))

    shown = with_native(members)
    parts: list[tuple[str, tuple[str, ...]]] = []
    seen: set[str] = set()
    todo = list(shown)
    while todo:
        if (entity_id := todo.pop(0)) in seen:
            continue
        seen.add(entity_id)
        if entity_id in native:
            parts.append((entity_id, lights[entity_id]))
        elif lights.get(entity_id):
            todo = [*with_native(lights[entity_id]), *todo]
        else:
            parts.append((entity_id, ()))
    # a light in a native group needs no command of its own
    parts.sort(key=lambda part: -len(part[1]))
    covered: set[str] = set()
    needed = []
    for entity_id, inside in parts:
        if not covered.issuperset(inside or (entity_id,)):
            needed.append((entity_id, inside))
            covered.update(inside or (entity_id,))
    leaves = dict.fromkeys(e for entity_id, inside in needed for e in inside or (entity_id,))
    return Layout(tuple(shown), tuple(leaves), tuple(needed))


class OwnGroups:
    """Makes, changes and deletes the own groups. It is also their source (sources/)."""

    name = SOURCE_OWN

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry | None,
        groups: Callable[[], Iterable[Group]],
    ) -> None:
        """entry: Group Manager's own. groups: all groups, from all sources."""
        self.hass = hass
        self.entry = entry
        self._groups = groups
        self._layouts: dict[str, Layout] = {}
        self._lights: dict[str, OwnLight] = {}
        self._add: Callable[[str, OwnLight], None] | None = None
        self._lock = asyncio.Lock()
        self._keeps = False  # the members stay, also if another entity gets their id

    # ---- the source ----

    @property
    def _subentries(self) -> dict[str, ConfigSubentry]:
        if self.entry is None:
            return {}
        found = self.entry.subentries.items()
        return {key: s for key, s in found if s.subentry_type == SUBENTRY_TYPE}

    @callback
    def groups(self, hass: HomeAssistant) -> list[Group]:
        """The own groups."""
        registry = er.async_get(hass)
        found = []
        for key, subentry in self._subentries.items():
            entity_id = registry.async_get_entity_id("light", DOMAIN, key)
            entity = registry.async_get(entity_id) if entity_id else None
            layout = self._layouts.get(key)
            members = layout.shown if layout else subentry.data["entities"]
            found.append(
                Group(
                    id=f"{SOURCE_OWN}:{key}",
                    source=SOURCE_OWN,
                    name=(entity.name if entity else None) or subentry.title,
                    domain="light",
                    mechanism=MECHANISM_PER_MEMBER,
                    entity_id=entity_id,
                    area_id=area_of(hass, entity),
                    editable=True,
                    entry_id=key,
                    options={k: bool(subentry.data.get(k)) for k in ("hide_members", "all")},
                    members=[make_member(hass, m) for m in members],
                )
            )
        return found

    async def async_start(
        self, hass: HomeAssistant, notify: Callable[[], None]
    ) -> CALLBACK_TYPE | None:
        """Follow members that get another entity ID."""

        @callback
        def renamed(event: Event[er.EventEntityRegistryUpdatedData]) -> None:
            if self._keeps:
                return
            if event.data["action"] != "update" or not (old := event.data.get("old_entity_id")):
                return
            new = event.data["entity_id"]
            for subentry in self._subentries.values():
                if old in (members := subentry.data["entities"]):
                    self._save(subentry, entities=[new if m == old else m for m in members])

        return hass.bus.async_listen(er.EVENT_ENTITY_REGISTRY_UPDATED, renamed)

    # ---- the entities ----

    @callback
    def async_setup(self, add: Callable[[str, OwnLight], None]) -> None:
        """The light platform is ready. add: starts the entity of a group."""
        self._add = add
        self.async_update()
        for key, subentry in self._subentries.items():
            self._start(key, subentry)

    @callback
    def async_unload(self) -> None:
        """The light platform is gone."""
        self._add = None
        self._lights.clear()

    @callback
    def async_update(self) -> None:
        """The groups can be different: use the native groups that are there now."""
        subentries = self._subentries
        for key in self._lights.keys() - subentries.keys():
            # deleted in the settings of the integration
            self._forget(key)
        groups = {g.entity_id: g for g in self._groups() if g.entity_id} if subentries else {}
        self._layouts = {
            key: make_layout(s.data["entities"], groups) for key, s in subentries.items()
        }
        for key, light in self._lights.items():
            light.async_change(subentries[key], self._layouts[key])

    @callback
    def _start(self, key: str, subentry: ConfigSubentry, entity_id: str | None = None) -> OwnLight:
        from .light import OwnLight  # noqa: PLC0415 - light.py needs this module

        if self._add is None:
            raise HelperError(ERR_FLOW, "Group Manager is not ready. Try again.")
        light = OwnLight(subentry, self._layouts[key], entity_id)
        self._lights[key] = light
        self._add(key, light)
        return light

    @callback
    def _forget(self, key: str) -> None:
        light = self._lights.pop(key)
        self._layouts.pop(key, None)
        registry = er.async_get(self.hass)
        if light.entity_id and registry.async_get(light.entity_id):
            registry.async_remove(light.entity_id)
        self._show(light.hidden)

    # ---- make, change and delete ----

    def has(self, key: str) -> bool:
        """This is the id of an own group."""
        return key in self._subentries

    async def async_create(
        self, *, name: str, entities: list[str], hide_members: bool = False, all_on: bool = False
    ) -> str:
        """Make a group; its id."""
        name = self._checked(name, entities)
        async with self._lock:
            subentry = self._new(name, entities, hide_members, all_on)
            wanted = f"light.{slugify(id_name(name))}"
            try:
                await self._async_started(subentry, wanted)
            except HelperError:
                await self._async_remove(subentry.subentry_id)
                raise
            self._hide(subentry)
        return subentry.subentry_id

    async def async_update_group(
        self,
        key: str,
        *,
        name: str | None = None,
        entities: list[str],
        hide_members: bool = False,
        all_on: bool = False,
    ) -> None:
        """Change a group."""
        async with self._lock:
            subentry = self._subentry(key)
            registry = er.async_get(self.hass)
            entity_id = registry.async_get_entity_id("light", DOMAIN, key)
            entity = registry.async_get(entity_id) if entity_id else None
            given = entity.name if entity else None  # by the user, in the settings of the entity
            title = self._checked(name or subentry.title, entities, own=entity_id)
            if given and title in (given, subentry.title):
                title = subentry.title
            elif given:
                registry.async_update_entity(entity_id, name=None)
            self._show(subentry.data.get("hidden", []))
            self._save(
                subentry, title=title, entities=entities, hide_members=hide_members, all=all_on
            )
            self._hide(subentry)
            self.async_update()

    @contextmanager
    def keep_members(self) -> Iterator[None]:
        """Entities get each other's ids: a group has the same ids, and so the other entity."""
        self._keeps = True
        try:
            yield
        finally:
            self._keeps = False

    @callback
    def async_set_members(self, key: str, entities: list[str]) -> None:
        """Only other members, also ones that do not exist now (replacement.py)."""
        if (subentry := self._subentries.get(key)) is None:
            return
        self._show(subentry.data.get("hidden", []))
        self._save(subentry, entities=list(entities))
        self._hide(subentry)
        self.async_update()

    async def async_delete(self, key: str) -> None:
        """Delete a group."""
        async with self._lock:
            hidden = self._subentry(key).data.get("hidden", [])
            await self._async_remove(key)
            self._show(hidden)

    # ---- from a Group helper, and back ----

    async def async_from_helper(self, entry_id: str) -> str:
        """Change a light Group helper to an own group; its id. The entity stays the same."""
        entry = helper_entry(self.hass, entry_id)
        if entry.options["group_type"] != "light":
            raise HelperError(ERR_INVALID, f"{entry.title} is not a light group")
        registry = er.async_get(self.hass)
        entity = next(iter(er.async_entries_for_config_entry(registry, entry_id)), None)
        if entity is None or entity.disabled:
            raise HelperError(ERR_NOT_FOUND, f"{entry.title} has no entity that is enabled")
        members = [
            e for m in entry.options["entities"] if (e := er.async_resolve_entity_id(registry, m))
        ]
        members = [m for m in dict.fromkeys(members) if self._exists(m)]
        self._checked(entry.title, members, own=entity.entity_id)
        async with self._lock:
            if self._add is None or not await self.hass.config_entries.async_unload(entry_id):
                raise HelperError(ERR_FLOW, f"Home Assistant could not stop {entry.title}")
            hide = bool(entry.options.get("hide_members"))
            subentry = self._new(entry.title, members, hide, bool(entry.options.get("all")))
            key = subentry.subentry_id
            try:
                registry.async_update_entity_platform(
                    entity.entity_id,
                    DOMAIN,
                    new_config_entry_id=self.entry.entry_id,
                    new_config_subentry_id=key,
                    new_unique_id=key,
                )
                await self._async_started(subentry)
            except Exception as err:
                await self._async_stop(key)
                registry.async_update_entity_platform(
                    entity.entity_id,
                    entity.platform,
                    new_config_entry_id=entry_id,
                    new_config_subentry_id=None,
                    new_unique_id=entity.unique_id,
                )
                await self._async_remove(key)
                await self.hass.config_entries.async_setup(entry_id)
                raise HelperError(ERR_FLOW, f"Could not change {entry.title}: {err}") from err
            # the helper shows its members again when it goes
            await self.hass.config_entries.async_remove(entry_id)
            self._hide(subentry)
        return key

    async def async_to_helper(self, key: str) -> str:
        """Change an own group to a light Group helper; its config entry id."""
        subentry = self._subentry(key)
        layout = self._layouts.get(key)
        members = layout.shown if layout else subentry.data["entities"]
        if switches := [m for m in members if not m.startswith("light.")]:
            raise HelperError(
                ERR_INVALID,
                f"A Home Assistant light group cannot contain a switch: {', '.join(switches)}",
            )
        async with self._lock:
            registry = er.async_get(self.hass)
            entity_id = registry.async_get_entity_id("light", DOMAIN, key)
            if entity_id is None:
                raise HelperError(ERR_NOT_FOUND, f"{subentry.title} has no entity")
            entries = self.hass.config_entries
            # it starts with an entity of its own, which then goes
            entry_id = await async_create_helper(
                self.hass,
                domain="light",
                name=subentry.title,
                entities=list(members),
                hide_members=bool(subentry.data.get("hide_members")),
                all_on=bool(subentry.data.get("all")),
            )
            await entries.async_unload(entry_id)
            for extra in er.async_entries_for_config_entry(registry, entry_id):
                registry.async_remove(extra.entity_id)
            await self._async_stop(key)
            try:
                registry.async_update_entity_platform(
                    entity_id,
                    _HELPER_PLATFORM,
                    new_config_entry_id=entry_id,
                    new_config_subentry_id=None,
                    new_unique_id=entry_id,
                )
            except Exception as err:
                await entries.async_remove(entry_id)
                self._start(key, subentry)
                self._hide(subentry)
                raise HelperError(ERR_FLOW, f"Could not change {subentry.title}: {err}") from err
            await self._async_remove(key)
            await entries.async_setup(entry_id)
        return entry_id

    # ---- parts ----

    @callback
    def _subentry(self, key: str) -> ConfigSubentry:
        if (subentry := self._subentries.get(key)) is None:
            raise HelperError(ERR_NOT_FOUND, "This group does not exist any more")
        return subentry

    @callback
    def _exists(self, entity_id: str) -> bool:
        registry = er.async_get(self.hass)
        return self.hass.states.get(entity_id) is not None or entity_id in registry.entities

    @callback
    def _checked(self, name: str, entities: list[str], own: str | None = None) -> str:
        """The name without spaces around it, if the group is possible."""
        if not (name := name.strip()):
            raise HelperError(ERR_INVALID, "The group needs a name")
        if not entities:
            raise HelperError(ERR_INVALID, "The group needs at least one member")
        if len(set(entities)) != len(entities):
            raise HelperError(ERR_INVALID, "A member is in the list twice")
        for entity_id in entities:
            if entity_id.split(".", 1)[0] not in GROUP_DOMAINS:
                raise HelperError(ERR_INVALID, f"{entity_id} is not a light or a switch")
            if not self._exists(entity_id):
                raise HelperError(ERR_INVALID, f"{entity_id} does not exist")
        inside = {g.entity_id: [m.entity_id for m in g.members] for g in self._groups()}
        seen: set[str] = set()
        todo = list(entities)
        while todo:
            if (entity_id := todo.pop()) not in seen:
                seen.add(entity_id)
                todo += inside.get(entity_id, [])
        if own is not None and own in seen:
            raise HelperError(ERR_INVALID, "A group cannot contain itself")
        return name

    @callback
    def _new(self, name: str, entities: list[str], hide: bool, all_on: bool) -> ConfigSubentry:
        if self.entry is None:
            raise HelperError(ERR_FLOW, "Group Manager is not set up")
        data = {"entities": list(entities), "hide_members": hide, "all": all_on, "hidden": []}
        subentry = ConfigSubentry(
            data=MappingProxyType(data), subentry_type=SUBENTRY_TYPE, title=name, unique_id=None
        )
        self.hass.config_entries.async_add_subentry(self.entry, subentry)
        self.async_update()
        return self.entry.subentries[subentry.subentry_id]

    @callback
    def _save(self, subentry: ConfigSubentry, title: str | None = None, **data: Any) -> None:
        self.hass.config_entries.async_update_subentry(
            self.entry,
            subentry,
            title=title or subentry.title,
            data={**subentry.data, **data},
        )

    async def _async_started(self, subentry: ConfigSubentry, wanted: str | None = None) -> None:
        light = self._start(subentry.subentry_id, subentry, wanted)
        try:
            async with asyncio.timeout(_START_TIMEOUT):
                await light.started.wait()
        except TimeoutError as err:
            raise HelperError(ERR_FLOW, f"{subentry.title} did not start") from err

    async def _async_stop(self, key: str) -> None:
        """Stop the entity; its entry in the registry stays."""
        light = self._lights.pop(key, None)
        if light is not None and light.started.is_set():
            await light.async_remove()

    async def _async_remove(self, key: str) -> None:
        await self._async_stop(key)
        registry = er.async_get(self.hass)
        if entity_id := registry.async_get_entity_id("light", DOMAIN, key):
            registry.async_remove(entity_id)
        if key in self._subentries:
            self.hass.config_entries.async_remove_subentry(self.entry, key)
        self._layouts.pop(key, None)

    @callback
    def _hide(self, subentry: ConfigSubentry) -> None:
        """Hide the members, if the user wants it, and remember which ones were not hidden."""
        registry = er.async_get(self.hass)
        hidden = []
        for entity_id in subentry.data["entities"] if subentry.data["hide_members"] else ():
            entry = registry.async_get(entity_id)
            if entry is not None and entry.hidden_by is None:
                registry.async_update_entity(entity_id, hidden_by=er.RegistryEntryHider.INTEGRATION)
                hidden.append(entity_id)
        self._save(subentry, hidden=hidden)
        if light := self._lights.get(subentry.subentry_id):
            light.hidden = hidden

    @callback
    def _show(self, entity_ids: Iterable[str]) -> None:
        registry = er.async_get(self.hass)
        for entity_id in entity_ids:
            entry = registry.async_get(entity_id)
            if entry is not None and entry.hidden_by is er.RegistryEntryHider.INTEGRATION:
                registry.async_update_entity(entity_id, hidden_by=None)
