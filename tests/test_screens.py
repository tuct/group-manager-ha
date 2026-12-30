"""The dashboards and Tessera screens that lights, switches and groups are on."""

from __future__ import annotations

import json
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, patch

import pytest
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMockResponse
from yarl import URL

from custom_components.group_manager.helpers_flow import HelperError
from custom_components.group_manager.screens import (
    DashboardReader,
    TesseraReader,
    entities_in,
)
from homeassistant.components.lovelace.dashboard import LovelaceStorage
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .conftest import setup_group_manager

TARGET = "custom_components.group_manager.screens"
USER = "the-admin"
SLUG = "ab12cd34_esp_screen_manager"
SUPERVISOR = "http://supervisor.test"
INVENTORY = f"{SUPERVISOR}/ingress/tok/api/inventory?light=1"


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


def _screen(name: str, pages: Any, **extra: Any) -> dict[str, Any]:
    key = name.lower()
    return {"id": f"text.{key}_tile_settings", "name": name, "api_key": "SECRET-A", **extra} | (
        {"page_document": {"layout": pages}} if pages else {}
    )


def _tile(entity_id: str) -> dict[str, Any]:
    return {"content": {"kind": "entity", "entityId": entity_id}, "interaction": {}}


ANSWER = {
    "csrf": "SECRET-B",
    "screens": [
        _screen(
            "Hall",
            {
                "pages": [
                    {"tiles": [_tile("light.a"), _tile("sensor.x")]},
                    {"tiles": [_tile("sensor.x")]},
                    {
                        "topbar": {"title": {"source": "text", "text": "Evening"}},
                        "tiles": [
                            {"content": {"kind": "plugin", "options": {"lamp": "light.b"}}},
                            {"content": {}, "interaction": {"tap": {"entity_id": "switch.c"}}},
                        ],
                    },
                ]
            },
        ),
        _screen("Old", None, layout={"title": "Old", "tiles": [{"entity": "light.a"}]}),
        _screen("Empty", {"pages": [{"tiles": []}]}),
    ],
}


@pytest.fixture
def supervisor(hass: HomeAssistant, aioclient_mock):
    """A Supervisor with the Tessera app; the test can change what it answers."""
    apps = [{"slug": "other", "state": "started"}, {"slug": SLUG, "state": "started"}]

    def answers(inventory: Any = ANSWER, apps: list[dict[str, str]] = apps, **extra: Any) -> None:
        aioclient_mock.clear_requests()
        for method, path, data in (
            ("get", "/addons", {"addons": apps}),
            ("get", f"/addons/{SLUG}/info", {"ingress_entry": "/api/hassio_ingress/tok"}),
            ("post", "/ingress/session", {"session": "SECRET-C"}),
        ):
            aioclient_mock.request(method, SUPERVISOR + path, json={"result": "ok", "data": data})
        aioclient_mock.get(INVENTORY, json=inventory, **extra)

    connection = (async_get_clientsession(hass), URL(SUPERVISOR), {"Authorization": "Bearer T"})
    with (
        patch(f"{TARGET}.is_hassio", return_value=True),
        patch(f"{TARGET}._async_supervisor", AsyncMock(return_value=connection)),
    ):
        answers()
        yield SimpleNamespace(answers=answers, calls=aioclient_mock.mock_calls)


async def test_tessera(
    hass: HomeAssistant, supervisor, hass_ws_client, hass_admin_user, caplog
) -> None:
    """The pages with their lights, also in plugins and actions; nothing secret goes on."""
    reader = TesseraReader()
    assert await reader.async_refresh(hass, USER) is True
    assert await reader.async_refresh(hass, USER) is False
    hall, old = reader.screens(hass)
    assert (hall.name, hall.url, hall.entity_id) == ("Hall", f"/{SLUG}", "text.hall_tile_settings")
    assert [(p.name, p.entities) for p in hall.places] == [
        ("Page 1", ["light.a"]),
        ("Evening", ["light.b", "switch.c"]),
    ]
    assert [(p.name, p.entities) for p in old.places] == [("Page 1", ["light.a"])]
    # the token is for the Supervisor only, not for the app
    assert supervisor.calls[3][3] == {"Cookie": "ingress_session=SECRET-C"}

    assert supervisor.calls[2][2] == {"user_id": USER}

    calls = len(supervisor.calls)
    entry = await setup_group_manager(hass)
    # nobody has the page open: the app is not asked, and that is no error
    assert len(supervisor.calls) == calls
    snapshot = entry.runtime_data.snapshot()
    assert (snapshot["screens"], snapshot["errors"]) == ([], [])
    # the page asks for the administrator who opened it
    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": "group_manager/groups"})
    assert (await client.receive_json())["success"]
    await client.receive_json()
    await hass.async_block_till_done(wait_background_tasks=True)
    assert supervisor.calls[calls + 2][2] == {"user_id": hass_admin_user.id}
    snapshot = entry.runtime_data.snapshot()
    assert [s["name"] for s in snapshot["screens"]] == ["Hall", "Old"]
    assert "SECRET" not in json.dumps(snapshot) + caplog.text


