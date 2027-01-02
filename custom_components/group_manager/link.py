"""Keep the lights of a hybrid group together, also when a remote controls a part directly.

A remote that is bound to a native group, or to one light, does not ask Home
Assistant. Only that part of the hybrid group then switches. For a group that the
user turned this on for, the part is a leader: its changes go to the other members.

What Home Assistant did is found by the context of the state. An entity keeps the
context of a command for some seconds, so a state against the command is a remote:
* the command also reached the other members (the hybrid group), or it is a scene:
  nothing to do;
* the command was for the leader alone: the others follow.
The commands of the link have contexts of their own, and never lead.
"""

from __future__ import annotations

from collections import OrderedDict, deque
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
import logging
import time
from typing import Any

from homeassistant.const import (
    ATTR_ENTITY_ID,
    EVENT_CALL_SERVICE,
    STATE_OFF,
    STATE_ON,
)
from homeassistant.core import (
    CALLBACK_TYPE,
    Context,
    Event,
    EventStateChangedData,
    HomeAssistant,
    State,
    callback,
)
from homeassistant.helpers.event import async_call_later, async_track_state_change_event
from homeassistant.helpers.storage import Store
from homeassistant.helpers.target import TargetSelection, async_extract_referenced_entity_ids

from .const import DOMAIN, GROUP_DOMAINS, MECHANISM_NATIVE, SOURCE_HELPER, SOURCE_OWN
from .helpers_flow import ERR_INVALID, ERR_NOT_FOUND, HelperError
from .integration import device_kinds
from .model import Control, Group
from .sources import WARNING_OTHER_MEMBERS

_LOGGER = logging.getLogger(__name__)

_STORAGE_VERSION = 1
# remotes that control their targets without Home Assistant
# the groups that can be kept together: the ones that this page makes
_SOURCES = frozenset({SOURCE_HELPER, SOURCE_OWN})

_COPY_DELAY = 0.3  # seconds between two copies while a button is held
_ALL_ON_DELAY = 1.0  # after this, most of the lights of a native group are enough
_REMEMBER = 2.0  # seconds that a state of a member can be older than the last command
_CONTEXTS = 200  # contexts to remember

_VERBS = {"turn_on": STATE_ON, "turn_off": STATE_OFF, "toggle": None}
_TARGET_KEYS = ("entity_id", "device_id", "area_id", "floor_id", "label_id")
_LOOK = ("brightness", "color_mode", "color_temp_kelvin", "hs_color")
_COLOR_MODES = frozenset({"hs", "xy", "rgb", "rgbw", "rgbww"})
_NO_DIM = frozenset({"onoff", "unknown"})


@dataclass(slots=True)
class Link:
    """The parts of one group."""

    group_id: str
    entry_id: str
    entity_id: str | None
    members: list[str]
    leaders: list[str]
    native: dict[str, list[str]]  # the lights in each member that is a native group

    def followers(self, leader: str) -> list[str]:
        """All other members, but not the ones that are in the leader too."""
        inside = {leader, *self.native.get(leader, ())}
        return [m for m in self.members if m not in inside]


@dataclass(slots=True)
class _Call:
    """What commands with one context asked for."""

    entities: set[str] = field(default_factory=set)
    wanted: dict[str, str | None] = field(default_factory=dict)  # by entity; None for toggle
    scene: bool = False


@dataclass(slots=True)
class _Pending:
    """A change of a leader that is not copied yet."""

    context: Context
    turned: bool  # on or off, not only another brightness or color
    since: float
    unsub: CALLBACK_TYPE | None = None


