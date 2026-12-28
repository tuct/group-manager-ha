"""What controls each light, switch and group: automations, scripts, and remotes.

One reader for each place a remote can be tied to a light. A reader only
reads: changes are made where the binding is. A reader that fails is logged
and reported (index.py); the others still count.

* AutomationReader: the automations and scripts that are loaded.
* BilresaReader: the bindings of the IKEA BILRESA integration (HACS).
* DeconzReader: the rules in the deCONZ gateway, which Phoscon makes.
* Z2mReader: the Zigbee bindings that Zigbee2MQTT publishes.
* ZhaReader: the Zigbee bindings of a ZHA remote. ZHA does not know them, so
  the remote is asked, and only when the user wants it: it must be awake.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Iterable, Iterator
import json
import logging
import re
from typing import Any, Protocol

from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.helpers.storage import Store
from homeassistant.helpers.target import TargetSelection, async_extract_referenced_entity_ids
from homeassistant.util import dt as dt_util

from .const import DOMAIN, GROUP_DOMAINS
from .model import Z2M_ID_PREFIX, Control, device_entities, device_name, entity_name
from .sources.deconz import group_entity, light_entity, loaded_hubs
from .sources.z2m import GROUP_ID_PREFIX, MQTT_DOMAIN, Z2mSource
from .sources.zha import ZHA_DOMAIN, ZIGBEE_CONNECTION
from .suggestions import (
    CONDITIONS,
    NESTED,
    Resolver,
    actions_of,
    as_list,
    loaded_configurations,
    make_resolver,
)

_LOGGER = logging.getLogger(__name__)

WARNING_REMOTE_MISSING = "remote_missing"

_ON_OFF = frozenset({"turn_on", "turn_off", "toggle"})
_TARGET_KEYS = ("entity_id", "device_id", "area_id", "floor_id", "label_id")
_DEVICE_ID = re.compile(r"\b[0-9a-f]{32}\b")
_ENTITY_ID = re.compile(rf"\b(?:{'|'.join(GROUP_DOMAINS)})\.[a-z0-9_]+\b")
_EVENT_ENTITY_ID = re.compile(r"\bevent\.[a-z0-9_]+\b")


class Reader(Protocol):
    """One place that ties remotes or automations to lights."""

    name: str

    def controls(self, hass: HomeAssistant) -> list[Control]:
        """What this reader knows now (in the event loop)."""


# ---- automations and scripts ----


class AutomationReader:
    """The automations and scripts that switch or dim something."""

    name = "controls_automation"

    @callback
    def controls(self, hass: HomeAssistant) -> list[Control]:
        """One control per automation; a second one for what its templates select."""
        resolver = make_resolver(hass)
        found = []
        for entity_id, config, edit_url in loaded_configurations(hass):
            try:
                fixed, selected = _targets(hass, actions_of(config), resolver)
                trigger = _trigger(hass, config)
            except Exception:
                _LOGGER.exception("Could not read what %s controls", entity_id)
                continue
            for targets, certain in ((fixed, True), (selected - fixed, False)):
                if targets:
                    found.append(
                        Control(
                            id=entity_id if certain else f"{entity_id}:template",
                            kind=entity_id.split(".", 1)[0],
                            name=entity_name(hass, entity_id),
                            targets=sorted(targets),
                            trigger=trigger,
                            certain=certain,
                            entity_id=entity_id,
                            edit_url=edit_url,
                        )
                    )
        return found


def _steps(step: Any) -> Iterator[dict[str, Any]]:
    """Every action, in every branch, that is not disabled."""
    if isinstance(step, list):
        for inner in step:
            yield from _steps(inner)
        return
    if not isinstance(step, dict) or step.get("enabled", True) is not True:
        return
    if any(key in step for key in CONDITIONS):
        return
    if any(key in step for key in ("action", "service", "device_id")):
        yield step
        return
    for key in NESTED:
        yield from _steps(step.get(key))


def _targets(hass: HomeAssistant, actions: Any, resolver: Resolver) -> tuple[set[str], set[str]]:
    """The lights and switches these actions name, and the ones named in templates."""
    fixed: set[str] = set()
    selected: set[str] = set()
    for step in _steps(actions):
        name = step.get("action") or step.get("service")
        if isinstance(name, str):
            domain, _, verb = name.partition(".")
            if domain == "homeassistant" and (verb in _ON_OFF or "{" in verb):
                domains = GROUP_DOMAINS
            elif domain in GROUP_DOMAINS:
                domains = (domain,)
            else:
                continue
            places = [step, step.get("target"), step.get("data")]
        elif step.get("domain") in GROUP_DOMAINS:
            # a device action: the device is where the entity is, not a target of its own
            domains = (step["domain"],)
            places = [{"entity_id": step.get("entity_id")}]
        else:
            continue
        for place in places:
            in_fixed, in_template = _place(hass, place, resolver, domains)
            fixed |= {e for e in in_fixed if e.split(".", 1)[0] in domains}
            selected |= {e for e in in_template if e.split(".", 1)[0] in domains}
    return fixed, selected


def _place(
    hass: HomeAssistant, place: Any, resolver: Resolver, domains: tuple[str, ...]
) -> tuple[set[str], set[str]]:
    """The entities in one target: fixed ones, and the ones a template can select."""
    if isinstance(place, str):
        return set(), _in_template(place, resolver)
    if not isinstance(place, dict):
        return set(), set()
    fixed: set[str] = set()
    selected: set[str] = set()
    groupings: dict[str, list[str]] = {}
    for key in _TARGET_KEYS:
        for value in as_list(place.get(key)):
            if not isinstance(value, str):
                continue
            if "{" in value:
                selected |= _in_template(value, resolver)
            elif value == "all" and key == "entity_id":
                fixed.update(hass.states.async_entity_ids(domains))
            elif key == "entity_id":
                parts = (resolver.entity(part.strip()) for part in value.split(","))
                fixed.update(part for part in parts if part)
            else:
                groupings.setdefault(key, []).append(value)
    if groupings:
        found = async_extract_referenced_entity_ids(
            hass, TargetSelection(groupings), expand_group=False
        )
        fixed |= found.referenced | found.indirectly_referenced
    return fixed, selected


def _in_template(text: str, resolver: Resolver) -> set[str]:
    """The entities, and the devices' entities, that a template names."""
    found = {e for e in map(resolver.entity, _ENTITY_ID.findall(text)) if e}
    for key in _DEVICE_ID.findall(text):  # a device's id, or an entity's registry id
        if (entity_id := resolver.entity(key)) is not None:
            found.add(entity_id)
        else:
            found.update(resolver.device(key))
    return found


