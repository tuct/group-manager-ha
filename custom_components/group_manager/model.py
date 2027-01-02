"""What the page shows: groups and their members, from any source.

Each source (sources/) builds Group objects; the panel gets them as dicts.
A member's protocol comes from the integration that runs its entity, and
for MQTT from its device: Zigbee2MQTT devices count as Zigbee.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr, entity_registry as er

from .const import DOMAIN, PROTOCOL_GROUP, PROTOCOL_MATTER
from .integration import INTEGRATIONS

# integrations whose entities talk Zigbee by themselves


# the integration of "Show as": a switch that is shown as a light, for example
SWITCH_AS_X = "switch_as_x"


@dataclass(slots=True)
class Member:
    """One member of a group."""

    entity_id: str
    name: str
    protocol: str  # zigbee, matter, group, or the integration's domain
    integration: str | None  # the integration that runs the entity (zha, mqtt, ...)
    area_id: str | None = None
    device_id: str | None = None


@dataclass(slots=True)
class Group:
    """One group, as the page shows it."""

    id: str  # unique on the page: <source>:<id in the source>
    source: str
    name: str
    domain: str  # light or switch
    mechanism: str
    entity_id: str | None = None
    area_id: str | None = None
    editable: bool = False
    edit_url: str | None = None
    entry_id: str | None = None  # a Group helper's config entry, or an own group's subentry
    options: dict[str, Any] = field(default_factory=dict)  # hide_members, all
    members: list[Member] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        """The group for the panel."""
        data = asdict(self)
        data["protocols"] = sorted({m.protocol for m in self.members})
        return data


@dataclass(slots=True)
class Control:
    """Something that controls lights, switches or groups: an automation, or a remote's binding."""

    id: str  # unique on the page
    kind: str  # automation, script, or the key of an integration
    name: str  # the automation, or the remote
    # what each button does with each entity: {"light.a": [{"part": "Button 1", "press": "hold",
    # "does": ["dim"]}]}; the words are in controls.py. No part and press: it is not known, or
    # an automation
    does: dict[str, list[dict[str, Any]]]
    buttons: list[str] = field(default_factory=list)  # all buttons of a remote, also unused ones
    # what starts an automation: {name, part, press, remote, device_id}
    triggers: list[dict[str, Any]] = field(default_factory=list)
    certain: bool = True  # False: a template selects the targets when it runs
    warning: str | None = None
    entity_id: str | None = None  # the automation or script
    edit_url: str | None = None
    read_at: str | None = None  # when a remote was asked (ZHA)
    device_id: str | None = None  # the remote, if it is known
    # the scenes it activates, in the form of does. A scene sets each light in its own way, so
    # it does not count as control of the lights
    scenes: dict[str, list[dict[str, Any]]] = field(default_factory=dict)


@callback
def device_name(device: dr.DeviceEntry) -> str:
    """The name people see."""
    return device.name_by_user or device.name or device.id


@callback
def shown_switch(hass: HomeAssistant, entry: er.RegistryEntry) -> er.RegistryEntry | None:
    """The switch behind an entity of Home Assistant's "Show as"."""
    registry = er.async_get(hass)
    config = hass.config_entries.async_get_entry(entry.config_entry_id or "")
    switch = registry.async_get(config.options.get("entity_id", "")) if config else None
    return switch if switch and switch.platform != SWITCH_AS_X else None


@callback
def member_protocol(hass: HomeAssistant, entry: er.RegistryEntry | None) -> str:
    """What a member talks over: zigbee, matter, group, or its integration's domain."""
    if entry is None:
        return "unknown"
    platform = entry.platform
    if platform == "matter":
        return PROTOCOL_MATTER
    if platform in ("group", DOMAIN):
        return PROTOCOL_GROUP
    if platform == SWITCH_AS_X and (switch := shown_switch(hass, entry)):
        return member_protocol(hass, switch)
    for integration in INTEGRATIONS.values():
        if integration.platform != platform:
            continue
        if not integration.device_prefix:
            return integration.protocol
        device = dr.async_get(hass).async_get(entry.device_id) if entry.device_id else None
        if device and any(
            domain == platform and ident.startswith(integration.device_prefix)
            for domain, ident in device.identifiers
        ):
            return integration.protocol
    return platform


@callback
def area_of(hass: HomeAssistant, entry: er.RegistryEntry | None) -> str | None:
    """An entity's area: its own, else its device's."""
    if entry is None:
        return None
    if entry.area_id:
        return entry.area_id
    if entry.device_id and (device := dr.async_get(hass).async_get(entry.device_id)):
        return device.area_id
    return None


@callback
def entity_name(hass: HomeAssistant, entity_id: str) -> str:
    """The name people see: the state's friendly name, else the registry's, else the id."""
    if (state := hass.states.get(entity_id)) is not None and (
        name := state.attributes.get("friendly_name")
    ):
        return str(name)
    entry = er.async_get(hass).async_get(entity_id)
    if entry is not None and (name := entry.name or entry.original_name):
        return str(name)
    return entity_id


@callback
def make_member(hass: HomeAssistant, entity_id: str) -> Member:
    """A member from its entity id, with its protocol and area."""
    entry = er.async_get(hass).async_get(entity_id)
    return Member(
        entity_id=entity_id,
        name=entity_name(hass, entity_id),
        protocol=member_protocol(hass, entry),
        integration=entry.platform if entry else None,
        area_id=area_of(hass, entry),
        device_id=entry.device_id if entry else None,
    )


@callback
def device_entities(
    hass: HomeAssistant, device_id: str | None, domains: tuple[str, ...]
) -> list[str]:
    """A device's enabled entities in these domains, by entity id."""
    if device_id is None:
        return []
    return sorted(
        e.entity_id
        for e in er.async_entries_for_device(er.async_get(hass), device_id)
        if e.domain in domains and not e.disabled
    )
