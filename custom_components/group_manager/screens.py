"""Where a light, switch or group can be controlled by hand: dashboards and Tessera screens.

One reader for each kind. A reader keeps what it read last: a
layout is read when the page opens (index.py), not each time something changes.

* DashboardReader: the cards, badges and actions of each dashboard that has a
  list of cards. Dashboards that Home Assistant generates have none.
* TesseraReader: the tiles of each Tessera touch screen. Only the Tessera app
  knows them, and it answers only through the Supervisor (ingress). The
  Supervisor opens the app for an administrator only, so the reader asks for
  the one who opened the page, as Home Assistant does for the app's own page.
  It can also save a layout, the way the editor of the app does. This is the only
  place that writes to Tessera.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Collection
from dataclasses import asdict, dataclass, field, replace
from http import HTTPStatus
import logging
import os
import re
from typing import Any, Protocol
from urllib.parse import quote

from aiohttp import ClientError, ClientSession
from yarl import URL

from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.hassio import is_hassio
from homeassistant.helpers.importlib import async_import_module

from .const import GROUP_DOMAINS
from .helpers_flow import ERR_INVALID, ERR_NOT_FOUND, HelperError
from .tiles import FORMAT, page_name

_LOGGER = logging.getLogger(__name__)

KIND_DASHBOARD = "dashboard"
KIND_TESSERA = "tessera"

_ENTITY_ID = re.compile(rf"(?:{'|'.join((*GROUP_DOMAINS, 'scene'))})\.[a-z0-9_]+")
# the name of an action looks like an entity: "light.turn_on"
_ACTION_NAMES = frozenset({"action", "perform_action", "service"})
# cards that show something, and have nothing to control it with
_DISPLAY_CARDS = frozenset(
    {"calendar", "gauge", "history-graph", "logbook", "map", "markdown", "sensor"}
    | {"statistic", "statistics-graph"}
)
# an entity here decides if a card shows
_RULES = frozenset({"conditions", "state_filter", "visibility"})

_LOVELACE = "lovelace"
_TESSERA_SLUG = "_esp_screen_manager"  # after the id of the app's repository
_TESSERA_TIMEOUT = 15
# before each try: a group that is new can be unknown to the app for a moment
_TESSERA_WAITS = (0, 1, 3)
_INGRESS_PATH = "/api/hassio_ingress/"


@dataclass(slots=True)
class Place:
    """A view of a dashboard, or a page of a Tessera screen."""

    name: str
    entities: list[str]
    url: str | None = None


@dataclass(slots=True)
class Screen:
    """A dashboard, or a Tessera screen."""

    id: str  # unique on the page
    kind: str  # dashboard or tessera
    name: str
    url: str
    places: list[Place] = field(default_factory=list)  # only the ones with something to control
    entity_id: str | None = None  # a Tessera screen: unavailable if the screen is
    # the layout of a Tessera screen (tiles.py), if Group Manager can change it; not for the page
    layout: dict[str, Any] | None = field(default=None, repr=False)

    def as_dict(self) -> dict[str, Any]:
        """For the panel."""
        data = asdict(replace(self, layout=None))
        del data["layout"]
        return data


class ScreenReader(Protocol):
    """One kind of screen."""

    name: str
    event: str | None  # tells that a layout changed

    def screens(self, hass: HomeAssistant) -> list[Screen]:
        """What was read last (in the event loop)."""

    async def async_refresh(self, hass: HomeAssistant, user_id: str | None = None) -> bool:
        """Read the layouts; True if something is different."""


def entities_in(layout: Any) -> set[str]:
    """The lights, switches and scenes that this part of a layout can control."""
    found: set[str] = set()
    parts = [layout]
    while parts:
        part = parts.pop()
        if isinstance(part, dict):
            kind = part.get("type")
            if not (isinstance(kind, str) and kind in _DISPLAY_CARDS):
                parts += [
                    value
                    for key, value in part.items()
                    if key not in _RULES and not (key in _ACTION_NAMES and isinstance(value, str))
                ]
        elif isinstance(part, list):
            parts += part
        elif isinstance(part, str) and _ENTITY_ID.fullmatch(part):
            found.add(part)
    return found


def _places(
    parts: list[Any],
    name: Callable[[dict[str, Any], int], str],
    content: Callable[[dict[str, Any]], Any],
) -> list[tuple[int, dict[str, Any], Place]]:
    """The views or pages with something to control. One with no title gets its number."""
    return [
        (
            index,
            part,
            Place(name(part, index), sorted(entities)),
        )
        for index, part in enumerate(parts)
        if isinstance(part, dict) and (entities := entities_in(content(part)))
    ]


def _view_name(view: dict[str, Any], index: int) -> str:
    return str(view.get("title") or "").strip() or f"View {index + 1}"


class DashboardReader:
    """The dashboards."""

    name = "screens_dashboard"
    event: str | None = "lovelace_updated"

    def __init__(self) -> None:
        """Nothing read yet."""
        self._screens: list[Screen] = []
        self._error: Exception | None = None

    @callback
    def screens(self, hass: HomeAssistant) -> list[Screen]:
        """The dashboards with something to control."""
        if self._error is not None and not self._screens:
            raise self._error
        return self._screens

    async def async_refresh(self, hass: HomeAssistant, user_id: str | None = None) -> bool:
        """Read each dashboard. One that fails does not stop the others."""
        before = (self._screens, repr(self._error))
        dashboards = getattr(hass.data.get(_LOVELACE), "dashboards", None) or {}
        found: list[Screen] = []
        error: Exception | None = None
        for path, dashboard in list(dashboards.items()):
            if path is None and _LOVELACE in dashboards:
                continue  # the old place of the default dashboard
            try:
                config = await dashboard.async_load(False)
                screen = self._screen(path or _LOVELACE, dashboard.config, config)
            except HomeAssistantError:
                continue  # it has no cards yet: Home Assistant generates it
            except Exception as err:
                _LOGGER.exception("Could not read the dashboard %s", path)
                error = err
                continue
            if screen.places:
                found.append(screen)
        self._screens, self._error = found, error
        return before != (found, repr(error))

    @staticmethod
    def _screen(path: str, info: dict[str, Any] | None, config: dict[str, Any]) -> Screen:
        title = (info or {}).get("title") or ("Overview" if path == _LOVELACE else path)
        screen = Screen(f"{KIND_DASHBOARD}:{path}", KIND_DASHBOARD, str(title), f"/{path}")
        views = config.get("views")
        for index, view, place in _places(
            views if isinstance(views, list) else [], _view_name, lambda view: view
        ):
            place.url = f"/{path}/{quote(str(view.get('path') or index))}"
            screen.places.append(place)
        return screen


class TesseraReader:
    """The Tessera touch screens."""

    name = "screens_tessera"
    event: str | None = None

    def __init__(self) -> None:
        """Nothing read yet."""
        self._screens: list[Screen] = []
        self._error: Exception | None = None

    @callback
    def screens(self, hass: HomeAssistant) -> list[Screen]:
        """The screens with something to control; what is known also if the app does not answer."""
        if self._error is not None and not self._screens:
            raise self._error
        return self._screens

    async def async_refresh(self, hass: HomeAssistant, user_id: str | None = None) -> bool:
        """Ask the app, if there is one, for the administrator who opened the page."""
        if user_id is None or not is_hassio(hass):
            return False
        before = (self._screens, repr(self._error))
        try:
            async with asyncio.timeout(_TESSERA_TIMEOUT):
                if (app := await self._async_open(hass, user_id)) is not None:
                    self._screens = _tessera_screens(app.slug, await app.async_inventory())
            self._error = None
        except Exception as err:
            # not the message or the answer: they can have a key or a session
            status = getattr(err, "status", "")
            _LOGGER.warning("Could not read the Tessera screens: %s %s", type(err).__name__, status)
            reason = "unknown answer" if isinstance(err, _UnknownAnswer) else "no answer"
            self._error = HomeAssistantError(reason)
        return before != (self._screens, repr(self._error))

    async def async_save(
        self,
        hass: HomeAssistant,
        user_id: str,
        entity_id: str,
        expected: Collection[Any],
        layout: dict[str, Any],
    ) -> None:
        """Save a layout for this administrator, if the screen still has an expected one.

        The app checks it against what the screen can show, and sends it to the screen.
        """
        failed: str | None = "Tessera does not answer"
        try:
            async with asyncio.timeout(_TESSERA_TIMEOUT):
                app = await self._async_open(hass, user_id) if is_hassio(hass) else None
                if app is None:
                    raise HelperError(ERR_NOT_FOUND, "The Tessera app does not run")
                answer = await app.async_inventory()
                screens = answer["screens"]
                item = next((s for s in screens if s["id"] == entity_id), None)
                if not (document := _document(item)):
                    raise HelperError(ERR_NOT_FOUND, "Tessera does not have this screen any more")
                if document["layout"] not in expected:
                    self._screens = _tessera_screens(app.slug, answer)
                    raise HelperError(ERR_INVALID, "This screen changed a moment ago. Try again.")
                data = {"format": FORMAT, "layout": layout, "revision": document["revision"]}
                for wait in _TESSERA_WAITS:
                    await asyncio.sleep(wait)
                    path = f"api/screens/{quote(entity_id)}"
                    failed = await app.async_put(path, str(answer["csrf"]), data)
                    if failed is None:
                        break
        except (TimeoutError, ClientError, KeyError, TypeError, ValueError) as err:
            # not the message: it can have a session
            _LOGGER.warning("Could not save a Tessera screen: %s", type(err).__name__)
        # read it again, also if the answer did not come: it can be saved
        await self.async_refresh(hass, user_id)
        if any(s.entity_id == entity_id and s.layout == layout for s in self._screens):
            return
        raise HelperError(ERR_INVALID, failed or "Tessera did not save the layout as it was sent")

    async def _async_open(self, hass: HomeAssistant, user_id: str) -> _Tessera | None:
        """The app, the way its page gets to it; None if it does not run."""
        session, base, headers = await _async_supervisor(hass)

        async def ask(method: str, path: str, data: Any = None) -> dict[str, Any]:
            async with session.request(
                method, base.with_path(path), headers=headers, json=data
            ) as response:
                response.raise_for_status()
                return (await response.json())["data"]

        apps = [a for a in (await ask("GET", "/addons"))["addons"] if _is_tessera(a.get("slug"))]
        if not apps:
            self._screens = []
            return None
        app = next((a for a in apps if a.get("state") == "started"), None)
        if app is None:
            return None  # stopped, or in an update: keep what is known
        slug = app["slug"]
        entry = str((await ask("GET", f"/addons/{slug}/info"))["ingress_entry"])
        if not entry.startswith(_INGRESS_PATH):
            raise _UnknownAnswer
        key = (await ask("POST", "/ingress/session", {"user_id": user_id}))["session"]
        url = base.with_path(f"/ingress/{entry.removeprefix(_INGRESS_PATH).strip('/')}")
        return _Tessera(slug, session, url, {"Cookie": f"ingress_session={key}"})


@dataclass(slots=True)
class _Tessera:
    """A session with the app."""

    slug: str
    session: ClientSession
    url: URL
    headers: dict[str, str] = field(repr=False)

    async def async_inventory(self) -> Any:
        """The screens with their layouts."""
        url = (self.url / "api/inventory").with_query(light="1")
        async with self.session.get(url, headers=self.headers) as response:
            response.raise_for_status()
            return await response.json()

    async def async_put(self, path: str, key: str, data: Any) -> str | None:
        """Send this with the key that the app gives its page. Returns why it refuses, if so."""
        headers = {**self.headers, "X-Screen-CSRF": key}
        async with self.session.put(self.url / path, headers=headers, json=data) as response:
            if response.status == HTTPStatus.OK:
                return None
            try:
                reason = (await response.json())["error"]
            except (ClientError, KeyError, TypeError, ValueError):
                reason = f"error {response.status}"
            return f"Tessera did not save it: {reason}"


class _UnknownAnswer(Exception):
    """The app answered, but not in the form that is known."""


def _is_tessera(slug: Any) -> bool:
    return isinstance(slug, str) and slug.endswith(_TESSERA_SLUG)


async def _async_supervisor(hass: HomeAssistant) -> tuple[ClientSession, URL, dict[str, str]]:
    """How Home Assistant itself talks to the Supervisor."""
    handler = await async_import_module(hass, "homeassistant.components.hassio.handler")
    if (connect := getattr(handler, "get_supervisor_connection", None)) is not None:
        connection = connect(hass)
        return connection.session, connection.base_url, connection.auth_headers
    # before Home Assistant 2026.12
    client = hass.data["hassio"]
    token = os.environ.get("SUPERVISOR_TOKEN", "")
    return client.websession, client.base_url, {"Authorization": f"Bearer {token}"}


def _tessera_screens(slug: str, answer: Any) -> list[Screen]:
    """Only names and entity ids: the answer has much more, also keys."""
    screens = answer.get("screens") if isinstance(answer, dict) else None
    if not isinstance(screens, list):
        raise _UnknownAnswer
    found = []
    for item in screens:
        if not isinstance(item, dict) or not isinstance(entity_id := item.get("id"), str):
            raise _UnknownAnswer
        name = str(item.get("name") or entity_id)
        screen = Screen(
            f"{KIND_TESSERA}:{entity_id}", KIND_TESSERA, name, f"/{slug}", entity_id=entity_id
        )
        screen.places = [place for _, _, place in _places(_pages(item), page_name, _tiles_of)]
        screen.layout = _document(item).get("layout")
        if screen.places:
            found.append(screen)
    return found


def _tiles_of(page: dict[str, Any]) -> Any:
    return page.get("tiles")


def _document(item: Any) -> dict[str, Any]:
    """The layout with its revision, if it has the form that is known; else nothing."""
    document = item.get("page_document") if isinstance(item, dict) else None
    if not isinstance(document, dict) or document.get("format") != FORMAT:
        return {}
    return document if isinstance(document.get("layout"), dict) else {}


def _pages(item: dict[str, Any]) -> list[Any]:
    """The pages of a screen; a layout from before pages is one page."""
    document = item.get("page_document")
    layout = document.get("layout") if isinstance(document, dict) else None
    if isinstance(layout, dict) and isinstance(pages := layout.get("pages"), list):
        return pages
    old = item.get("layout")
    return [{"tiles": old.get("tiles")}] if isinstance(old, dict) else []