def _trigger(hass: HomeAssistant, config: dict[str, Any]) -> str:
    """The names of the devices whose buttons or states trigger an automation."""
    devices = dr.async_get(hass)
    entities = er.async_get(hass)
    names: dict[str, None] = {}  # a set that keeps the order
    for trigger in as_list(config.get("triggers", config.get("trigger"))):
        if not isinstance(trigger, dict) or trigger.get("enabled", True) is not True:
            continue
        data = trigger.get("event_data")
        ids = [trigger.get("device_id"), data.get("device_id") if isinstance(data, dict) else None]
        for entity_id in _EVENT_ENTITY_ID.findall(json.dumps(trigger, default=str)):
            if (entry := entities.async_get(entity_id)) is None:
                continue
            if entry.device_id:
                ids.append(entry.device_id)
            else:
                names[entity_name(hass, entity_id)] = None
        for device_id in ids:
            if isinstance(device_id, str) and (device := devices.async_get(device_id)):
                names[device_name(device)] = None
    return ", ".join(names)


# ---- IKEA BILRESA ----

BILRESA_DOMAIN = "ikea_bilresa"
_MATTER_DOMAIN = "matter"
_BILRESA_TARGETS = (
    "target",
    "click_target",
    "double_press_target",
    "triple_press_target",
    "hold_target",
)
_MATTER_NODE = re.compile(r"^deviceid_[0-9A-F]{16}-([0-9A-F]{16})-")


class BilresaReader:
    """The bindings of the IKEA BILRESA integration: one subentry per channel or button."""

    name = "controls_bilresa"

    @callback
    def controls(self, hass: HomeAssistant) -> list[Control]:
        """One control per binding that has a light or a switch."""
        remotes = _matter_nodes(hass)
        registry = er.async_get(hass)
        found = []
        for entry in hass.config_entries.async_loaded_entries(BILRESA_DOMAIN):
            for subentry in entry.subentries.values():
                if subentry.subentry_type != "binding":
                    continue
                data = subentry.data
                targets = {
                    target
                    for key in _BILRESA_TARGETS
                    if isinstance(target := data.get(key), str)
                    and target.split(".", 1)[0] in GROUP_DOMAINS
                    and (registry.async_get(target) or hass.states.get(target))
                }
                if not targets:
                    continue
                if endpoint := data.get("endpoint"):
                    detail = f"Button {endpoint}"
                else:
                    detail = f"Channel {data.get('channel')}"
                remote = remotes.get(str(data.get("node_id"))) if remotes else None
                found.append(
                    Control(
                        id=f"bilresa:{subentry.subentry_id}",
                        kind="bilresa",
                        # the title has the remote's name and the button
                        name=device_name(remote) if remote else subentry.title,
                        targets=sorted(targets),
                        detail=detail if remote else "",
                        # with no Matter device at all, Matter itself is not ready
                        warning=WARNING_REMOTE_MISSING if remotes and not remote else None,
                        edit_url=f"/{BILRESA_DOMAIN.replace('_', '-')}",
                    )
                )
        return found


