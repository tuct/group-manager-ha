"""Where a light, switch or group can be controlled by hand: dashboards and Tessera screens.

One reader for each kind. A reader keeps what it read last: a
layout is read when the page opens (index.py), not each time something changes.

* DashboardReader: the cards, badges and actions of each dashboard that has a
  list of cards. Dashboards that Home Assistant generates have none.
* TesseraReader: the tiles of each Tessera touch screen, from the sensors of the
  Tessera app.

Nothing here writes. by_hand.py tells the user what to change on a screen.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import asdict, dataclass, field
import logging
import re
from typing import Any, Protocol
from urllib.parse import quote

from homeassistant.components.frontend import DATA_PANELS
from homeassistant.core import HomeAssistant, State, callback, valid_entity_id
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr, entity_registry as er

from .const import GROUP_DOMAINS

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
_TESSERA_SENSOR = "sensor.esp_screens_"


@dataclass(slots=True)
class Place:
    """A view of a dashboard, or a page of a Tessera screen."""

    name: str
    entities: list[str]
    url: str | None = None


@dataclass(slots=True)
class Page:
    """A page of a Tessera screen, with more than the page of Group Manager needs."""

    name: str
    named: set[str] = field(default_factory=set)  # each entity in its tiles, also in actions
    tiles: list[str] = field(default_factory=list)  # the entity of each tile


@dataclass(slots=True)
class Screen:
    """A dashboard, or a Tessera screen."""

    id: str  # unique on the page
    kind: str  # dashboard or tessera
    name: str
    url: str | None
    places: list[Place] = field(default_factory=list)  # only the ones with something to control
    entity_id: str | None = None  # a Tessera screen: unavailable if the screen is
    pages: list[Page] = field(default_factory=list, repr=False)  # Tessera; not for the panel

    def as_dict(self) -> dict[str, Any]:
        """For the panel."""
        data = asdict(self)
        del data["pages"]
        return data


class ScreenReader(Protocol):
    """One kind of screen."""

    name: str
    event: str | None  # tells that a layout changed

    def screens(self, hass: HomeAssistant) -> list[Screen]:
        """What was read last (in the event loop)."""

    async def async_refresh(self, hass: HomeAssistant) -> bool:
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

    async def async_refresh(self, hass: HomeAssistant) -> bool:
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
    """The Tessera touch screens, from the sensor that the app makes for each screen.

    sensor.esp_screens_<screen> lists the pages and the tiles. It is for automations and
    assistants, and it changes at once when somebody saves the layout.
    """

    name = "screens_tessera"
    event: str | None = None  # index.py follows the states

    @callback
    def screens(self, hass: HomeAssistant) -> list[Screen]:
        """The screens with something to control."""
        found = [s for s in hass.states.async_all("sensor") if is_layout(s.entity_id)]
        if not found:
            return []
        url = _tessera_url(hass)
        screens = [_tessera_screen(hass, state, url) for state in found]
        return [s for s in screens if s.places]

    async def async_refresh(self, hass: HomeAssistant) -> bool:
        """The states are always new."""
        return False


@callback
def is_layout(entity_id: str) -> bool:
    """The sensor with the layout of a Tessera screen."""
    return entity_id.startswith(_TESSERA_SENSOR)


@callback
def _tessera_url(hass: HomeAssistant) -> str | None:
    """The page of the app in the sidebar, if it has one."""
    panels = hass.data.get(DATA_PANELS) or {}
    path = next((p for p in panels if str(p).endswith(_TESSERA_SLUG)), None)
    return f"/{path}" if path else None


@callback
def _tessera_screen(hass: HomeAssistant, state: State, url: str | None) -> Screen:
    """One screen. A part that has an unknown form is not read."""
    data = state.attributes
    titles = {
        p["number"]: str(p.get("title") or "").strip()
        for p in _dicts(data.get("page_list"))
        if "number" in p
    }
    pages: dict[int, Page] = {}
    control: dict[int, set[str]] = {}
    for tile in _dicts(data.get("tiles")):
        number = tile["page"] if isinstance(tile.get("page"), int) else 1
        page = pages.setdefault(number, Page(titles.get(number) or f"Page {number}"))
        page.named |= _all_entities(tile)
        if isinstance(entity_id := tile.get("entity"), str):
            page.tiles.append(entity_id)
        control.setdefault(number, set()).update(entities_in(tile))
    numbers = sorted(pages)
    name = str(data.get("screen") or state.name)
    return Screen(
        f"{KIND_TESSERA}:{state.entity_id}",
        KIND_TESSERA,
        name,
        url,
        places=[Place(pages[n].name, sorted(control[n])) for n in numbers if control[n]],
        entity_id=_device_entity(hass, name) or state.entity_id,
        pages=[pages[n] for n in numbers],
    )


@callback
def _device_entity(hass: HomeAssistant, name: str) -> str | None:
    """An entity of the screen itself: it has the area, and it tells if the screen is there."""
    devices = dr.async_get(hass)
    found = {
        entry.device_id: entry.entity_id
        for entry in er.async_get(hass).entities.values()
        if entry.domain == "text"
        and entry.platform == "esphome"
        and entry.device_id
        and (device := devices.async_get(entry.device_id))
        and name in (device.name_by_user, device.name)
    }
    return next(iter(found.values())) if len(found) == 1 else None


def _dicts(value: Any) -> list[dict[str, Any]]:
    return [v for v in value if isinstance(v, dict)] if isinstance(value, (list, tuple)) else []


def _all_entities(value: Any) -> set[str]:
    """Each entity ID in a tile, of all domains."""
    found: set[str] = set()
    parts = [value]
    while parts:
        part = parts.pop()
        if isinstance(part, dict):
            parts += [
                v for k, v in part.items() if k not in _ACTION_NAMES or not isinstance(v, str)
            ]
        elif isinstance(part, (list, tuple)):
            parts += part
        elif isinstance(part, str) and valid_entity_id(part):
            found.add(part)
    return found
