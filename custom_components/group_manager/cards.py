"""Put a group in place of its members on a dashboard, card by card.

It changes a copy and saves nothing. The user selects the cards. If a view then
has two cards of one type for the group, only the first one stays.

A group can get more lights (more): their cards are choices of their own, also if
a card shows both. These choices have the mark ADDED at the end of the id.
"""

from __future__ import annotations

from collections.abc import Collection
from dataclasses import dataclass, field
from typing import Any

from .replace import Entities, replace

# where a view, section or card has other cards
_LISTS = ("cards", "badges", "sections")
# what decides if a card shows; it continues to ask the separate light
_RULES = frozenset({"conditions", "state_filter", "visibility"})
ADDED = "+"


@dataclass(slots=True)
class Card:
    """A card that shows members of the group."""

    id: str  # its place on the dashboard, for example views/0/cards/3
    type: str
    title: str  # its own name, if it has one
    view: str
    members: list[str]
    selected: bool = False
    removed: bool = False  # selected, and the view already has such a card for the group
    added: bool = False  # for the lights that the group gets


@dataclass(slots=True)
class Cards:
    """A dashboard with the group on the selected cards."""

    config: dict[str, Any]
    cards: list[Card] = field(default_factory=list)
    left: bool = False  # a card names a member in a way that is not certain


def use_on_cards(
    config: dict[str, Any],
    group: str,
    members: Collection[str],
    selected: Collection[str],
    more: Collection[str] = (),
) -> Cards:
    """The dashboard with the group. The one given does not change."""
    result = Cards(config)
    views = config.get("views")
    if not isinstance(views, list):
        return result
    new = []
    for index, view in enumerate(views):
        if not isinstance(view, dict):
            new.append(view)
            continue
        name = str(view.get("title") or "").strip() or f"View {index + 1}"
        changed = _View(group, (members, more), selected, name, result)
        new.append(changed.inside(view, f"views/{index}"))
    result.config = {**config, "views": new}
    return result


class _View:
    def __init__(
        self,
        group: str,
        lights: tuple[Collection[str], Collection[str]],
        selected: Collection[str],
        name: str,
        result: Cards,
    ) -> None:
        self.group = group
        members, more = lights
        self.parts = [
            (mark, Entities(dict.fromkeys(ids, group)))
            for mark, ids in (("", members), (ADDED, more))
            if ids
        ]
        self.selected = selected
        self.name = name
        self.result = result
        self.shown: set[str] = set()  # the types of the simple cards for the group

    def inside(self, part: dict[str, Any], path: str) -> dict[str, Any]:
        """A view, a section or a card, with the cards in it changed."""
        new = dict(part)
        self._look(part)
        for key in _LISTS:
            if isinstance(part.get(key), list):
                cards = [
                    self._card(card, f"{path}/{key}/{index}", key)
                    for index, card in enumerate(part[key])
                ]
                new[key] = [card for card in cards if card is not None]
        if isinstance(card := part.get("card"), dict):
            new["card"] = self._card(card, f"{path}/card", None)
        if isinstance(header := part.get("header"), dict) and "card" in header:
            new["header"] = self.inside(header, f"{path}/header")
        return new

    def _look(self, part: Any) -> None:
        """Find the simple cards that show the group already."""
        if isinstance(part, dict):
            if part.get("entity") == self.group and "type" in part:
                self.shown.add(part["type"])
            for key in _LISTS:
                self._look(part.get(key))
        elif isinstance(part, list):
            for item in part:
                self._look(item)

    def _card(self, card: Any, path: str, place: str | None) -> Any:
        """The card; None if the view does not need it any more."""
        if isinstance(card, str):  # a badge can be only an entity id
            own, inner = {"entity": card}, {}
        elif isinstance(card, dict):
            if place == "sections":
                return self.inside(card, path)
            nested = {*_LISTS, "card"}
            own = {k: v for k, v in card.items() if k not in nested and k not in _RULES}
            inner = {k: v for k, v in card.items() if k in nested}
        else:
            return card
        rest = self.inside(inner, path) if inner else {}
        new = own
        for mark, entities in self.parts:
            replaced = replace(new, entities)
            if not replaced.changed:
                self.result.left |= bool(replaced.notes) and not mark
                continue
            found = Card(
                path + mark,
                str(own.get("type", "")) or ("badge" if place == "badges" else ""),
                str(own.get("title") or own.get("name") or ""),
                self.name,
                sorted(m for m in entities.ids if _names(new, m, self.group)),
                path + mark in self.selected,
                added=bool(mark),
            )
            self.result.cards.append(found)
            if not found.selected:
                continue
            if new.get("entity") in entities.ids and place is not None and not inner:
                if found.type in self.shown:
                    found.removed = True
                    return None
                self.shown.add(found.type)
            new = {k: replaced.config.get(k, v) for k, v in new.items()}
            if isinstance(new.get("entities"), list):
                new["entities"] = self._once(new["entities"])
        if isinstance(card, str):
            return new["entity"]
        return {**{k: new.get(k, v) for k, v in card.items()}, **rest}

    def _once(self, rows: list[Any]) -> list[Any]:
        """The rows of a card, with only one for the group."""
        new: list[Any] = []
        seen = False
        for row in rows:
            entity = row.get("entity") if isinstance(row, dict) else row
            if entity == self.group:
                if seen:
                    continue
                seen = True
            new.append(row)
        return new


def _names(own: dict[str, Any], member: str, group: str) -> bool:
    return replace(own, Entities({member: group})).changed