@callback
def _matter_nodes(hass: HomeAssistant) -> dict[str, dr.DeviceEntry]:
    """The Matter devices by node id."""
    registry = dr.async_get(hass)
    nodes: dict[str, dr.DeviceEntry] = {}
    for entry in hass.config_entries.async_entries(_MATTER_DOMAIN):
        for device in dr.async_entries_for_config_entry(registry, entry.entry_id):
            for identifier in device.identifiers:
                if identifier[0] == _MATTER_DOMAIN and (
                    match := _MATTER_NODE.match(str(identifier[1]))
                ):
                    nodes.setdefault(str(int(match[1], 16)), device)
    return nodes


# ---- deCONZ rules ----

_DECONZ_TIMEOUT = 10  # seconds
_SENSOR = re.compile(r"^/sensors/([^/]+)/state/(\w+)$")
_ACTED_ON = re.compile(r"^/(groups|lights)/([^/]+)(?:/|$)")
# the states that a press or a turn changes; the other conditions of the rule only limit it
_PRESSED = frozenset({"buttonevent", "gesture", "angle", "expectedrotation"})


class DeconzReader:
    """The rules in each deCONZ gateway. deCONZ does not tell when they change."""

    name = "controls_deconz"

    def __init__(self) -> None:
        """Nothing is read yet."""
        self._rules: dict[str, dict[str, Any]] = {}  # by bridge id
        self._error: Exception | None = None

    async def async_refresh(self, hass: HomeAssistant) -> bool:
        """Ask each gateway for its rules; True if something is different."""
        before = (self._rules, repr(self._error))
        rules: dict[str, dict[str, Any]] = {}
        error: Exception | None = None
        for hub in loaded_hubs(hass):
            try:
                async with asyncio.timeout(_DECONZ_TIMEOUT):
                    answer = await hub.api.request("get", "/rules")
                rules[hub.bridgeid] = answer if isinstance(answer, dict) else {}
            except Exception as err:
                # not the message: it can have the address with the API key
                _LOGGER.warning("Could not read the rules of deCONZ: %s", type(err).__name__)
                error = HomeAssistantError(f"deCONZ did not answer ({type(err).__name__})")
                if hub.bridgeid in self._rules:
                    rules[hub.bridgeid] = self._rules[hub.bridgeid]
        self._rules, self._error = rules, error
        return before != (rules, repr(error))

    @callback
    def controls(self, hass: HomeAssistant) -> list[Control]:
        """One control per remote and target, with the buttons."""
        if self._error is not None and not self._rules:
            raise self._error
        registry = er.async_get(hass)
        found: dict[str, Control] = {}
        buttons: dict[str, set[int]] = {}
        for hub in loaded_hubs(hass):
            for rule_id, rule in self._rules.get(hub.bridgeid, {}).items():
                if not isinstance(rule, dict) or rule.get("status", "enabled") != "enabled":
                    continue
                targets = _rule_targets(registry, hub, rule)
                sensors = _rule_sensors(hub, rule)
                if not sensors:  # a schedule
                    sensors = {"": (str(rule.get("name") or f"Rule {rule_id}"), set())}
                for sensor, (name, pressed) in sensors.items():
                    for target in targets:
                        key = f"deconz:{hub.bridgeid}:{sensor or f'rule{rule_id}'}:{target}"
                        found.setdefault(key, Control(key, "deconz", name, [target]))
                        buttons.setdefault(key, set()).update(pressed)
        for key, pressed in buttons.items():
            if pressed:
                word = "Button" if len(pressed) == 1 else "Buttons"
                found[key].detail = f"{word} {', '.join(map(str, sorted(pressed)))}"
        return list(found.values())


