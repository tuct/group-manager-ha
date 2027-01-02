"""The dashboards and Tessera screens that lights, switches and groups are on."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, patch

import pytest

from custom_components.group_manager.screens import (
    DashboardReader,
    TesseraReader,
    entities_in,
)
from homeassistant.components.frontend import DATA_PANELS
from homeassistant.components.lovelace.dashboard import LovelaceStorage
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er

from .conftest import add_device, setup_group_manager, tessera

TARGET = "custom_components.group_manager.screens"
SLUG = "ab12cd34_esp_screen_manager"


@pytest.mark.parametrize(
    ("layout", "expected"),
    [
        ({"type": "tile", "entity": "light.a"}, {"light.a"}),
        (
            {"type": "entities", "entities": ["light.a", {"entity": "switch.b"}]},
            {"light.a", "switch.b"},
        ),
        (
            {"type": "vertical-stack", "cards": [{"type": "light", "entity": "light.a"}]},
            {"light.a"},
        ),
        ({"sections": [{"cards": [{"type": "custom:x", "lamp": "light.a"}]}]}, {"light.a"}),
        ({"badges": ["light.a"]}, {"light.a"}),
        (
            {"type": "button", "tap_action": {"target": {"entity_id": ["light.a", "light.b"]}}},
            {"light.a", "light.b"},
        ),
        ({"type": "history-graph", "entities": ["light.a"]}, set()),
        ({"type": "tile", "entity": "sensor.a", "visibility": [{"entity": "light.a"}]}, set()),
        (
            {
                "type": "conditional",
                "conditions": [{"entity": "light.a"}],
                "card": {"entity": "light.b"},
            },
            {"light.b"},
        ),
        ({"type": "tile", "entity": "fan.a", "name": "see light.a here"}, set()),
        (None, set()),
    ],
)
def test_entities(layout: Any, expected: set[str]) -> None:
    """What can control something counts; graphs, conditions and texts do not."""
    assert entities_in(layout) == expected


def _dashboards(hass: HomeAssistant, **configs: Any) -> None:
    """Stub dashboards: a configuration, or the error when it is read. default is None."""

    def dashboard(path: str, config: Any) -> SimpleNamespace:
        load = AsyncMock(side_effect=config if isinstance(config, Exception) else None)
        load.return_value = config
        info = None if path == "default" else {"title": path.title()}
        return SimpleNamespace(config=info, async_load=load)

    hass.data["lovelace"] = SimpleNamespace(
        dashboards={
            None if path == "default" else path: dashboard(path, config)
            for path, config in configs.items()
        }
    )


def _view(entity_id: str, **extra: Any) -> dict[str, Any]:
    return {"cards": [{"type": "tile", "entity": entity_id}], **extra}


async def test_dashboards(hass: HomeAssistant) -> None:
    """Each view with a light, its name and link; views and dashboards without are left out."""
    _dashboards(
        hass,
        default={"views": [_view("light.old")]},
        lovelace={
            "views": [
                _view("light.a", title="Home ", path="my home"),
                _view("sensor.b", title="Climate"),
                _view("light.a"),
            ]
        },
        generated={"strategy": {"type": "map"}},
        empty=HomeAssistantError("no config"),
    )
    reader = DashboardReader()
    assert reader.screens(hass) == []
    assert await reader.async_refresh(hass) is True
    assert await reader.async_refresh(hass) is False
    [screen] = reader.screens(hass)
    assert (screen.id, screen.name, screen.url) == ("dashboard:lovelace", "Lovelace", "/lovelace")
    assert [(p.name, p.url, p.entities) for p in screen.places] == [
        ("Home", "/lovelace/my%20home", ["light.a"]),
        ("View 3", "/lovelace/2", ["light.a"]),
    ]


async def test_one_dashboard_fails(hass: HomeAssistant, caplog) -> None:
    """The others still count; if none is left, the page gets the error."""
    _dashboards(hass, default={"views": [_view("light.a")]}, bad=ValueError("broken"))
    reader = DashboardReader()
    await reader.async_refresh(hass)
    assert [s.name for s in reader.screens(hass)] == ["Overview"]
    _dashboards(hass, bad=ValueError("broken"))
    await reader.async_refresh(hass)
    with pytest.raises(ValueError, match="broken"):
        reader.screens(hass)


async def test_dashboard_change_reaches_the_page(hass: HomeAssistant, hass_storage) -> None:
    """With the real dashboard of Home Assistant: a save and a delete show up in the snapshot."""
    dashboard = LovelaceStorage(hass, None)
    hass.data["lovelace"] = SimpleNamespace(dashboards={None: dashboard})
    entry = await setup_group_manager(hass)
    index = entry.runtime_data
    assert index.snapshot()["screens"] == []
    assert index.snapshot()["errors"] == []
    await dashboard.async_save({"views": [_view("light.a", title="Home")]})
    await hass.async_block_till_done()
    [screen] = index.snapshot()["screens"]
    assert screen["kind"] == "dashboard"
    assert screen["places"] == [{"name": "Home", "entities": ["light.a"], "url": "/lovelace/0"}]
    await dashboard.async_delete()
    await hass.async_block_till_done()
    assert index.snapshot()["screens"] == []


def _read(hass: HomeAssistant) -> list[Any]:
    return TesseraReader().screens(hass)


async def test_tessera(hass: HomeAssistant) -> None:
    """The pages with their lights, also in actions, from the sensor of the app."""
    assert _read(hass) == []
    press = {"action": {"action": "light.turn_on", "target": "light.b"}}
    sensor = tessera(
        hass,
        "Hall",
        ["light.a", "sensor.x"],
        ["sensor.x"],
        [{"entity": "button.scene", "button": press}, "switch.c"],
        titles={3: "Evening"},
    )
    tessera(hass, "Empty", [])
    [hall] = _read(hass)
    assert (hall.name, hall.url, hall.entity_id) == ("Hall", None, sensor)
    assert [(p.name, p.entities) for p in hall.places] == [
        ("Page 1", ["light.a"]),
        ("Evening", ["light.b", "switch.c"]),
    ]
    # the steps also need what is no light; the name of an action is no entity
    assert [(p.name, p.named) for p in hall.pages] == [
        ("Page 1", {"light.a", "sensor.x"}),
        ("Page 2", {"sensor.x"}),
        ("Evening", {"button.scene", "light.b", "switch.c"}),
    ]
    assert "pages" not in hall.as_dict()


async def test_tessera_device_and_link(hass: HomeAssistant) -> None:
    """The device of the screen has the area; the sidebar has the address of the app."""
    for number in (1, 2):
        ids = {("esphome", f"hall-{number}")}
        entry, device = add_device(hass, "esphome", "Hall", identifiers=ids)
        if number == 2:
            assert _read(hass)[0].entity_id == "text.hall_1"
        er.async_get(hass).async_get_or_create(
            "text",
            "esphome",
            f"hall-{number}",
            suggested_object_id=f"hall_{number}",
            config_entry=entry,
            device_id=device.id,
        )
        if number == 1:
            hass.data[DATA_PANELS] = {"lovelace": None, SLUG: None}
            sensor = tessera(hass, "Hall", ["light.a"])
            assert _read(hass)[0].url == f"/{SLUG}"
    # two with one name: not certain
    assert _read(hass)[0].entity_id == sensor


@pytest.mark.parametrize(
    "attributes",
    [
        {},
        {"tiles": None, "page_list": "x"},
        {"tiles": ["x", {"page": None}, {"entity": 5}], "page_list": [{"title": "x"}, 3]},
    ],
)
async def test_tessera_unknown_form(hass: HomeAssistant, attributes: dict[str, Any]) -> None:
    """Another version of the app can have other data: no error."""
    hass.states.async_set("sensor.esp_screens_hall", "1", attributes)
    assert _read(hass) == []


async def test_tessera_change_reaches_the_page(hass: HomeAssistant) -> None:
    """A layout that somebody saves shows up, with no new read of the page."""
    index = (await setup_group_manager(hass)).runtime_data
    with patch.object(index, "async_schedule") as schedule:
        tessera(hass, "Hall", ["light.a"])
        await hass.async_block_till_done()
        assert schedule.call_count == 1
        hass.states.async_set("sensor.other", "1")
        tessera(hass, "Hall", ["light.b"])
        await hass.async_block_till_done()
        assert schedule.call_count == 2
    assert [s["places"][0]["entities"] for s in index.snapshot()["screens"]] == [["light.b"]]
