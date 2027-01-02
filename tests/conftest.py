"""Fixtures, and member entities registered the way their integrations do it.

The Zigbee and Matter integrations are not set up: Group Manager only reads
the registries, the states and (deCONZ, ZHA) the gateway objects, which the
tests hand in as stubs.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.group_manager.const import DOMAIN
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.setup import async_setup_component

# the descriptions of the integrations, as the page gets them
INTEGRATIONS_JSON = json.loads(
    Path(__file__).with_name("integrations.json").read_text(encoding="utf-8")
)


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations: None) -> None:
    """Load custom_components/ in every test."""


@pytest.fixture
async def group_setup(hass: HomeAssistant) -> None:
    """The group integration, which runs the Group helpers."""
    assert await async_setup_component(hass, "group", {})
    await hass.async_block_till_done()


def add_entity(
    hass: HomeAssistant,
    platform: str,
    entity_id: str,
    *,
    unique_id: str | None = None,
    device: dr.DeviceEntry | None = None,
    entry: MockConfigEntry | None = None,
    state: str = "on",
    attributes: dict[str, Any] | None = None,
) -> str:
    """Register an entity of that integration, with a state; its entity id."""
    domain, object_id = entity_id.split(".", 1)
    entity = er.async_get(hass).async_get_or_create(
        domain,
        platform,
        unique_id or f"{platform}-{object_id}",
        suggested_object_id=object_id,
        device_id=device.id if device else None,
        config_entry=entry,
    )
    assert entity.entity_id == entity_id, entity.entity_id
    hass.states.async_set(entity_id, state, attributes or {})
    return entity_id


def add_device(
    hass: HomeAssistant,
    domain: str,
    name: str,
    *,
    identifiers: set[tuple[str, str]] | None = None,
    connections: set[tuple[str, str]] | None = None,
) -> tuple[MockConfigEntry, dr.DeviceEntry]:
    """A device of that integration, with a config entry of its own."""
    entry = MockConfigEntry(domain=domain, title=name)
    entry.add_to_hass(hass)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers=identifiers or {(domain, name)},
        connections=connections or set(),
        name=name,
    )
    return entry, device


async def setup_group_manager(hass: HomeAssistant, **options: Any) -> MockConfigEntry:
    """Set up Group Manager and start its index."""
    entry = MockConfigEntry(domain=DOMAIN, title="Group Manager", options=options)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


def by_name(snapshot: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """The snapshot's groups by name."""
    return {g["name"]: g for g in snapshot["groups"]}


def tessera(
    hass: HomeAssistant, name: str, *pages: list[Any], titles: dict[int, str] | None = None
):
    """The sensor of a Tessera screen. A page has entity ids, or whole tiles."""
    tiles = [
        {"entity": tile, "name": "", "page": number, "tap": "auto"}
        if isinstance(tile, str)
        else {"page": number, **tile}
        for number, page in enumerate(pages, 1)
        for tile in page
    ]
    page_list = [
        {"number": n, "id": f"{n:016x}", "title": (titles or {}).get(n, "")}
        for n in range(1, len(pages) + 1)
    ]
    sensor = f"sensor.esp_screens_{name.lower()}"
    attributes = {"friendly_name": f"{name} tiles", "screen": name, "node": name.lower()}
    hass.states.async_set(
        sensor, str(len(tiles)), {**attributes, "tiles": tiles, "page_list": page_list}
    )
    return sensor
