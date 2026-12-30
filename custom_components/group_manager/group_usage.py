"""Use a group where its members are used now, and go back.

The user selects each use. Selected from the start are only the automations and
scripts that already switch all members together: there, nothing else is switched
afterwards. Every other use also reaches the other members when it gets the group.

The steps are as in show_as.py: async_preview changes nothing, async_start
remembers the places as they are, and the panel then saves them one by one
through the editor of Home Assistant. Scenes, triggers and conditions stay: they
are about one light.

When a group gets more lights (add), the cards and tiles of these lights are
choices too. They are not selected from the start: people often keep them.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Collection, Iterable, Mapping
from dataclasses import asdict, dataclass, field, replace
import logging
import re
from typing import Any

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.storage import Store
from homeassistant.util import slugify

from .cards import use_on_cards
from .const import DOMAIN, MECHANISM_PER_MEMBER, SOURCE_OWN
from .follow import async_replaced
from .helpers_flow import ERR_INVALID, ERR_NOT_FOUND, HelperError, id_name
from .integration import device_kinds
from .model import Control, Group, entity_name, make_member
from .screens import KIND_TESSERA, Screen
from .sources import WARNING_OTHER_MEMBERS
from .suggestions import Resolver, actions_of, loaded_configurations, make_resolver
from .tiles import replace_on_tiles
from .usages import (
    BILRESA_TARGETS,
    async_dashboards,
    bindings,
    plain,
    read_files,
    registry_names,
    targets,
)
from .use_group import ALL, SOME, TEMPLATE, Used, controls, use_group, use_in_templates

_LOGGER = logging.getLogger(__name__)

_STORAGE_VERSION = 1

# user id, screen, the layouts that it can have now, and the new one
type SaveScreen = Callable[[str, str, list[Any], dict[str, Any]], Awaitable[None]]

# why the user must change a place
LEFT_APART = "apart"  # its actions differ, or something is between them
LEFT_TEMPLATE = "template"  # a template selects the lights in a way that is not certain
LEFT_BLUEPRINT = "blueprint"
LEFT_YAML = "yaml"  # the editor of Home Assistant cannot save it
LEFT_CARD = "card"  # a card selects its entity with a template
LEFT_DEVICE = "device"  # the binding is in the remote, or in the gateway
LEFT_TESSERA = "tessera"


@dataclass(slots=True)
class _Place:
    """Something that the panel can save."""

    kind: str
    key: str
    name: str
    url: str | None
    config: Any  # as the panel reads it

    @property
    def id(self) -> str:
        return f"{self.kind}:{self.key}"


@dataclass(slots=True)
class _Item:
    """A place that uses members of the group."""

    kind: str
    key: str
    name: str
    url: str | None = None
    choices: list[dict[str, Any]] = field(default_factory=list)
    left: list[str] = field(default_factory=list)  # the LEFT_ words
    change: bool = False
    before: Any = None
    after: Any = None


class GroupUsage:
    """Where the members of a group are used, and the group in their place."""

    def __init__(
        self,
        hass: HomeAssistant,
        *,
        groups: Callable[[], Iterable[Group]],
        controls: Callable[[], Iterable[Control]],
        screens: Callable[[], Iterable[Screen]],
        save_screen: SaveScreen,
    ) -> None:
        """Ask the index for the groups, what controls them, and the Tessera screens."""
        self.hass = hass
        self._groups = groups
        self._controls = controls
        self._screens = screens
        self._save_screen = save_screen
        self._store: Store[dict[str, Any]] = Store(hass, _STORAGE_VERSION, f"{DOMAIN}.group_usage")
        # by group and place: {before, afters, members}. afters: what the panel was to save, each
        # time; it can fail, so the last one is not always there
        self._records: dict[str, dict[str, dict[str, Any]]] = {}

    async def async_load(self) -> None:
        """Read the records."""
        self._records = (await self._store.async_load() or {}).get("groups", {})

    async def async_preview(
        self,
        group_id: str,
        selected: Collection[str] | None = None,
        *,
        part: str | None = None,
        name: str = "",
        domain: str | None = None,
        skip: Collection[str] = (),
        to: str | None = None,
        add: Collection[str] = (),
    ) -> dict[str, Any]:
        """Each use of the members, with the group in the selected ones. It changes nothing.

        part: only the uses of this member, for example of the native group in a hybrid group.
        The user made the group for these, so all are selected from the start. With a name and
        no group id, the group does not exist yet. skip: automations that the group replaces.

        to: the other way, before the user deletes the group: each use of the group, with this
        member in its place. Then "off" has the automations that did the work of the group before.

        add: lights that the group gets, or got a moment ago: also their cards and tiles. Without
        a part, only these.
        """
        group = (
            self._group(group_id, add)
            if group_id or not part
            else self._new_group(part, name, domain, add)
        )
        off: list[str] = []
        if to:
            others = {m.entity_id for m in group.members} - {to}
            if len(others) == len(group.members):
                raise HelperError(ERR_INVALID, f"{to} is not in {group.name}")
            off = async_replaced(self.hass, to, others)
            part = group.entity_id or ""
            group = replace(group, entity_id=to, members=[make_member(self.hass, part)])
        places = await self._async_places()
        skipped = self._keys(skip)
        if part and selected is None:
            items = self._items(group, places, (), part, skipped, added=add)
            selected = {c["id"] for i in items for c in i.choices if not c.get("added")}
        items = self._items(group, places, selected, part, skipped, added=add)
        back = [] if to else self._back(group, places)
        return {
            "items": [asdict(i) for i in items],
            "back": back,
            "off": off,
            "names": registry_names(
                self.hass, [[i.before, i.after] for i in items] + [[b["before"]] for b in back]
            ),
        }

    async def async_start(
        self,
        group_id: str,
        selected: Collection[str],
        *,
        part: str | None = None,
        skip: Collection[str] = (),
        to: str | None = None,
        add: Collection[str] = (),
    ) -> dict[str, Any]:
        """Remember the places as they are. Returns what the panel must save."""
        self._group(group_id, add)
        result = await self.async_preview(group_id, selected, part=part, skip=skip, to=to, add=add)
        self._forget()
        records = self._records.setdefault(group_id, {})
        members = [m.entity_id for m in self._group(group_id, add).members]
        for item in result["items"]:
            if not item["change"]:
                continue
            key = f"{item['kind']}:{item['key']}"
            old = records.get(key)
            if old and item["before"] in old["afters"]:  # a second selection: keep the first state
                old["afters"] = [item["before"], item["after"]]
                old["members"] = sorted({*old["members"], *members})
            else:
                records[key] = {
                    "before": item["before"],
                    "afters": [item["after"]],
                    "members": members,
                }
        await self._store.async_save({"groups": self._records})
        return result

    async def async_remote(self, group_id: str, subentry_id: str, *, back: bool) -> None:
        """Change the binding of a BILRESA remote."""
        record = self._records.get(group_id, {}).get(f"bilresa:{subentry_id}")
        for entry, subentry in bindings(self.hass):
            if subentry.subentry_id != subentry_id or record is None:
                continue
            if plain(targets(subentry.data)) not in (record["before"], *record["afters"]):
                raise HelperError(ERR_INVALID, "This binding changed a moment ago")
            new = record["before"] if back else record["afters"][-1]
            data = {k: v for k, v in subentry.data.items() if k not in targets(subentry.data)}
            self.hass.config_entries.async_update_subentry(entry, subentry, data={**data, **new})
            return
        raise HelperError(ERR_NOT_FOUND, "This binding does not exist any more")

    async def async_tiles(self, group_id: str, screen: str, user_id: str, *, back: bool) -> None:
        """Change the tiles of a Tessera screen, as this administrator."""
        record = self._records.get(group_id, {}).get(f"{KIND_TESSERA}:{screen}")
        if record is None:
            raise HelperError(ERR_NOT_FOUND, "This change does not exist any more")
        new = record["before"] if back else record["afters"][-1]
        await self._save_screen(user_id, screen, [record["before"], *record["afters"]], new)

    async def async_move(self, old: str, new: str) -> None:
        """The group has another id now."""
        if (record := self._records.pop(old, None)) is not None:
            self._records[new] = record
            await self._store.async_save({"groups": self._records})

    # ---- parts ----

    @callback
    def _group(self, group_id: str, add: Collection[str] = ()) -> Group:
        group = next((g for g in self._groups() if g.id == group_id), None)
        if group is None or group.entity_id is None:
            raise HelperError(ERR_NOT_FOUND, "This group does not exist any more")
        if add:
            return self._with(group, add)
        if not group.members or WARNING_OTHER_MEMBERS in group.warnings:
            raise HelperError(ERR_INVALID, f"{group.name} cannot replace its members")
        return group

    @callback
    def _with(self, group: Group, add: Collection[str]) -> Group:
        """The group with these lights too."""
        new = dict.fromkeys(add)
        for member in group.members:
            new.pop(member.entity_id, None)
        return replace(group, members=[*group.members, *(make_member(self.hass, e) for e in new)])

    @callback
    def _new_group(
        self, part: str, name: str, domain: str | None = None, add: Collection[str] = ()
    ) -> Group:
        """The group that the user is about to make around this light or group."""
        domain = domain or part.split(".", 1)[0]
        group = Group(
            id="",
            source=SOURCE_OWN,
            name=name,
            domain=domain,
            mechanism=MECHANISM_PER_MEMBER,
            entity_id=f"{domain}.{slugify(id_name(name)) if name.strip() else 'group'}",
            members=[make_member(self.hass, part)],
        )
        return self._with(group, add)

    @callback
    def _keys(self, entity_ids: Collection[str]) -> set[str]:
        """The ids of the places of these automations."""
        return {
            f"{entity_id.split('.', 1)[0]}:{url.rsplit('/', 1)[1] if url else entity_id}"
            for entity_id, _config, url in loaded_configurations(self.hass)
            if entity_id in entity_ids
        }

    @callback
    def _forget(self) -> None:
        """Drop the records of groups from this page that do not exist any more."""
        known = {g.id for g in self._groups()}
        self._records = {
            key: r
            for key, r in self._records.items()
            if key in known or not key.startswith(("helper:", "own:"))
        }

    async def _async_places(self) -> dict[str, _Place]:
        """All that the panel can save."""
        files = await self.hass.async_add_executor_job(read_files, self.hass)
        found = [
            _Place(
                domain,
                key,
                str(config.get("alias") or key),
                f"/config/{domain}/edit/{key}",
                plain(config),
            )
            for domain in ("automation", "script")
            for key, config in files.get(domain, {}).items()
        ]
        found += [
            _Place("dashboard" if editable else "yaml", path, name, f"/{path or 'lovelace'}", c)
            for path, name, editable, config in await async_dashboards(self.hass)
            for c in [plain(config)]
        ]
        found += [
            _Place("bilresa", s.subentry_id, s.title, "/ikea-bilresa", plain(targets(s.data)))
            for _entry, s in bindings(self.hass)
        ]
        found += [
            _Place(KIND_TESSERA, s.entity_id or "", s.name, s.url, plain(s.layout))
            for s in self._screens()
            if s.layout
        ]
        return {place.id: place for place in found}

    @callback
    def _items(
        self,
        group: Group,
        places: Mapping[str, _Place],
        selected: Collection[str] | None,
        part: str | None = None,
        skip: Collection[str] = (),
        *,
        added: Collection[str] = (),
    ) -> list[_Item]:
        everything = frozenset(m.entity_id for m in group.members)
        members = frozenset({part} if part is not None else () if added else everything)
        resolver = make_resolver(self.hass)
        around = _around(self.hass, members)
        views = {
            "dashboard": self._dashboard,
            "yaml": self._dashboard,
            KIND_TESSERA: self._tiles,
        }
        found: list[_Item] = []
        for place in places.values():
            if place.id in skip:
                continue
            try:
                if shown := views.get(place.kind):
                    item = shown(place, group, members, selected, added=frozenset(added))
                elif place.kind == "bilresa":
                    item = self._remote(place, group, members, selected)
                else:
                    item = self._actions(
                        place,
                        group,
                        members,
                        resolver=resolver,
                        around=around,
                        selected=selected,
                    )
            except Exception:
                _LOGGER.exception("Could not read %s", place.id)
                continue
            if part is not None:
                extra = self._names(everything - members)
                for choice in (c for c in item.choices if not c.get("added")):
                    choice["extra"] = extra
            if item.choices or item.left:
                found.append(item)
        for entity_id, config, url in loaded_configurations(self.hass):
            domain = entity_id.split(".", 1)[0]
            key = url.rsplit("/", 1)[1] if url else ""
            if f"{domain}:{key or entity_id}" in skip:
                continue
            if f"{domain}:{key}" not in places and controls(actions_of(config), members, resolver):
                name = entity_name(self.hass, entity_id)
                found.append(_Item(domain, entity_id, name, left=[LEFT_YAML]))
        found += [
            _Item("remote", c.id, c.name, c.edit_url, left=[LEFT_DEVICE])
            for c in self._controls()
            if c.kind in device_kinds() and not c.warning and members & c.does.keys()
        ]
        found += [
            _Item("tessera", s.id, s.name, s.url, left=[LEFT_TESSERA])
            for s in self._screens()
            if not s.layout and any(members & set(place.entities) for place in s.places)
        ]
        order = ("automation", "script", "dashboard", "bilresa", KIND_TESSERA)
        found.sort(
            key=lambda i: (
                order.index(i.kind) if i.kind in order else len(order),
                i.name.casefold(),
                i.key,
            )
        )
        return found

    def _names(self, entity_ids: Iterable[str]) -> list[str]:
        return sorted((entity_name(self.hass, e) for e in entity_ids), key=str.casefold)

    def _actions(
        self,
        place: _Place,
        group: Group,
        members: frozenset[str],
        *,
        resolver: Resolver,
        around: set[str],
        selected: Collection[str] | None,
    ) -> _Item:
        """An automation or script: one choice for each mode of use_group.py."""
        item = _Item(place.kind, place.key, place.name, place.url)
        if not controls(actions_of(place.config), members, resolver):
            return item
        if "use_blueprint" in place.config:
            item.left = [LEFT_BLUEPRINT]
            return item

        name = group.entity_id or ""

        def use(*modes: str) -> Used:
            return use_group(place.config, name, members, resolver, around=around, modes=modes)

        chosen = []
        for mode in (ALL, SOME, TEMPLATE):
            if mode == TEMPLATE:
                used = use_in_templates(place.config, name, members, resolver)
            else:
                used = use(mode)
            if not used.places:
                continue
            choice = f"{place.id}#{mode}"
            alone = mode == ALL or (mode == TEMPLATE and not used.extra)
            is_selected = alone if selected is None else choice in selected
            if is_selected:
                chosen.append(mode)
            level = next(iter(used.levels)) if len(used.levels) == 1 else ""
            item.choices.append(
                {
                    "id": choice,
                    "selected": is_selected,
                    "mode": mode,
                    "actions": used.actions,
                    "places": used.places,
                    "notes": sorted(used.notes),
                    "brightness": level if level and "{" not in level else None,
                    "lights": self._names(members - used.extra),
                    "extra": self._names(used.extra),
                }
            )
        rest = actions_of(use_in_templates(use(ALL, SOME).config, name, members, resolver).config)
        if controls(rest, members, resolver):
            template = controls(rest, members, resolver, templates_only=True)
            item.left = [LEFT_TEMPLATE if template else LEFT_APART]
        config = use(*chosen).config
        if TEMPLATE in chosen:
            config = use_in_templates(config, name, members, resolver).config
        return _changed(item, place.config, config)

    def _dashboard(
        self,
        place: _Place,
        group: Group,
        members: frozenset[str],
        selected: Collection[str] | None,
        *,
        added: frozenset[str],
    ) -> _Item:
        """A dashboard: one choice for each card."""
        item = _Item("dashboard", place.key, place.name, place.url)
        prefix = f"{place.id}#"
        paths = {s.removeprefix(prefix) for s in selected or () if s.startswith(prefix)}
        result = use_on_cards(place.config, group.entity_id or "", members, paths, added - members)
        if place.kind == "yaml":
            theirs = any(not card.added for card in result.cards)
            item.left = [LEFT_YAML] if theirs or result.left else []
            return item
        everything = {m.entity_id for m in group.members}
        item.choices = [
            {
                "id": prefix + card.id,
                "selected": card.selected,
                "card": card.type,
                "title": card.title,
                "view": card.view,
                "removed": card.removed,
                "added": card.added,
                "lights": self._names(card.members),
                "extra": self._names(everything - set(card.members)),
            }
            for card in result.cards
        ]
        item.left = [LEFT_CARD] if result.left else []
        return _changed(item, place.config, result.config)

    def _tiles(
        self,
        place: _Place,
        group: Group,
        members: frozenset[str],
        selected: Collection[str] | None,
        *,
        added: frozenset[str],
    ) -> _Item:
        """A Tessera screen: one choice for each tile."""
        item = _Item(place.kind, place.key, place.name, place.url)
        prefix = f"{place.id}#"
        tiles = {s.removeprefix(prefix) for s in selected or () if s.startswith(prefix)}
        ids = dict.fromkeys(members | added, group.entity_id or "")
        result = replace_on_tiles(place.config, ids, tiles, merge=True)
        everything = {m.entity_id for m in group.members}
        item.choices = [
            {
                "id": prefix + tile.id,
                "selected": tile.selected,
                "title": tile.title,
                "view": tile.page,
                "removed": tile.removed,
                "added": members.isdisjoint(tile.members),
                "lights": self._names(tile.members),
                "extra": self._names(everything - set(tile.members)),
            }
            for tile in result.tiles
        ]
        # what Group Manager cannot change matters only for the members that move to the group
        if result.left and replace_on_tiles(place.config, dict.fromkeys(members, "")).left:
            item.left = [LEFT_TESSERA]
        return _changed(item, place.config, result.layout)

    def _remote(
        self,
        place: _Place,
        group: Group,
        members: frozenset[str],
        selected: Collection[str] | None,
    ) -> _Item:
        """A channel or button of a BILRESA remote: one choice for each way to use it."""
        item = _Item(place.kind, place.key, place.name, place.url)
        new = dict(place.config)
        for key in BILRESA_TARGETS:
            if (target := place.config.get(key)) not in members:
                continue
            choice = f"{place.id}#{key}"
            is_selected = selected is not None and choice in selected
            if is_selected:
                new[key] = group.entity_id
            item.choices.append(
                {
                    "id": choice,
                    "selected": is_selected,
                    "target": key,
                    "lights": self._names([target]),
                    "extra": self._names(members - {target}),
                }
            )
        return _changed(item, place.config, new)

    @callback
    def _back(self, group: Group, places: Mapping[str, _Place]) -> list[dict[str, Any]]:
        """The places that got the group here, with what they were before."""
        found = []
        for key, record in self._records.get(group.id, {}).items():
            if (place := places.get(key)) is None or place.config == record["before"]:
                continue
            # somebody changed it, or a light from before is gone: only the user can do it
            ready = place.config in record["afters"] and all(
                self.hass.states.get(m) for m in record["members"]
            )
            if not ready and not _contains(place.config, group.entity_id or ""):
                continue
            found.append(
                {
                    "kind": place.kind,
                    "key": place.key,
                    "name": place.name,
                    "url": place.url,
                    "ready": ready,
                    "before": place.config if ready else None,
                    "after": record["before"] if ready else None,
                }
            )
        return sorted(found, key=lambda b: (b["kind"], b["name"].casefold(), b["key"]))


def _changed(item: _Item, before: Any, after: Any) -> _Item:
    if before != after:
        item.change, item.before, item.after = True, before, after
    return item


def _contains(config: Any, entity_id: str) -> bool:
    if isinstance(config, dict):
        return any(_contains(v, entity_id) for v in config.values())
    if isinstance(config, list):
        return any(_contains(v, entity_id) for v in config)
    return isinstance(config, str) and bool(
        re.search(rf"(?<![\w.]){re.escape(entity_id)}(?!\w)", config)
    )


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