@pytest.mark.parametrize(
    ("answer", "reason"),
    [
        ({"inventory": {"nope": 1}}, "unknown answer"),
        ({"inventory": {"screens": [{"name": "No id"}]}}, "unknown answer"),
        ({"status": 403}, "no answer"),
        ({"exc": TimeoutError()}, "no answer"),
    ],
)
async def test_tessera_fails(
    hass: HomeAssistant, supervisor, answer: dict[str, Any], reason: str
) -> None:
    """The page says so if nothing is known; else it keeps what it knows."""
    reader = TesseraReader()
    await reader.async_refresh(hass, USER)
    known = reader.screens(hass)
    supervisor.answers(**answer)
    await reader.async_refresh(hass, USER)
    assert reader.screens(hass) == known != []
    fresh = TesseraReader()
    await fresh.async_refresh(hass, USER)
    with pytest.raises(HomeAssistantError, match=reason):
        fresh.screens(hass)


def _saving(aioclient_mock, *puts: dict[str, Any]) -> SimpleNamespace:
    """An app that keeps one layout, and answers each save with one of these in turn."""
    app = SimpleNamespace(layout={"pages": [{"tiles": [_tile("light.a")]}]}, sent=[], revision=1)
    answers = list(puts)

    async def inventory(method, url, data):
        document = {"format": "pages-v2", "layout": app.layout, "revision": f"r{app.revision}"}
        screen = {"id": "text.hall", "name": "Hall", "page_document": document}
        return AiohttpClientMockResponse(
            method, url, json={"csrf": "SECRET-B", "screens": [screen]}
        )

    async def put(method, url, data):
        app.sent.append(data)
        answer = dict(answers.pop(0) if answers else {})
        if answer.pop("saves", not answer):
            app.layout, app.revision = data["layout"], app.revision + 1
        if exc := answer.get("exc"):
            raise exc
        return AiohttpClientMockResponse(method, url, **({"json": {"saved": True}} | answer))

    aioclient_mock.get(INVENTORY, side_effect=inventory)
    aioclient_mock.put(f"{SUPERVISOR}/ingress/tok/api/screens/text.hall", side_effect=put)
    return app


NEW = {"pages": [{"tiles": [_tile("light.group_hall")]}]}


@pytest.mark.parametrize(
    ("puts", "tries", "error"),
    [
        ([], 1, None),
        # the app does not know a group that is new
        ([{"status": 400, "json": {"error": "Entity is gone"}}], 2, None),
        # saved, but the answer did not come
        ([{"exc": TimeoutError(), "saves": True}], 1, None),
        ([{"exc": TimeoutError(), "saves": False}], 1, "Tessera does not answer"),
        ([{"status": 400, "json": {"error": "Too many tiles"}}] * 3, 3, "Too many tiles"),
        ([{"status": 502, "text": "no"}] * 3, 3, "error 502"),
    ],
)
async def test_save_tiles(
    hass: HomeAssistant, supervisor, aioclient_mock, caplog, *, puts, tries: int, error: str | None
) -> None:
    """A save goes the way of the editor of the app: its key and the revision that it read."""
    supervisor.answers(None)
    aioclient_mock._mocks.pop()  # the fixed inventory
    app = _saving(aioclient_mock, *puts)
    old, reader = app.layout, TesseraReader()
    with patch(f"{TARGET}._TESSERA_WAITS", (0, 0, 0)):
        if error:
            with pytest.raises(HelperError, match=error):
                await reader.async_save(hass, USER, "text.hall", [old], NEW)
        else:
            await reader.async_save(hass, USER, "text.hall", [old], NEW)
    assert app.layout == (old if error else NEW)
    assert app.sent == [{"format": "pages-v2", "layout": NEW, "revision": "r1"}] * tries
    [put, *_] = [c for c in aioclient_mock.mock_calls if c[0] == "PUT"]
    assert put[3] == {"Cookie": "ingress_session=SECRET-C", "X-Screen-CSRF": "SECRET-B"}
    assert reader.screens(hass)[0].layout == app.layout
    assert "SECRET" not in caplog.text


async def test_save_tiles_not_as_expected(hass: HomeAssistant, supervisor, aioclient_mock) -> None:
    """Somebody changed the screen, it is gone, or the app does not run: nothing is sent."""
    supervisor.answers(None)
    aioclient_mock._mocks.pop()
    app, reader = _saving(aioclient_mock), TesseraReader()
    with pytest.raises(HelperError, match="changed a moment ago"):
        await reader.async_save(hass, USER, "text.hall", [NEW], NEW)
    assert reader.screens(hass)[0].layout == app.layout  # the next preview has it
    with pytest.raises(HelperError, match="does not have this screen"):
        await reader.async_save(hass, USER, "text.other", [app.layout], NEW)
    supervisor.answers(apps=[{"slug": SLUG, "state": "stopped"}])
    with pytest.raises(HelperError, match="does not run"):
        await reader.async_save(hass, USER, "text.hall", [app.layout], NEW)
    assert app.sent == []


async def test_tessera_stopped_or_removed(hass: HomeAssistant, supervisor) -> None:
    """A stopped app is no error, and its screens stay; without the app there are none."""
    reader = TesseraReader()
    await reader.async_refresh(hass, USER)
    supervisor.answers(apps=[{"slug": SLUG, "state": "stopped"}])
    await reader.async_refresh(hass, USER)
    assert len(reader.screens(hass)) == 2
    supervisor.answers(apps=[])
    assert await reader.async_refresh(hass, USER) is True
    assert reader.screens(hass) == []


async def test_no_supervisor(hass: HomeAssistant, aioclient_mock) -> None:
    """Home Assistant without apps: nothing is asked, and no error."""
    reader = TesseraReader()
    assert await reader.async_refresh(hass, USER) is False
    assert reader.screens(hass) == []
    assert not aioclient_mock.mock_calls
