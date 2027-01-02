"""The group sources: each one finds its groups and returns them as model.Group.

A source whose integration is not loaded returns no groups. A source that
fails is logged and shown as a warning; the others still load (index.py).
Sources that need to follow something (an MQTT topic) do it in async_start.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Protocol

from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers import device_registry as dr, entity_registry as er

from ..const import GROUP_DOMAINS, MECHANISM_NATIVE
from ..model import Group, area_of, device_entities, make_member

if TYPE_CHECKING:
    from ..controls import Reader, TriggerReader
    from ..scenes import SceneReader

# a native group with no entity in Home Assistant (ZHA makes none for an empty group)
WARNING_NO_ENTITY = "no_entity"
# the group can control other devices than the members shown: a device has no entity
# in the group's domain, or more than one. The panel then does not suggest the group
# in place of its members.
WARNING_OTHER_MEMBERS = "other_members"


class Source(Protocol):
    """One kind of group."""

    name: str

    def groups(self, hass: HomeAssistant) -> list[Group]:
        """The groups this source knows now (in the event loop)."""

    async def async_start(
        self, hass: HomeAssistant, notify: Callable[[], None]
    ) -> CALLBACK_TYPE | None:
        """Follow what the groups come from; call notify when they change."""


@dataclass(slots=True)
class Parts:
    """What one integration has."""

    sources: list[Source] = field(default_factory=list)
    readers: list[Reader] = field(default_factory=list)
    trigger_readers: list[TriggerReader] = field(default_factory=list)
    scene_readers: list[SceneReader] = field(default_factory=list)


class StaticSource:
    """A source that only reads the registries and states: nothing to follow."""

    name = ""

    async def async_start(
        self, hass: HomeAssistant, notify: Callable[[], None]
    ) -> CALLBACK_TYPE | None:
        """Nothing to follow: the index's registry and state events are enough."""
        return None


@callback
def device_groups(
    hass: HomeAssistant,
    *,
    source: str,
    key: str,
    name: str,
    group_device_id: str | None,
    member_devices: list[dr.DeviceEntry],
    member_count: int,
    edit_url: str | None = None,
) -> list[Group]:
    """A native group whose entities sit on a device of its own (ZHA, Zigbee2MQTT).

    One Group per light or switch entity on the group's device, with the
    members' entities of the same domain. With no such entity, one Group with
    the warning no_entity, in the domain the members have. member_count is the
    number of members the group has in its own integration; when the entities
    found do not match it one to one, the group gets the warning other_members.
    """
    registry = er.async_get(hass)
    # a device can be a member with more than one endpoint
    devices = list({d.id: d for d in member_devices}.values())

    def members(domain: str) -> list:
        return [
            make_member(hass, entity_id)
            for device in devices
            for entity_id in device_entities(hass, device.id, (domain,))
        ]

    base = {"source": source, "name": name, "mechanism": MECHANISM_NATIVE, "edit_url": edit_url}
    entity_ids = device_entities(hass, group_device_id, GROUP_DOMAINS)
    if not entity_ids:
        domain = next(
            (d for dev in devices for d in GROUP_DOMAINS if device_entities(hass, dev.id, (d,))),
            GROUP_DOMAINS[0],
        )
        return [
            Group(
                id=f"{source}:{key}",
                domain=domain,
                members=members(domain),
                warnings=[WARNING_NO_ENTITY],
                **base,
            )
        ]
    groups = []
    for entity_id in entity_ids:
        domain = entity_id.split(".", 1)[0]
        exact = len(devices) == member_count and all(
            len(device_entities(hass, d.id, (domain,))) == 1 for d in devices
        )
        groups.append(
            Group(
                id=f"{source}:{key}:{domain}",
                domain=domain,
                entity_id=entity_id,
                area_id=area_of(hass, registry.async_get(entity_id)),
                members=members(domain),
                warnings=[] if exact else [WARNING_OTHER_MEMBERS],
                **base,
            )
        )
    return groups
