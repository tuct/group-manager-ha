"""The other entities of a device that is replaced, for example the power sensor of a plug.

Only the ones that something uses count. Home Assistant forgets which device a deleted
entity was of. Two things still tell it:

* its unique id has the address of the same hardware as the one of the light or switch;
* its entity id starts with the one of the light or switch: switch.plug, sensor.plug_power.

The entity in its place has the same unique id without the address, or the same name, or
the same device class. If this is not clear, the user selects one. Nothing here changes
the home.
"""

from __future__ import annotations

from collections.abc import Callable, Collection, Iterable, Mapping
from dataclasses import dataclass, field
import re
from typing import Any

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.util import slugify

from .const import GROUP_DOMAINS

DOMAINS = (
    *GROUP_DOMAINS,
    "binary_sensor",
    "button",
    "event",
    "fan",
    "number",
    "select",
    "sensor",
    "text",
    "update",
)
_KINDS = "|".join(DOMAINS)
ANY_ID = re.compile(rf"(?<![\w.])(?:{_KINDS})\.[a-z0-9_]+(?!\w)")
# the address of a device in a unique id: MAC or IEEE
_ADDRESS = re.compile(
    r"(?<![0-9a-f])(?:(?:[0-9a-f]{2}[:-]){5,7}[0-9a-f]{2}|[0-9a-f]{12,16})(?![0-9a-f])", re.I
)
# of Matter: the network, the node, and the part of a bridge
_MATTER = re.compile(r"[0-9A-F]{16}-[0-9A-F]{16}-[^-]+", re.I)


@dataclass(slots=True)
class Part:
    """One entity of the old device, and what can be in its place."""

    entity_id: str
    name: str
    uses: list[dict[str, Any]]
    options: list[dict[str, str]] = field(default_factory=list)
    to: str = ""  # empty: nothing is clearly the same


@dataclass(slots=True)
class _Old:
    """What is known about an entity of the old device."""

    entity_id: str
    name: str | None = None
    uids: set[tuple[str, str]] = field(
        default_factory=set
    )  # the platform, and the id without the address
    words: set[str] = field(default_factory=set)
    device_class: str | None = None
    sure: bool = False  # it is of this device


def _split(platform: str, unique_id: str) -> tuple[str, str] | None:
    """The address of the device, and the rest of the unique id."""
    found = (_MATTER if platform == "matter" else _ADDRESS).search(unique_id)
    if found is None or not re.sub(r"[0:-]", "", found[0]):
        return None
    return found[0].lower(), unique_id.replace(found[0], "*")


def _word(text: str | None) -> str:
    """power_2 and Power are the same word."""
    return re.sub(r"_\d+$", "", slugify(text)) if text else ""


@callback
def find(
    hass: HomeAssistant,
    old: str,
    new: str,
    uses: Mapping[str, list[dict[str, Any]]],
    mains: Collection[str],
) -> list[Part]:
    """The used entities of the old device, each with its match on the new device.

    mains: all lights and switches, also the ones that are gone.
    """
    registry = er.async_get(hass)
    was, now = registry.async_get(old), registry.async_get(new)
    if now is None or not now.device_id or (was and was.device_id == now.device_id):
        return []
    there = [
        e
        for e in er.async_entries_for_device(registry, now.device_id)
        if e.entity_id != new and e.domain in DOMAINS
    ]
    if was and was.device_id:
        before = _of_device(registry, was, uses)
    else:
        before = _gone(hass, old, uses, mains)
    found = []
    for part in before:
        same = [e for e in there if e.domain == part.entity_id.split(".", 1)[0]]
        match = _match(part, same)
        if match is None and not part.sure:
            continue  # it only has a name that starts in the same way
        found.append(
            Part(
                part.entity_id,
                part.name or (_name(match) if match else part.entity_id),
                uses[part.entity_id],
                [{"entity_id": e.entity_id, "name": _name(e)} for e in same],
                match.entity_id if match else "",
            )
        )
    return sorted(found, key=lambda p: p.entity_id)


def _name(entry: er.RegistryEntry) -> str:
    return entry.name or entry.original_name or entry.entity_id


def _of_device(
    registry: er.EntityRegistry, was: er.RegistryEntry, uses: Collection[str]
) -> Iterable[_Old]:
    """Home Assistant still has the old device."""
    for e in er.async_entries_for_device(registry, was.device_id, True):
        if e.entity_id == was.entity_id or e.entity_id not in uses or e.domain not in DOMAINS:
            continue
        split = _split(e.platform, e.unique_id)
        yield _Old(
            e.entity_id,
            _name(e),
            {(e.platform, split[1])} if split else set(),
            {_word(e.original_name), _word(e.translation_key)} - {""},
            e.original_device_class,
            True,
        )


def _gone(
    hass: HomeAssistant, old: str, uses: Collection[str], mains: Collection[str]
) -> Iterable[_Old]:
    """The old device is gone, so its entities are gone too."""
    registry = er.async_get(hass)
    deleted: dict[str, list[er.DeletedRegistryEntry]] = {}
    for e in registry.deleted_entities.values():
        deleted.setdefault(e.entity_id, []).append(e)
    addresses = {
        (e.platform, split[0])
        for e in deleted.get(old, [])
        if (split := _split(e.platform, e.unique_id))
    }
    stem = old.split(".", 1)[1]
    longer = {x for m in mains if (x := m.split(".", 1)[1]) != stem and x.startswith(f"{stem}_")}
    for entity_id in uses:
        if entity_id == old or entity_id in registry.entities or hass.states.get(entity_id):
            continue
        domain, text = entity_id.split(".", 1)
        # sensor.plug_2_power is of switch.plug_2, and not of switch.plug
        rest = (
            text.removeprefix(f"{stem}_")
            if text.startswith(f"{stem}_")
            and not any(text == x or text.startswith(f"{x}_") for x in longer)
            else ""
        )
        splits = [
            (e, split)
            for e in deleted.get(entity_id, [])
            if (split := _split(e.platform, e.unique_id)) and (e.platform, split[0]) in addresses
        ]
        # lamps often have names that start with the same word
        if not splits and (not rest or domain in GROUP_DOMAINS):
            continue
        name = next((e.name for e, _ in splits if e.name), None)
        yield _Old(
            entity_id,
            name or (_word(rest).replace("_", " ").capitalize() if rest else None),
            {(e.platform, split[1]) for e, split in splits},
            {_word(rest)} - {""},
            sure=bool(splits),
        )


def _match(part: _Old, there: list[er.RegistryEntry]) -> er.RegistryEntry | None:
    """The one that is the same; None if there is none, or more than one."""

    def uid(e: er.RegistryEntry) -> bool:
        split = _split(e.platform, e.unique_id)
        return split is not None and (e.platform, split[1]) in part.uids

    def word(e: er.RegistryEntry) -> bool:
        return bool(part.words & {_word(e.original_name), _word(e.translation_key)})

    def device_class(e: er.RegistryEntry) -> bool:
        known = {part.device_class} if part.device_class else part.words
        return e.original_device_class in known

    tests: tuple[Callable[[er.RegistryEntry], bool], ...] = (uid, word, device_class)
    for test in tests:
        if len(found := [e for e in there if test(e)]) == 1:
            return found[0]
    return None


@callback
def device_of(hass: HomeAssistant, entity_id: str) -> str | None:
    """The id of its device."""
    entry = er.async_get(hass).async_get(entity_id)
    device = dr.async_get(hass).async_get(entry.device_id) if entry and entry.device_id else None
    return device.id if device else None