def _rule_targets(registry: er.EntityRegistry, hub: Any, rule: dict[str, Any]) -> set[str]:
    """The entities of the groups and lights a rule changes."""
    targets = set()
    for action in rule.get("actions") or []:
        if not (match := _ACTED_ON.match(str(action.get("address", "")))):
            continue
        if match[1] == "groups":
            group = hub.api.groups.get(match[2])
            entity_id = group_entity(registry, hub, group) if group else None
        else:
            light = hub.api.lights.lights.get(match[2])
            entity_id = light_entity(registry, light) if light else None
        if entity_id:
            targets.add(entity_id)
    return targets


def _rule_sensors(hub: Any, rule: dict[str, Any]) -> dict[str, tuple[str, set[int]]]:
    """The remotes (or motion sensors) that start a rule: their name and buttons, by id."""
    pressed: dict[str, set[int]] = {}
    others: dict[str, set[int]] = {}
    for condition in rule.get("conditions") or []:
        if not (match := _SENSOR.match(str(condition.get("address", "")))):
            continue
        sensor_id, state = match[1], match[2]
        if state not in _PRESSED:
            if state != "lastupdated":
                others.setdefault(sensor_id, set())
            continue
        numbers = pressed.setdefault(sensor_id, set())
        value = str(condition.get("value", ""))
        if state == "buttonevent" and value.isdigit() and int(value) >= 1000:
            numbers.add(int(value) // 1000)  # 2001 is button 2, held
    result = {}
    for sensor_id, numbers in (pressed or others).items():
        sensor = hub.api.sensors.get(sensor_id)
        if sensor is not None and getattr(sensor, "type", "") != "Daylight":
            result[sensor_id] = (str(sensor.name), numbers)
    return result


# ---- Zigbee bindings: Zigbee2MQTT and ZHA ----


class Z2mReader:
    """The bindings Zigbee2MQTT publishes with its devices."""

    name = "controls_z2m"

    # the clusters that control a light or switch; the others only report
    _CLUSTERS = frozenset({"genOnOff", "genLevelCtrl", "lightingColorCtrl", "genScenes"})

    def __init__(self, source: Z2mSource) -> None:
        """The source follows the topic."""
        self._source = source

    @callback
    def controls(self, hass: HomeAssistant) -> list[Control]:
        """One control per device that is bound to a group, light or switch."""
        found = []
        for device in self._source.bound:
            targets: set[str] = set()
            for binding in device["bindings"]:
                target = binding.get("target") or {}
                if binding.get("cluster") not in self._CLUSTERS:
                    continue
                if target.get("type") == "group":
                    key = f"{GROUP_ID_PREFIX}{target.get('id')}"
                else:  # the coordinator has no lights or switches, so it adds none
                    key = f"{Z2M_ID_PREFIX}{target.get('ieee_address')}"
                targets.update(_device_targets(hass, identifiers={(MQTT_DOMAIN, key)}))
            if targets:
                found.append(
                    Control(
                        id=f"z2m:{device['ieee_address']}",
                        kind="z2m",
                        name=device["name"],
                        targets=sorted(targets),
                    )
                )
        return found


@callback
def _device_targets(hass: HomeAssistant, **lookup: Any) -> list[str]:
    """The lights and switches of the device with this identifier or connection."""
    devices = dr.async_get(hass).async_get_devices(**lookup)
    return device_entities(hass, devices[0].id, GROUP_DOMAINS) if devices else []


_STORAGE_VERSION = 1
_ZHA_TIMEOUT = 30  # seconds to press a button on the remote
_ZHA_RETRY = 0.5  # seconds between two tries
_ADDRESS_GROUP = 1  # a binding to a group; 3 is a binding to a device


class ReadError(HomeAssistantError):
    """A remote's bindings could not be read; the message is for the user."""

    def __init__(self, code: str, message: str) -> None:
        """The code is for the panel."""
        super().__init__(message)
        self.code = code


def _zha_device_proxy(hass: HomeAssistant, device_id: str) -> Any:
    """ZHA's proxy of a device; imported here, so Group Manager loads without ZHA."""
    from homeassistant.components.zha.helpers import (  # noqa: PLC0415
        async_get_zha_device_proxy,
    )

    return async_get_zha_device_proxy(hass, device_id)


class ZhaReader:
    """The bindings of ZHA remotes, as each remote sent them when it was asked last."""

    name = "controls_zha"

    # on/off, level, color, scenes
    _CLUSTERS = frozenset({0x0006, 0x0008, 0x0300, 0x0005})

    def __init__(
        self,
        hass: HomeAssistant,
        device_proxy: Callable[[HomeAssistant, str], Any] = _zha_device_proxy,
    ) -> None:
        """The device proxy comes from ZHA; the tests hand in their own."""
        self._device_proxy = device_proxy
        self._store: Store[dict[str, Any]] = Store(hass, _STORAGE_VERSION, f"{DOMAIN}.zha_bindings")
        # by the remote's address: {read_at, groups: [id], devices: [address]}
        self._read: dict[str, dict[str, Any]] = {}

    async def async_load(self) -> None:
        """The bindings read before."""
        self._read = await self._store.async_load() or {}

    async def async_read(self, hass: HomeAssistant, device_id: str) -> int:
        """Ask a remote for its binding table; the number of targets it controls."""
        device = dr.async_get(hass).async_get(device_id)
        ieee = _zigbee_address(device) if device else None
        if ieee is None or not hass.config_entries.async_loaded_entries(ZHA_DOMAIN):
            raise ReadError("not_found", "ZHA does not have this device.")
        try:
            zdo = self._device_proxy(hass, device_id).device.device.zdo
        except (KeyError, ValueError, StopIteration) as err:
            raise ReadError("not_found", "ZHA does not have this device.") from err
        table = await self._table(zdo)
        groups: set[int] = set()
        devices: set[str] = set()
        for binding in table:
            if int(binding.ClusterId) not in self._CLUSTERS:
                continue
            target = binding.DstAddress
            if int(target.addrmode) == _ADDRESS_GROUP:
                groups.add(int(target.nwk))
            else:
                devices.add(str(target.ieee))
        self._read[ieee] = {
            "read_at": dt_util.utcnow().isoformat(),
            "groups": sorted(groups),
            "devices": sorted(devices),
        }
        await self._store.async_save(self._read)
        return len(self._found(hass, self._read[ieee]))

    async def _table(self, zdo: Any) -> list[Any]:
        """All pages of the table. A remote sleeps, so ask until it answers or time is up."""
        table: list[Any] = []
        try:
            async with asyncio.timeout(_ZHA_TIMEOUT):
                while True:
                    try:
                        status, total, _start, page = await zdo.Mgmt_Bind_req(len(table))
                    except Exception as err:
                        # zigpy's errors, which are not known here: no answer yet
                        _LOGGER.debug("No answer to the binding table request: %r", err)
                        await asyncio.sleep(_ZHA_RETRY)
                        continue
                    if int(status) != 0:
                        raise ReadError("not_supported", "This device does not share its bindings.")
                    table += page
                    if not page or len(table) >= int(total):
                        return table
        except TimeoutError as err:
            raise ReadError(
                "no_answer",
                "The device did not answer. Press a button on it, and try again immediately.",
            ) from err

    @callback
    def controls(self, hass: HomeAssistant) -> list[Control]:
        """One control per remote that was read and is still in ZHA."""
        if not self._read or not hass.config_entries.async_loaded_entries(ZHA_DOMAIN):
            return []
        registry = dr.async_get(hass)
        found = []
        for ieee, read in self._read.items():
            devices = registry.async_get_devices(connections={(ZIGBEE_CONNECTION, ieee)})
            if devices and (targets := self._found(hass, read)):
                found.append(
                    Control(
                        id=f"zha:{ieee}",
                        kind="zha",
                        name=device_name(devices[0]),
                        targets=sorted(targets),
                        read_at=read["read_at"],
                    )
                )
        return found

    @staticmethod
    @callback
    def _found(hass: HomeAssistant, read: dict[str, Any]) -> set[str]:
        """The lights, switches and groups of the addresses in a table."""
        targets: set[str] = set()
        for ieee in read["devices"]:  # the coordinator has no lights or switches
            targets.update(_device_targets(hass, connections={(ZIGBEE_CONNECTION, ieee)}))
        for group_id in read["groups"]:
            targets.update(_zha_group(hass, group_id))
        return targets


@callback
def _zha_group(hass: HomeAssistant, group_id: int) -> Iterable[str]:
    """The entities of a ZHA group: their unique ids are "<domain>_zha_group_0x<id>"."""
    registry = er.async_get(hass)
    for domain in GROUP_DOMAINS:
        unique_id = f"{domain}_zha_group_0x{group_id:04x}"
        if entity_id := registry.async_get_entity_id(domain, ZHA_DOMAIN, unique_id):
            yield entity_id


def _zigbee_address(device: dr.DeviceEntry) -> str | None:
    return next((c[1] for c in device.connections if c[0] == ZIGBEE_CONNECTION), None)