class GroupLinks:
    """Copies what a leader does to the other members of its group."""

    def __init__(
        self,
        hass: HomeAssistant,
        *,
        groups: Callable[[], Iterable[Group]],
        controls: Callable[[], Iterable[Control]],
    ) -> None:
        """Ask the index for the groups, and for the remotes that control them directly."""
        self.hass = hass
        self._groups = groups
        self._controls = controls
        self._store: Store[dict[str, Any]] = Store(hass, _STORAGE_VERSION, f"{DOMAIN}.link")
        # by config entry of the group: {enabled, leaders}; no leaders: Group Manager finds them
        self._records: dict[str, dict[str, Any]] = {}
        self._links: list[Link] = []
        self._followed: frozenset[str] | None = None
        self._unsub_states: CALLBACK_TYPE | None = None
        self._unsub_calls: CALLBACK_TYPE | None = None
        self._calls: OrderedDict[str, _Call] = OrderedDict()
        self._own: OrderedDict[str, str] = OrderedDict()  # what a command of the link asked for
        self._pending: dict[tuple[str, str], _Pending] = {}
        self._sent: dict[str, tuple[str, float]] = {}  # the last command to each member
        self._log: deque[dict[str, Any]] = deque(maxlen=50)

    async def async_load(self) -> None:
        """Read which groups to keep together."""
        self._records = (await self._store.async_load() or {}).get("groups", {})

    # ---- for the panel ----

    @callback
    def snapshot(
        self, groups: Iterable[Group], controls: Iterable[Control]
    ) -> dict[str, dict[str, Any]]:
        """Each group that has a leader, or can have one, by the id of the group."""
        found = {}
        groups = list(groups)
        direct = _direct(controls)
        for group in groups:
            if group.source not in _SOURCES or group.entry_id is None or len(group.members) < 2:
                continue
            record = self._records.get(group.entry_id, {})
            link = _link(group, groups, direct, record.get("leaders"))
            found[group.id] = {
                "enabled": bool(record.get("enabled")) and bool(link.leaders),
                "leaders": link.leaders,
                "chosen": bool(record.get("leaders")),
            }
        return found

    async def async_set(
        self, group_id: str, enabled: bool, leaders: list[str] | None = None
    ) -> None:
        """Keep a group together, or stop it. No leaders: Group Manager finds them."""
        group = next((g for g in self._groups() if g.id == group_id), None)
        if group is None or group.source not in _SOURCES or group.entry_id is None:
            raise HelperError(ERR_NOT_FOUND, "This group does not exist any more")
        members = {m.entity_id for m in group.members}
        if leaders and not members.issuperset(leaders):
            raise HelperError(ERR_INVALID, "A leading light must be a member of the group")
        if enabled and not _link(group, self._groups(), _direct(self._controls()), leaders).leaders:
            raise HelperError(ERR_INVALID, "Select a leading light")
        known = {g.entry_id for g in self._groups() if g.source in _SOURCES}
        self._records = {key: r for key, r in self._records.items() if key in known}
        self._records[group.entry_id] = {"enabled": enabled, "leaders": leaders or None}
        await self._store.async_save({"groups": self._records})
        self.async_update()

    async def async_move(self, old: str, new: str) -> None:
        """The group has another id now."""
        if (record := self._records.pop(old, None)) is not None:
            self._records[new] = record
            await self._store.async_save({"groups": self._records})
        self.async_update()

    async def async_rename(self, ids: dict[str, str]) -> None:
        """Other lights are in the place of these, also as a leader."""
        changed = False
        for record in self._records.values():
            leaders = [ids.get(e, e) for e in record.get("leaders") or []]
            if leaders != (record.get("leaders") or []):
                record["leaders"] = leaders
                changed = True
        if changed:
            await self._store.async_save({"groups": self._records})
        self.async_update()

    @callback
    def diagnostics(self) -> dict[str, Any]:
        """The records, and the last decisions."""
        return {"groups": self._records, "last": list(self._log)}

    # ---- follow the leaders ----

    @callback
    def async_update(self) -> None:
        """The groups or their members can be different: follow what is there now."""
        enabled = {key for key, r in self._records.items() if r.get("enabled")}
        groups = list(self._groups()) if enabled else []
        direct = _direct(self._controls()) if enabled else set()
        self._links = [
            link
            for g in groups
            if g.source in _SOURCES
            and g.entry_id in enabled
            and (link := _link(g, groups, direct, self._records[g.entry_id].get("leaders"))).leaders
        ]
        followed = frozenset(
            entity
            for link in self._links
            for leader in link.leaders
            for entity in (leader, *link.native.get(leader, ()))
        )
        if followed == self._followed:
            return
        self._unfollow()
        self._followed = followed
        if followed:
            self._unsub_states = async_track_state_change_event(self.hass, followed, self._on_state)
            self._unsub_calls = self.hass.bus.async_listen(EVENT_CALL_SERVICE, self._on_call)

    @callback
    def async_stop(self) -> None:
        """Stop following."""
        self._unfollow()
        self._links = []
        for pending in self._pending.values():
            if pending.unsub:
                pending.unsub()
        self._pending.clear()

    @callback
    def _unfollow(self) -> None:
        for unsub in (self._unsub_states, self._unsub_calls):
            if unsub:
                unsub()
        self._unsub_states = self._unsub_calls = self._followed = None

    @callback
    def _on_call(self, event: Event) -> None:
        """Remember what each command asks for."""
        domain, service = event.data.get("domain"), str(event.data.get("service"))
        data = event.data.get("service_data") or {}
        scene = domain == "scene"
        if event.context.id in self._own or not (
            scene or (domain in (*GROUP_DOMAINS, "homeassistant") and service in _VERBS)
        ):
            return
        call = self._calls.setdefault(event.context.id, _Call())
        self._calls.move_to_end(event.context.id)
        while len(self._calls) > _CONTEXTS:
            self._calls.popitem(last=False)
        if scene:
            call.scene = True
            return
        entities = _targets(self.hass, data)
        wanted = _VERBS[service]
        if wanted == STATE_ON and 0 in (data.get("brightness"), data.get("brightness_pct")):
            wanted = STATE_OFF
        call.entities |= entities
        call.wanted |= dict.fromkeys(entities, wanted)

    @callback
    def _on_state(self, event: Event[EventStateChangedData]) -> None:
        entity_id, old, new = (event.data[k] for k in ("entity_id", "old_state", "new_state"))
        for link in self._links:
            for leader in link.leaders:
                key = (link.entry_id, leader)
                if entity_id == leader:
                    if _is_known(old) and _is_known(new):
                        self._changed(link, leader, old, new)
                elif (
                    entity_id in link.native.get(leader, ())
                    and (pending := self._pending.get(key))
                    and pending.turned
                ):
                    # a group that turned on waits for its lights
                    self._decide(link, leader)

    @callback
    def _changed(self, link: Link, leader: str, old: State, new: State) -> None:
        turned = old.state != new.state
        if not turned and (
            new.state == STATE_OFF
            or all(old.attributes.get(k) == new.attributes.get(k) for k in _LOOK)
        ):
            return
        key = (link.entry_id, leader)
        before = self._pending.get(key)
        if before and not turned:
            before.context = before.context if before.turned else new.context
            return  # it is copied with what waits
        if before and before.unsub:
            before.unsub()
        pending = self._pending[key] = _Pending(new.context, turned, time.monotonic())
        # what Home Assistant does can need a moment, until all its commands are known
        if turned and new.context.id not in self._calls:
            self._decide(link, leader)
        else:
            self._later(pending, key, _COPY_DELAY)

    @callback
    def _later(self, pending: _Pending, key: tuple[str, str], delay: float) -> None:
        if pending.unsub:
            pending.unsub()

        @callback
        def _now(_now: Any) -> None:
            pending.unsub = None
            link = next((x for x in self._links if x.entry_id == key[0]), None)
            if link is None or key[1] not in link.leaders:
                self._pending.pop(key, None)
            elif self._pending.get(key) is pending:
                self._decide(link, key[1])

        pending.unsub = async_call_later(self.hass, delay, _now)

    @callback
    def _decide(self, link: Link, leader: str) -> None:
        """Copy the state that the leader has now, if it is not Home Assistant's own work."""
        key = (link.entry_id, leader)
        pending = self._pending[key]
        state = self.hass.states.get(leader)
        if not _is_known(state):
            self._done(key)
            return
        followers = link.followers(leader)
        if reason := self._not_ours(link, leader, followers, state, pending.context):
            self._note(leader, state, reason)
            self._done(key)
            return
        if pending.turned and state.state == STATE_ON and not self._is_on(link, leader, pending):
            waited = time.monotonic() - pending.since
            if waited < _ALL_ON_DELAY:
                self._later(pending, key, _ALL_ON_DELAY - waited + 0.01)
            elif pending.unsub:
                pending.unsub()
                pending.unsub = None
            return  # it stays: more of the lights can turn on
        self._done(key)
        self._copy(followers, leader, state, turned=pending.turned)

    @callback
    def _done(self, key: tuple[str, str]) -> None:
        if (pending := self._pending.pop(key, None)) and pending.unsub:
            pending.unsub()

    @callback
    def _is_on(self, link: Link, leader: str, pending: _Pending) -> bool:
        """The group is on, not only one of its lights."""
        states = [s for e in link.native.get(leader, ()) if _is_known(s := self.hass.states.get(e))]
        if not states:
            return True
        lit = sum(s.state == STATE_ON for s in states)
        if time.monotonic() - pending.since < _ALL_ON_DELAY:
            return lit == len(states)
        return lit * 2 > len(states)

    @callback
    def _not_ours(
        self, link: Link, leader: str, followers: list[str], state: State, context: Context
    ) -> str:
        """Why this change does not lead; empty if it does."""
        if wanted := self._own.get(context.id):
            return "own command" if wanted == state.state else ""
        if (call := self._calls.get(context.id)) is None:
            return ""
        if call.scene:
            return "scene"
        if not call.entities & {link.entity_id, *followers}:
            return ""  # for the leader alone
        wanted = call.wanted.get(leader) or call.wanted.get(link.entity_id or "")
        if wanted and wanted != state.state:
            return ""  # against the command: a remote
        return "command for the group"

    @callback
    def _copy(self, followers: list[str], leader: str, state: State, *, turned: bool) -> None:
        now = time.monotonic()
        context = Context()
        self._own[context.id] = state.state
        while len(self._own) > _CONTEXTS:
            self._own.popitem(last=False)
        calls: dict[tuple[str, str], list[str]] = {}
        for entity_id in followers:
            if not _is_known(member := self.hass.states.get(entity_id)):
                continue
            sent, at = self._sent.get(entity_id, ("", 0.0))
            is_now = sent if sent and now - at < _REMEMBER else member.state
            domain = entity_id.split(".", 1)[0]
            if state.state == STATE_OFF:
                if is_now != STATE_OFF:
                    calls.setdefault((domain, "turn_off"), []).append(entity_id)
            elif (turned and is_now != STATE_ON) or (
                is_now == STATE_ON and _looks_different(state, member)
            ):
                # another brightness never turns on a light that is off
                calls.setdefault((domain, "turn_on"), []).append(entity_id)
        self._note(leader, state, "copied", [e for ids in calls.values() for e in ids])
        for (domain, service), entity_ids in calls.items():
            for entity_id in entity_ids:
                self._sent[entity_id] = (state.state, now)
            data: dict[str, Any] = {ATTR_ENTITY_ID: entity_ids}
            if domain == "light" and service == "turn_on":
                data |= _look(state)  # each light ignores what it does not have
            self.hass.async_create_task(
                self._async_call(domain, service, data, context), "group_manager link"
            )

    async def _async_call(
        self, domain: str, service: str, data: dict[str, Any], context: Context
    ) -> None:
        try:
            await self.hass.services.async_call(
                domain, service, data, blocking=True, context=context
            )
        except Exception as err:
            _LOGGER.warning("Could not keep %s together: %s", data[ATTR_ENTITY_ID], err)

    @callback
    def _note(self, leader: str, state: State, what: str, to: Iterable[str] = ()) -> None:
        self._log.append(
            {
                "at": state.last_updated.isoformat(),
                "leader": leader,
                "state": state.state,
                "result": what,
                "to": list(to),
            }
        )


