"""The lights and switches of the home: which ones are dead, and what can be in their place.

* gone: no entity has this id any more, but something still uses it;
* orphan: the integration does not provide the entity any more, so it can be deleted;
* disabled: in Home Assistant, but something uses it;
* unavailable: out of reach now. Home Assistant forgets since when with each restart,
  so this module remembers it (the store "health").

The first part is functions that read a configuration or compare two lights. The
second part (Health) reads Home Assistant. Nothing here changes the home.
"""

from __future__ import annotations

from collections.abc import Callable, Collection, Iterable, Iterator
from dataclasses import dataclass, field, replace as with_
from datetime import datetime, timedelta
import logging
import re
from typing import Any

from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import ATTR_RESTORED, STATE_UNAVAILABLE, EntityStateAttribute
from homeassistant.core import Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.helpers.json import json_dumps
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .by_hand import BILRESA, BILRESA_SETTINGS_URL, BILRESA_URL, remotes, targets
from .const import DOMAIN, GROUP_DOMAINS, SOURCE_HELPER, SOURCE_OWN
from .model import (
    SWITCH_AS_X,
    Control,
    Group,
    area_of,
    device_entities,
    device_name,
    entity_name,
    member_protocol,
    shown_switch,
)
from .parts import ANY_ID
from .replace import replace
from .screens import KIND_TESSERA, Screen
from .usages import (
    ENERGY,
    ENERGY_URL,
    async_dashboards,
    async_energy,
    helper_entries,
    loaded,
    make_entities,
    plain,
    read_files,
)

_LOGGER = logging.getLogger(__name__)

GONE, ORPHAN, DISABLED, UNAVAILABLE, OK = "gone", "orphan", "disabled", "unavailable", "ok"
DEAD = frozenset({GONE, ORPHAN, UNAVAILABLE})
LONGER = timedelta(days=7)  # unavailable for this time: ask if it is still there
_STORAGE_VERSION = 1
_SAVE_DELAY = 30
_ROWS = 60  # of the history of one entity

# the reasons for a proposal, the best first
SAME_DEVICE, SAME_NAME, SAME_ID, SAME_MODEL = "device", "name", "id", "model"
_MOST = 3

# places where Group Manager can write the entity id in place of an internal id
_READABLE = frozenset({"automation", "script", "dashboard", "group"})

_KINDS = "|".join(GROUP_DOMAINS)
_ID = re.compile(rf"(?:{_KINDS})\.[a-z0-9_]+")
_REGISTRY_ID = re.compile(r"[0-9a-f]{32}")
# an id in a template is an entity for certain only where the template reads a state
_READ = re.compile(
    r"(?:\b(?:states|is_state|state_attr|is_state_attr|has_value|expand|state_translated)\(\s*"
    rf"|\bstates\[\s*)['\"]({_ID.pattern})['\"]|\bstates\.((?:{_KINDS})\.[a-z0-9_]+)"
)
_ANY = re.compile(rf"(?<![\w.])({_ID.pattern})(?!\w)")
# what has the form of an entity id, but is the name of an action, a trigger or a condition
_NAMES = frozenset({"action", "service", "perform_action", "trigger", "platform", "condition"})
_TEXTS = frozenset({"alias", "description", "title", "name", "id", "unique_id", "icon"})


@dataclass(slots=True)
class Named:
    """What a configuration names."""

    entities: set[str] = field(default_factory=set)
    registry_ids: set[str] = field(default_factory=set)
    devices: set[str] = field(default_factory=set)
    maybe: set[str] = field(default_factory=set)  # in a text or a template: possibly no entity


def named_in(config: Any) -> Named:
    """The lights and switches in a configuration."""
    found = Named()
    todo = [("", config)]
    while todo:
        key, value = todo.pop()
        if isinstance(value, dict):
            todo += value.items()
            found.entities |= {k for k in value if isinstance(k, str) and _ID.fullmatch(k)}
        elif isinstance(value, (list, tuple)):
            todo += [(key, v) for v in value]
        elif isinstance(value, str):
            _text(str(key), value, found)
    return found


