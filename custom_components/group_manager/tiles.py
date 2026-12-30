"""The tiles of a Tessera screen: which lights they have, and other entities in their place.

It changes a copy of a layout and saves nothing (screens.py saves). The form is the
page document of the Tessera app, format "pages-v2", which is not an official
interface. So only what is certain changes:

* the entity of a tile, and of a key below a clock tile;
* the target of a press;
* another place that has only the id, for example an option of a plugin.

A tile stays as it is if it names the entity in a text or a template, or if it has an
action that the new entity cannot take.
"""

from __future__ import annotations

from collections.abc import Collection, Iterator, Mapping
from dataclasses import dataclass, field
import re
from typing import Any

FORMAT = "pages-v2"

_VERBS = frozenset({"turn_on", "turn_off", "toggle"})


@dataclass(slots=True)
class Tile:
    """A tile that has one of the entities."""

    id: str
    title: str  # its own name, if it has one
    page: str
    members: list[str]
    selected: bool = False
    removed: bool = False  # selected, and the page already has a tile for the new entity


@dataclass(slots=True)
class Tiles:
    """A layout with other entities on the selected tiles."""

    layout: dict[str, Any]
    tiles: list[Tile] = field(default_factory=list)
    left: bool = False  # a tile or a top bar has an entity in a way that is not certain


def page_name(page: Mapping[str, Any], index: int) -> str:
    """The title of a page, or its number."""
    title = page.get("title")
    if isinstance(bar := page.get("topbar"), dict) and isinstance(own := bar.get("title"), dict):
        title = own.get("text")
    return (title.strip() if isinstance(title, str) else "") or f"Page {index + 1}"


def replace_on_tiles(
    layout: dict[str, Any],
    ids: Mapping[str, str],
    selected: Collection[str] | None = None,
    *,
    merge: bool = False,
) -> Tiles:
    """The layout with the new entities. The one given does not change.

    selected: the ids of the tiles to change; None for all. merge: the new entity is a group,
    and one simple tile for it is enough on each page.
    """
    result = Tiles(layout)
    pages = []
    for index, page in enumerate(layout.get("pages") or []):
        if not isinstance(page, dict):
            pages.append(page)
            continue
        rest = {k: v for k, v in page.items() if k != "tiles"}
        result.left |= _names(rest, ids)
        shown = {_entity(t) for t in _list(page.get("tiles")) if _simple(t)}
        tiles = []
        for tile in _list(page.get("tiles")):
            new = _tile(tile, ids, selected, page_name(page, index), result)
            if merge and new is not tile and _simple(tile) and _entity(tile) in ids:
                if (entity := _entity(new)) in shown and result.tiles[-1].id == tile.get("id"):
                    result.tiles[-1].removed = True
                    continue
                shown.add(entity)
            tiles.append(new)
        pages.append({**page, "tiles": tiles} if "tiles" in page else page)
    if any(t.selected for t in result.tiles):
        result.layout = {**layout, "pages": pages}
    return result


def shown_together(layout: Mapping[str, Any]) -> Iterator[tuple[str, str, list[str]]]:
    """The entities with a tile, for each page, or for each section with a title.

    Returns the name of the page, the title of the section, and the entities.
    """
    for index, page in enumerate(layout.get("pages") or []):
        if not isinstance(page, dict):
            continue
        blocks: dict[str, list[str]] = {}
        for tile in _list(page.get("tiles")):
            if entity := _entity(tile):
                blocks.setdefault(_section(page, tile), []).append(entity)
        for title, entities in blocks.items():
            yield page_name(page, index), title, entities


# ---- one tile ----


def _tile(
    tile: Any,
    ids: Mapping[str, str],
    selected: Collection[str] | None,
    page: str,
    result: Tiles,
) -> Any:
    """The tile, and the keys in it, each with its own choice."""
    if not isinstance(tile, dict):
        return tile
    children = tile.get("children")
    own = {k: v for k, v in tile.items() if k != "children"}
    changed = _changed(own, ids, page, selected, result)
    if isinstance(children, list):
        keys = [_changed(key, ids, page, selected, result) for key in children]
        if any(a is not b for a, b in zip(keys, children, strict=True)):
            return {**changed, "children": keys}
        changed = own if changed is own else {**changed, "children": children}
    return tile if changed is own else changed