def _is_known(state: State | None) -> bool:
    return state is not None and state.state in (STATE_ON, STATE_OFF)


def _direct(controls: Iterable[Control]) -> set[str]:
    """What remotes control without Home Assistant."""
    direct = device_kinds()
    return {e for c in controls if c.kind in direct and not c.warning for e in c.does}


def _link(
    group: Group, groups: Iterable[Group], direct: set[str], chosen: list[str] | None
) -> Link:
    members = [m.entity_id for m in group.members]
    native = {
        g.entity_id: [m.entity_id for m in g.members]
        for g in groups
        if g.entity_id in members
        and g.mechanism == MECHANISM_NATIVE
        # some of its lights are not known, so it is on when it says so
        and WARNING_OTHER_MEMBERS not in g.warnings
    }
    all_native = {g.entity_id for g in groups if g.mechanism == MECHANISM_NATIVE}
    leaders = [m for m in members if m in (chosen or ())] or [
        m for m in members if m in all_native or m in direct
    ]
    link = Link(group.id, group.entry_id or "", group.entity_id, members, leaders, native)
    # a group of leaders only has nothing to follow, if they are the same lights
    link.leaders = [leader for leader in leaders if link.followers(leader)]
    return link


@callback
def _targets(hass: HomeAssistant, data: Mapping[str, Any]) -> set[str]:
    """The entities of a command, also through areas, devices and labels."""
    selection = {k: data[k] for k in _TARGET_KEYS if data.get(k)}
    if not selection:
        return set()
    if selection.get("entity_id") == "all":
        return set(hass.states.async_entity_ids(GROUP_DOMAINS))
    found = async_extract_referenced_entity_ids(
        hass, TargetSelection(selection), expand_group=False
    )
    return found.referenced | found.indirectly_referenced