def _text(key: str, text: str, found: Named) -> None:
    if "{{" in text or "{%" in text or "[[[" in text:
        found.entities |= {a or b for a, b in _READ.findall(text)}
        found.maybe |= set(_ANY.findall(text))
        found.registry_ids |= set(re.findall(rf"\b{_REGISTRY_ID.pattern}\b", text))
    elif key in _TEXTS:
        return
    elif key in _NAMES:
        found.maybe |= {text} if _ID.fullmatch(text) else set()
    elif _REGISTRY_ID.fullmatch(text):
        (found.devices if key == "device_id" else found.registry_ids).add(text)
    else:
        parts = [part.strip() for part in text.split(",")]
        if all(re.fullmatch(r"[a-z_]+\.\w+", part) for part in parts):
            found.entities |= {part for part in parts if _ID.fullmatch(part)}


# ---- what can be in the place of a dead one ----


@dataclass(slots=True)
class Lamp:
    """What is known about a light or switch, also if it is gone."""

    entity_id: str
    name: str | None = None
    area_id: str | None = None
    device_id: str | None = None
    model: str | None = None  # with the manufacturer
    addresses: frozenset[str] = frozenset()  # of its hardware
    created: datetime | None = None


def same_device(old: Lamp, new: Lamp) -> bool | None:
    """The two are the same hardware; None if that is not known.

    The same model says nothing: identical plugs are common.
    """
    if old.device_id and old.device_id == new.device_id:
        return True
    if not old.addresses or not new.addresses:
        return None
    return bool(old.addresses & new.addresses)


def proposals(old: Lamp, others: Iterable[Lamp]) -> list[tuple[str, str]]:
    """What is probably in the place of this one now: its id and the reason, the best first."""
    found: list[tuple[int, str, str]] = []
    domain = old.entity_id.split(".", 1)[0]
    for new in others:
        if new.entity_id == old.entity_id:
            continue
        if reason := _reason(old, new):
            order = (SAME_DEVICE, SAME_NAME, SAME_ID, SAME_MODEL).index(reason)
            other = not new.entity_id.startswith(f"{domain}.")
            found.append((order * 2 + other, new.entity_id, reason))
    return [(entity_id, reason) for _, entity_id, reason in sorted(found)[:_MOST]]


def _reason(old: Lamp, new: Lamp) -> str | None:
    # two entities of one device are two sockets or two lamps, and not a replacement
    if old.device_id is None or old.device_id != new.device_id:
        if old.addresses & new.addresses:
            return SAME_DEVICE
        if old.name and new.name and old.name.casefold().strip() == new.name.casefold().strip():
            return SAME_NAME
        if _same_id(old.entity_id, new.entity_id):
            return SAME_ID
        if (
            old.model
            and old.model == new.model
            and old.area_id == new.area_id
            and old.area_id
            and old.created
            and new.created
            and new.created > old.created
        ):
            return SAME_MODEL
    return None


def _same_id(old: str, new: str) -> bool:
    """One id is the other with a number at its end, or with more words before it."""
    a, b = (x.split(".", 1)[1] for x in (old, new))
    short, long = sorted((a, b), key=len)
    return (
        a == b
        or re.fullmatch(rf"{re.escape(short)}_\d+", long) is not None
        or ("_" in short and len(short) > 8 and long.endswith(f"_{short}"))
    )


def _addresses(texts: Iterable[str | None]) -> frozenset[str]:
    """The MAC and IEEE addresses in these texts."""
    found: set[str] = set()
    for text in texts:
        for part in re.findall(r"(?:[0-9a-f]{2}[:-]){5,7}[0-9a-f]{2}|[0-9a-f]{12,16}", text or ""):
            found.add(re.sub(r"[:-]", "", part))
    return frozenset(a for a in found if len(a) in (12, 16) and a.strip("0f"))


