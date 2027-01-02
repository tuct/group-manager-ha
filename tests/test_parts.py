"""Which entity of the new device is in the place of which one of the old device."""

from __future__ import annotations

from typing import Any

from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.group_manager.parts import find
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er

NODE = "00000000000004D2-00000000000000{}-MatterNodeDevice"


def plug(hass: HomeAssistant, name: str, node: str, **parts: str) -> None:
    """A Matter plug. parts: the entity ids without the domain, by the end of the unique id."""
    registry = er.async_get(hass)
    entry = MockConfigEntry(domain="matter")
    entry.add_to_hass(hass)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=entry.entry_id, identifiers={("matter", node)}
    )

    def add(domain: str, key: str, object_id: str, **more: Any) -> None:
        registry.async_get_or_create(
            domain,
            "matter",
            f"{NODE.format(node)}-{key}",
            suggested_object_id=object_id,
            config_entry=entry,
            device_id=device.id,
            **more,
        )

    add("switch", "1-Switch", name)
    for key, object_id in parts.items():
        add("sensor", key, object_id, original_name=key.capitalize())


def remove(hass: HomeAssistant, *entity_ids: str) -> None:
    """Delete them."""
    for entity_id in entity_ids:
        er.async_get(hass).async_remove(entity_id)


def found(hass: HomeAssistant, old: str, new: str, *used: str, mains: Any = ()) -> dict[str, str]:
    """The match for each part."""
    uses = {e: [{"kind": "dashboard"}] for e in used}
    return {p.entity_id: p.to for p in find(hass, old, new, uses, {old, new, *mains})}


async def test_hardware(hass: HomeAssistant) -> None:
    """The unique id tells the device and the kind, also with other entity ids."""
    plug(hass, "old", "05", power="watts", energy="old_energy", voltage="old_voltage")
    plug(hass, "other", "06", power="other_power")
    plug(hass, "new", "07", power="new_power_2", energy="new_energy")
    remove(hass, "switch.old", "sensor.watts", "sensor.old_energy", "sensor.old_voltage")
    remove(hass, "sensor.other_power")
    used = ("sensor.watts", "sensor.old_voltage", "sensor.other_power", "sensor.x")
    assert found(hass, "switch.old", "switch.new", *used) == {
        "sensor.watts": "sensor.new_power_2",
        "sensor.old_voltage": "",  # the new one does not have it
    }


async def test_names(hass: HomeAssistant) -> None:
    """Home Assistant forgot the old device: only the entity ids are left."""
    plug(hass, "new", "07", power="new_power", energy="new_energy")
    used = (
        "sensor.plug_power",
        "sensor.plug_2_power",  # of switch.plug_2
        "sensor.plug_energy_2",
        "sensor.plug_humidity",  # nothing on the new one: possibly something else
        "sensor.plugin_power",
        "switch.plug_left",
    )
    assert found(hass, "switch.plug", "switch.new", *used, mains=["switch.plug_2"]) == {
        "sensor.plug_power": "sensor.new_power",
        "sensor.plug_energy_2": "sensor.new_energy",
    }
    assert found(hass, "switch.plug_2", "switch.new", *used) == {
        "sensor.plug_2_power": "sensor.new_power"
    }


async def test_same_device(hass: HomeAssistant) -> None:
    """Two sockets of one device share their sensors."""
    plug(hass, "new", "07", power="new_power")
    assert found(hass, "switch.new", "switch.new", "sensor.new_power") == {}