def _changed(
    tile: Any,
    ids: Mapping[str, str],
    page: str,
    selected: Collection[str] | None,
    result: Tiles,
) -> Any:
    if not isinstance(tile, dict) or not _names(tile, ids):
        return tile
    try:
        new = _value(_own_action(tile, ids), ids)
    except _NotCertain:
        result.left = True
        return tile
    label = (tile.get("appearance") or {}).get("label")
    found = Tile(
        str(tile.get("id")),
        label if isinstance(label, str) else "",
        page,
        sorted(e for e in ids if _names(tile, {e: ""})),
        selected is None or str(tile.get("id")) in selected,
    )
    result.tiles.append(found)
    return new if found.selected else tile


class _NotCertain(Exception):
    """The tile cannot change."""


def _own_action(tile: dict[str, Any], ids: Mapping[str, str]) -> dict[str, Any]:
    """An action for a tap has no target: it is for the entity of the tile."""
    interaction = tile.get("interaction")
    action = interaction.get("action") if isinstance(interaction, dict) else None
    entity = _entity(tile)
    if not isinstance(action, dict) or entity not in ids:
        return tile
    return {**tile, "interaction": {**interaction, "action": _press(action, entity, ids)}}


def _press(press: dict[str, Any], entity: str, ids: Mapping[str, str]) -> dict[str, Any]:
    """An action for this entity, with the name that the new entity needs."""
    domain, _, verb = str(press.get("action")).partition(".")
    old, new = (e.split(".", 1)[0] for e in (entity, ids[entity]))
    if old == new or domain == "homeassistant":
        return press
    if domain != old or verb not in _VERBS or press.get("data"):
        raise _NotCertain
    return {**press, "action": f"{new}.{verb}"}


def _value(value: Any, ids: Mapping[str, str]) -> Any:
    if isinstance(value, dict):
        if isinstance(value.get("action"), str) and value.get("target") in ids:
            value = _press(value, value["target"], ids)
        return {k: _value(v, ids) for k, v in value.items()}
    if isinstance(value, list):
        return [_value(v, ids) for v in value]
    if isinstance(value, str) and value not in ids and _names(value, ids):
        raise _NotCertain
    return ids.get(value, value) if isinstance(value, str) else value


# ---- what is in a tile ----


def _list(value: Any) -> list[Any]:
    return value if isinstance(value, list) else []


def _entity(tile: Any) -> str:
    """The entity that a tile is for; empty for a tile of another kind."""
    content = tile.get("content") if isinstance(tile, dict) else None
    if not isinstance(content, dict) or content.get("kind") != "entity":
        return ""
    entity = content.get("entityId")
    return entity if isinstance(entity, str) else ""


def _simple(tile: Any) -> bool:
    """A tile that only shows its entity, and has no action or press of its own."""
    interaction = tile.get("interaction") if isinstance(tile, dict) else None
    own = {"action", "button"} & set(interaction) if isinstance(interaction, dict) else set()
    return bool(_entity(tile)) and not own and not tile.get("children")


def _names(value: Any, ids: Mapping[str, str]) -> bool:
    if isinstance(value, dict):
        return any(_names(v, ids) for v in value.values())
    if isinstance(value, list):
        return any(_names(v, ids) for v in value)
    return isinstance(value, str) and any(
        e in value and re.search(rf"(?<![\w.]){re.escape(e)}(?!\w)", value) for e in ids
    )


def _section(page: Mapping[str, Any], tile: Mapping[str, Any]) -> str:
    """The title of the section that has the tile, by its place on the page."""
    try:
        place = tile["placement"]
        for section in page.get("sections") or []:
            block = section["placement"]
            if all(
                block[start] <= place[start]
                and place[start] + place[size] <= block[start] + block[size]
                for start, size in (("row", "rows"), ("column", "columns"))
            ):
                return str(section.get("title") or "").strip()
    except (KeyError, TypeError):
        pass
    return ""