class Health:
    """Reads the lights and switches, and remembers since when one is unavailable."""

    def __init__(
        self,
        hass: HomeAssistant,
        *,
        groups: Callable[[], list[Group]],
        controls: Callable[[], list[Control]],
        screens: Callable[[], Collection[Screen]],
    ) -> None:
        """Ask the index for the groups, the remotes and the Tessera screens."""
        self.hass = hass
        self._groups = groups
        self._controls = controls
        self._screens = screens
        self._store: Store[dict[str, Any]] = Store(hass, _STORAGE_VERSION, f"{DOMAIN}.health")
        # since: {entity: when it became unavailable}; before: the ones that were already
        # unavailable at the start of the history; keep: the ones that are still there
        self._data: dict[str, Any] = {"since": {}, "before": [], "keep": [], "read": False}
        self.problems: int | None = None  # None: not known yet
        # entities that an automation, script, dashboard or group names only by an internal id
        self.internal: dict[str, list[dict[str, Any]]] = {}
        # what uses each entity, also sensors and other parts of a device
        self.uses: dict[str, list[dict[str, Any]]] = {}

    async def async_load(self) -> None:
        """Read what it remembers."""
        self._data |= await self._store.async_load() or {}

    # ---- since when ----

    @callback
    def async_start(self) -> None:
        """Home Assistant started: remember what is unavailable now."""
        known = {s.entity_id for s in self.hass.states.async_all(GROUP_DOMAINS)}
        for entity_id in [e for e in self._data["since"] if e not in known]:
            self._forget(entity_id)
        for state in self.hass.states.async_all(GROUP_DOMAINS):
            self._see(state.entity_id, state.state, state.last_changed)

    @callback
    def async_state(self, data: EventStateChangedData) -> None:
        """A light or switch came or went."""
        if (new := data["new_state"]) is None:
            return  # a restart or a reload: it comes again, or it is gone
        self._see(new.entity_id, new.state, new.last_changed)

    @staticmethod
    @callback
    def changes(event_data: EventStateChangedData) -> bool:
        """Only what async_state needs."""
        if event_data["entity_id"].split(".", 1)[0] not in GROUP_DOMAINS:
            return False
        old, new = event_data["old_state"], event_data["new_state"]
        before = old is None or old.state == STATE_UNAVAILABLE
        return new is not None and (old is None or before != (new.state == STATE_UNAVAILABLE))

    @callback
    def on_event(self, event: Event[EventStateChangedData]) -> None:
        """The listener for async_state."""
        self.async_state(event.data)

    @callback
    def _see(self, entity_id: str, state: str, when: datetime) -> None:
        if state != STATE_UNAVAILABLE:
            self._forget(entity_id)
        elif entity_id not in self._data["since"]:
            self._data["since"][entity_id] = when.isoformat()
            self._save()

    @callback
    def _forget(self, entity_id: str) -> None:
        """It is available again."""
        known = entity_id in self._data["since"] or entity_id in self._data["keep"]
        self._data["since"].pop(entity_id, None)
        for key in ("before", "keep"):
            if entity_id in self._data[key]:
                self._data[key].remove(entity_id)
        if known:
            self._save()

    @callback
    def _save(self) -> None:
        self._store.async_delay_save(lambda: self._data, _SAVE_DELAY)

    async def async_keep(self, entity_ids: Iterable[str], keep: bool) -> None:
        """The user says that these are still there, or takes that back."""
        kept = set(self._data["keep"]) - set(entity_ids)
        self._data["keep"] = sorted(kept | (set(entity_ids) if keep else set()))
        await self._store.async_save(self._data)

    @callback
    def kept(self, entity_id: str) -> bool:
        """The user does not want a question about it."""
        return entity_id in self._data["keep"]

    async def _async_history(self) -> None:
        """The first time, the history knows more than this module."""
        if self._data["read"] or "recorder" not in self.hass.config.components:
            return
        from homeassistant.components.recorder import get_instance, history  # noqa: PLC0415

        recorder = get_instance(self.hass)
        start = dt_util.utcnow() - timedelta(days=recorder.keep_days)
        entity_ids = list(self._data["since"])

        def read() -> dict[str, tuple[datetime, bool]]:
            found = {}
            for entity_id in entity_ids:
                rows = history.state_changes_during_period(
                    self.hass, start, None, entity_id, True, True, _ROWS
                ).get(entity_id, [])
                since = None
                for row in rows:  # the newest first
                    if row.state != STATE_UNAVAILABLE:
                        break
                    since = row.last_changed
                else:
                    if rows and len(rows) < _ROWS:
                        found[entity_id] = (start, True)
                    continue
                if since:
                    found[entity_id] = (since, False)
            return found

        try:
            found = await recorder.async_add_executor_job(read)
        except Exception:
            _LOGGER.exception("Could not read since when lights are unavailable")
            return
        for entity_id, (since, before) in found.items():
            if entity_id not in self._data["since"]:
                continue
            self._data["since"][entity_id] = since.isoformat()
            if before and entity_id not in self._data["before"]:
                self._data["before"].append(entity_id)
        self._data["read"] = True
        self._save()

    # ---- the list ----

    async def async_lights(self) -> list[dict[str, Any]]:
        """Each light and switch, with its state, its uses, and what can be in its place."""
        await self._async_history()
        groups = self._groups()
        names: dict[str, str] = {}  # of the ones that are gone, as a scene remembers them
        uses = await self._async_uses(groups, names)
        registry = er.async_get(self.hass)
        group_ids = {g.entity_id for g in groups if g.entity_id}
        behind = {  # a switch behind its light is the same lamp
            switch.entity_id
            for entry in registry.entities.values()
            if entry.platform == SWITCH_AS_X
            and not entry.disabled
            and (switch := shown_switch(self.hass, entry))
        }
        known = {s.entity_id for s in self.hass.states.async_all(GROUP_DOMAINS)}
        known |= {e.entity_id for e in registry.entities.values() if e.domain in GROUP_DOMAINS}
        rows = []
        for entity_id in sorted(known | uses.keys()):
            state = self.state_of(entity_id)
            used = uses.get(entity_id, [])
            if (
                entity_id in behind
                or (state == DISABLED and not used)
                or (entity_id in group_ids and state not in (ORPHAN, DISABLED))
            ):
                continue
            rows.append(self._row(entity_id, state, used, names))
        self._propose(rows, group_ids | behind)
        rows.sort(key=lambda r: (r["name"].casefold(), r["entity_id"]))
        self.problems = sum(r["problem"] for r in rows)
        return rows

    @callback
    def state_of(self, entity_id: str) -> str:
        """gone, orphan, disabled, unavailable or ok."""
        entry = er.async_get(self.hass).async_get(entity_id)
        state = self.hass.states.get(entity_id)
        if entry is None and state is None:
            return GONE
        if entry is not None and entry.disabled:
            return DISABLED
        if state is not None and state.state != STATE_UNAVAILABLE:
            return OK
        if entry is not None and (state is None or state.attributes.get(ATTR_RESTORED)):
            config = self.hass.config_entries.async_get_entry(entry.config_entry_id or "")
            # an integration that did not start yet says nothing about its entities
            if config is None or config.state is ConfigEntryState.LOADED:
                return ORPHAN
        return UNAVAILABLE

    @callback
    def _row(
        self, entity_id: str, state: str, uses: list[dict[str, Any]], names: dict[str, str]
    ) -> dict[str, Any]:
        entry = er.async_get(self.hass).async_get(entity_id)
        device = (
            dr.async_get(self.hass).async_get(entry.device_id)
            if entry and entry.device_id
            else None
        )
        lamp = self.lamp(entity_id, names)
        since = self._data["since"].get(entity_id) if state in DEAD else None
        keep = entity_id in self._data["keep"]
        setting = bool(entry and (entry.entity_category or entry.hidden))
        longer = bool(
            since
            and not keep
            and (when := dt_util.parse_datetime(since))
            and dt_util.utcnow() - when >= LONGER
        )
        return {
            "entity_id": entity_id,
            "name": lamp.name or entity_id,
            "state": state,
            "since": since,
            "before": entity_id in self._data["before"],  # longer than the history
            "longer": longer,
            "keep": keep,
            "setting": setting,
            "problem": not keep
            and (bool(uses) or not setting)
            and (state in (GONE, ORPHAN, DISABLED) or longer),
            "uses": uses,
            "area_id": lamp.area_id,
            "device_id": lamp.device_id,
            "device": device_name(device) if device else None,
            "protocol": member_protocol(self.hass, entry) if entry else None,
            "proposals": [],
        }

    @callback
    def _propose(self, rows: list[dict[str, Any]], more: Collection[str]) -> None:
        """What can be in the place of each dead one that something uses, or that is no setting."""
        alive = [r["entity_id"] for r in rows if r["state"] == OK and not r["setting"]]
        others = [self.lamp(e) for e in {*alive, *more} if self.state_of(e) == OK]
        for row in rows:
            if row["state"] != OK and (row["uses"] or not row["setting"]):
                old = self.lamp(row["entity_id"], {row["entity_id"]: row["name"]})
                row["proposals"] = [
                    {"entity_id": e, "reason": reason} for e, reason in proposals(old, others)
                ]

    @callback
    def lamp(self, entity_id: str, names: dict[str, str] | None = None) -> Lamp:
        """What Home Assistant knows about it, or remembers."""
        registry = er.async_get(self.hass)
        if (entry := registry.async_get(entity_id)) is None:
            old = [e for e in registry.deleted_entities.values() if e.entity_id == entity_id]
            last = max(old, key=lambda e: e.modified_at, default=None)
            name = (names or {}).get(entity_id)
            if state := self.hass.states.get(entity_id):
                name = state.attributes.get(EntityStateAttribute.FRIENDLY_NAME) or name
            return Lamp(
                entity_id,
                (last.name if last else None) or (name if name != entity_id else None),
                last.area_id if last else None,
                addresses=_addresses(
                    [last.unique_id] if last and last.platform != "matter" else []
                ),
                created=last.created_at if last else None,
            )
        device = dr.async_get(self.hass).async_get(entry.device_id) if entry.device_id else None
        texts: list[str | None] = []
        if entry.platform not in ("matter", SWITCH_AS_X):  # a Matter id names the whole network
            texts.append(entry.unique_id)
        if device:
            texts += [value for _, value in device.connections]
            texts += [str(i[1]) for i in device.identifiers if i[0] != "matter"]
        serial = device.serial_number if device else None
        return Lamp(
            entity_id,
            entity_name(self.hass, entity_id),
            area_of(self.hass, entry),
            entry.device_id,
            f"{device.manufacturer} {device.model}" if device and device.model else None,
            _addresses(t.lower() if t else None for t in texts)
            | (
                frozenset({serial.lower()})
                if serial and len(serial.strip("0")) > 5
                else frozenset()
            ),
            entry.created_at,
        )

    # ---- uses ----

    async def async_read_uses(self) -> None:
        """Only what uses what."""
        await self._async_uses(self._groups(), {})

    async def _async_uses(
        self, groups: list[Group], names: dict[str, str]
    ) -> dict[str, list[dict[str, Any]]]:
        """What uses each light and switch."""
        registry = er.async_get(self.hass)
        by_id = {e.id: e.entity_id for e in registry.deleted_entities.values()}
        by_id |= {e.id: e.entity_id for e in registry.entities.values()}
        uses: dict[str, list[dict[str, Any]]] = {}
        parts: dict[str, list[dict[str, Any]]] = {}
        self.internal = {}
        for use, config in [
            *await self._async_configs(names),
            *self._remotes(),
            *self._entries(groups),
        ]:
            found = named_in(config)
            entity_ids = set(found.entities)
            internal = {by_id[i] for i in found.registry_ids if i in by_id}
            entity_ids |= internal
            # a template can name a device too
            devices = found.devices | (found.registry_ids - by_id.keys())
            if use["kind"] in _READABLE:
                internal |= self._named_by_device(config, devices)
            for entity_id in {*ANY_ID.findall(json_dumps(plain(config))), *internal}:
                if entity_id.split(".", 1)[0] not in GROUP_DOMAINS:
                    parts.setdefault(entity_id, []).append(use)
            for entity_id in internal if use["kind"] in _READABLE else ():
                if entity_id in registry.entities:
                    self.internal.setdefault(entity_id, []).append(use)
            entity_ids |= {e for e in found.maybe if self.state_of(e) != GONE}
            for device in devices:
                entity_ids |= {e.entity_id for e in er.async_entries_for_device(registry, device)}
            for entity_id in entity_ids:
                if entity_id.split(".", 1)[0] in GROUP_DOMAINS and not self._is_action(entity_id):
                    uses.setdefault(entity_id, []).append(use)
        self.uses = parts | uses
        return uses

    @callback
    def _named_by_device(self, config: Any, devices: Collection[str]) -> set[str]:
        """The lights and switches that can take the place of the id of their device here."""
        found = set()
        for device in devices:
            for domain in GROUP_DOMAINS:
                if len(own := device_entities(self.hass, device, (domain,))) != 1:
                    continue
                entities = with_(make_entities(self.hass, {own[0]: own[0]}), ids={})
                if entities.devices and replace(config, entities).changed:
                    found.add(own[0])
        return found

    @callback
    def _is_action(self, entity_id: str) -> bool:
        """For example light.turn_on in the data of a script."""
        domain, name = entity_id.split(".", 1)
        return self.hass.services.has_service(domain, name) and self.state_of(entity_id) == GONE

    async def _async_configs(self, names: dict[str, str]) -> list[tuple[dict[str, Any], Any]]:
        """The automations, scripts, scenes and dashboards."""
        files = await self.hass.async_add_executor_job(read_files, self.hass)
        found = []
        for domain, configs in files.items():
            for key, config in configs.items():
                name = str(config.get("alias") or config.get("name") or key)
                use = _use(domain, key, name, f"/config/{domain}/edit/{key}")
                if domain == "scene":
                    states = config.get("entities") or {}
                    config = {"entities": states}  # noqa: PLW2901 - "metadata" is no use
                    for entity_id, state in states.items():
                        if isinstance(state, dict) and state.get("friendly_name"):
                            names.setdefault(entity_id, str(state["friendly_name"]))
                found.append((use, config))
            for key, name, config in loaded(self.hass, domain):
                if key not in configs:
                    found.append((_use(domain, key or name, name), config))
        for path, name, _editable, config in await async_dashboards(self.hass):
            found.append((_use("dashboard", path, name, f"/{path or 'lovelace'}"), config))
        found.append((_use(ENERGY, ENERGY, "Energy", ENERGY_URL), await async_energy(self.hass)))
        for screen in self._screens():
            entities = [e for p in screen.places for e in p.entities]
            key = screen.entity_id or screen.id
            found.append((_use(KIND_TESSERA, key, screen.name, screen.url), entities))
        return found

    @callback
    def _remotes(self) -> Iterator[tuple[dict[str, Any], Any]]:
        """The remotes that control lights without an automation."""
        for subentry, name, gone in remotes(self.hass):
            url = BILRESA_SETTINGS_URL if gone else BILRESA_URL
            use = _use(BILRESA, subentry.subentry_id, name, url)
            yield use | ({"gone": True} if gone else {}), targets(subentry.data)
        for control in self._controls():
            if control.kind not in ("automation", "script", BILRESA):
                yield _use("remote", control.id, control.name, control.edit_url), [*control.does]

    @callback
    def _entries(self, groups: list[Group]) -> Iterator[tuple[dict[str, Any], Any]]:
        """The groups, and the options of helpers."""
        entities = {}
        for entry in self.hass.config_entries.async_entries():
            if entry.domain == "group":
                entities[f"{SOURCE_HELPER}:{entry.entry_id}"] = entry.options.get("entities")
            elif entry.domain == DOMAIN:
                for key, subentry in entry.subentries.items():
                    entities[f"{SOURCE_OWN}:{key}"] = subentry.data.get("entities")
        for entry in helper_entries(self.hass):
            url = f"/config/integrations/integration/{entry.domain}"
            yield _use("integration", entry.entry_id, entry.title, url), dict(entry.options)
        for group in groups:
            # with the members that the source leaves out because they are gone
            members = entities.get(group.id) or [m.entity_id for m in group.members]
            yield _use("group", group.id, group.name), list(members)


def _use(kind: str, key: str, name: str, url: str | None = None) -> dict[str, Any]:
    return {"kind": kind, "key": key, "name": name, "url": url}
