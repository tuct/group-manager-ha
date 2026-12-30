"""The tiles of a Tessera screen, with other entities in their place."""

from __future__ import annotations

from copy import deepcopy
from typing import Any

import pytest

from custom_components.group_manager.tiles import page_name, replace_on_tiles, shown_together

GROUP = "light.group_desk"
IDS = {"light.a": GROUP, "light.b": GROUP}


def tile(entity_id: str, row: int = 0, column: int = 0, label: str = "", **more: Any) -> Any:
    """A tile as Tessera keeps it."""
    return {
        "id": f"id{row}{column}",
        "content": {"kind": "entity", "entityId": entity_id},
        "placement": {"row": row, "column": column, "rows": 1, "columns": 1},
        "appearance": {"label": label},
        "interaction": {},
        **more,
    }


def layout(*pages: list[Any], **more: Any) -> dict[str, Any]:
    """A layout with these tiles on its pages."""
    return {
        "title": "Desk",
        "homePageId": "p0",
        "pages": [
            {
                "id": f"p{i}",
                "topbar": {"title": {"source": "screen"}, "leading": [], "trailing": []},
                "tiles": tiles,
                **more,
            }
            for i, tiles in enumerate(pages)
        ],
    }


def entities(config: dict[str, Any]) -> list[list[Any]]:
    """The entity of each tile, by page."""
    return [[t["content"].get("entityId") for t in p["tiles"]] for p in config["pages"]]


def test_group_in_place_of_tiles() -> None:
    """Only the selected tiles change, and one tile for the group is enough on a page."""
    config = layout([tile("light.a", label="Lamp"), tile("light.b", 1), tile("light.c", 2)])
    config["pages"].append({**layout([tile("light.b", 3)])["pages"][0], "id": "p1"})
    before = deepcopy(config)
    none = replace_on_tiles(config, IDS, (), merge=True)
    assert none.layout is config
    assert [(t.id, t.title, t.page, t.members, t.selected) for t in none.tiles] == [
        ("id00", "Lamp", "Page 1", ["light.a"], False),
        ("id10", "", "Page 1", ["light.b"], False),
        ("id30", "", "Page 2", ["light.b"], False),
    ]
    one = replace_on_tiles(config, IDS, {"id10"}, merge=True)
    assert entities(one.layout) == [["light.a", GROUP, "light.c"], ["light.b"]]
    every = replace_on_tiles(config, IDS, merge=True)
    assert entities(every.layout) == [[GROUP, "light.c"], [GROUP]]
    assert [t.removed for t in every.tiles] == [False, True, False]
    # the tile keeps its place, its name and its id
    assert every.layout["pages"][0]["tiles"][0] == tile(GROUP, label="Lamp")
    # the page has a tile for the group already
    there = replace_on_tiles(layout([tile("light.a"), tile(GROUP, 1)]), IDS, merge=True)
    assert entities(there.layout) == [[GROUP]]
    assert config == before


def test_presses_and_other_places() -> None:
    """The target of a press, an option and a key below a clock change; such a tile stays."""
    press = {"button": {"tap": {"action": "light.toggle", "target": "light.b"}}}
    clock = {
        "id": "clock",
        "content": {"kind": "builtin", "name": "clock"},
        "children": [{**tile("light.a"), "id": "key"}, {**tile("light.c"), "id": "other"}],
    }
    plugin = {"id": "plugin", "content": {"kind": "plugin", "options": {"lamps": ["light.a"]}}}
    config = layout([tile("light.a"), tile("light.b", 1, interaction=press), clock, plugin])
    result = replace_on_tiles(config, IDS, merge=True)
    first, second, third, fourth = result.layout["pages"][0]["tiles"]
    assert first["content"]["entityId"] == second["content"]["entityId"] == GROUP
    assert second["interaction"]["button"]["tap"]["target"] == GROUP
    assert [k["content"]["entityId"] for k in third["children"]] == [GROUP, "light.c"]
    assert fourth["content"]["options"] == {"lamps": [GROUP]}
    assert [t.id for t in result.tiles] == ["id00", "id10", "key", "plugin"]
    assert not result.left


@pytest.mark.parametrize(
    ("interaction", "expected"),
    [
        ({"action": {"action": "switch.toggle"}}, {"action": {"action": "light.toggle"}}),
        (
            {"action": {"action": "homeassistant.turn_on"}},
            {"action": {"action": "homeassistant.turn_on"}},
        ),
        (
            {"button": {"tap": {"action": "switch.turn_off", "target": "switch.a"}}},
            {"button": {"tap": {"action": "light.turn_off", "target": "light.a"}}},
        ),
        ({"action": {"action": "switch.special"}}, None),
        ({"button": {"tap": {"action": "other.do", "target": "switch.a"}}}, None),
    ],
)
def test_switch_to_light(interaction: Any, expected: Any) -> None:
    """The action gets the domain of the light; one that a light does not have stays."""
    config = layout([tile("switch.a", interaction=interaction)])
    result = replace_on_tiles(config, {"switch.a": "light.a"})
    if expected is None:
        assert (result.left, result.layout, result.tiles) == (True, config, [])
        return
    assert result.layout["pages"][0]["tiles"] == [tile("light.a", interaction=expected)]
    assert not result.left


def test_not_certain() -> None:
    """A template or a top bar with the light is for the user."""
    text = {"id": "t", "content": {"kind": "builtin"}, "appearance": {"t": "{{ 'light.a' }}"}}
    assert replace_on_tiles(layout([text]), IDS).left
    assert not replace_on_tiles(layout([{**text, "appearance": {"t": "light.a_2"}}]), IDS).left
    bar = layout([], topbar={"trailing": [{"type": "entity", "entity": "light.a"}]})
    assert replace_on_tiles(bar, IDS).left
    assert replace_on_tiles({"pages": [None, {"tiles": None}]}, IDS).tiles == []


def test_shown_together() -> None:
    """By page, and by a section with a title."""
    sections = [
        {"title": "Desk", "placement": {"row": 0, "column": 0, "rows": 1, "columns": 2}},
        {"title": "Broken"},
    ]
    config = layout(
        [tile("light.a"), tile("light.b", 0, 1), tile("light.c", 1), {"content": None}],
        sections=sections[:1],
    )
    assert list(shown_together(config)) == [
        ("Page 1", "Desk", ["light.a", "light.b"]),
        ("Page 1", "", ["light.c"]),
    ]
    config["pages"][0]["sections"] = sections[1:]
    assert [e for _, _, e in shown_together(config)] == [["light.a", "light.b", "light.c"]]
    assert list(shown_together({})) == []


def test_page_name() -> None:
    """The text of the top bar, if it is not the one of the screen."""
    text = {"topbar": {"title": {"source": "text", "text": " Climate "}}}
    assert [page_name(text, 0), page_name({}, 1), page_name({"title": "Old"}, 2)] == [
        "Climate",
        "Page 2",
        "Old",
    ]