def _look(state: State) -> dict[str, Any]:
    """Brightness and color, as light.turn_on takes them."""
    look: dict[str, Any] = {}
    get = state.attributes.get
    if get("brightness"):
        look["brightness"] = get("brightness")
    if get("color_mode") == "color_temp" and get("color_temp_kelvin"):
        look["color_temp_kelvin"] = get("color_temp_kelvin")
    elif get("color_mode") in _COLOR_MODES and get("hs_color"):
        look["hs_color"] = list(get("hs_color"))
    return look


def _looks_different(leader: State, member: State) -> bool:
    """The member can have the brightness or color of the leader, but does not."""
    look = _look(leader)
    modes = set(member.attributes.get("supported_color_modes") or ())
    for key, possible, tolerance in (
        ("brightness", modes - _NO_DIM, 2),
        ("color_temp_kelvin", modes & {"color_temp"}, 50),
    ):
        if (
            possible
            and key in look
            and abs(look[key] - (member.attributes.get(key) or 0)) > tolerance
        ):
            return True
    if (color := look.get("hs_color")) and modes & _COLOR_MODES:
        now = member.attributes.get("hs_color") or (0, -99)
        hue = abs(color[0] - now[0]) % 360
        return (color[1] > 5 and min(hue, 360 - hue) > 3) or abs(color[1] - now[1]) > 3
    return False
