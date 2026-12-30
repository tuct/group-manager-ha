"""Where the members of a group are used: the choices, the changes, and the way back."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
import copy
from pathlib import Path
from typing import Any, ClassVar
from unittest.mock import patch

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
import yaml

from custom_components.group_manager.cards import use_on_cards
from custom_components.group_manager.helpers_flow import async_create, async_delete
from custom_components.group_manager.model import Control
from custom_components.group_manager.screens import Place, Screen
from homeassistant.config_entries import ConfigSubentryData
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.setup import async_setup_component

from .conftest import add_entity, setup_group_manager
from .test_tiles import layout, tile
from .test_use_group import ALL, A, B, act, on

GROUP = "light.group_outdoor"
MEMBERS = ["light.a", "light.b"]
TILE_A, TILE_B = ({"type": "tile", "entity": e} for e in MEMBERS)
TILE = {"type": "tile", "entity": GROUP}


def board(*cards: Any) -> dict[str, Any]:
    """A dashboard with one view."""
    return {"views": [{"title": "Home", "cards": list(cards)}]}


@pytest.mark.parametrize(
    ("cards", "selected", "expected"),
    [
        pytest.param([TILE_A, TILE_B], [], [TILE_A, TILE_B], id="none"),
        pytest.param([TILE_A, TILE_B], [1], [TILE_A, TILE], id="one"),
        pytest.param([TILE_A, TILE_B], [0, 1], [TILE], id="one card for the group"),
        pytest.param([TILE, TILE_B], [1], [TILE], id="the group is there"),
        pytest.param(
            [TILE_A, {"type": "light", "entity": "light.b"}],
            [0, 1],
            [TILE, {"type": "light", "entity": GROUP}],
            id="two types",
        ),
        pytest.param(
            [{"type": "entities", "entities": ["light.a", {"entity": "light.b"}, "sensor.x"]}],
            [0],
            [{"type": "entities", "entities": [GROUP, "sensor.x"]}],
            id="a list",
        ),
        pytest.param(
            [{"type": "button", "tap_action": {**A, "action": "perform-action"}}],
            [0],
            [
                {
                    "type": "button",
                    "tap_action": {"action": "perform-action", "target": {"entity_id": [GROUP]}},
                }
            ],
            id="an action",
        ),
        pytest.param(
            [{**TILE_A, "visibility": [{"condition": "state", "entity": "light.a"}]}],
            [0],
            [{**TILE, "visibility": [{"condition": "state", "entity": "light.a"}]}],
            id="when it shows stays",
        ),
        pytest.param([{"type": "markdown", "content": "x"}, "x", 5], [0], None, id="no use"),
    ],
)
def test_cards(cards: list[Any], selected: list[int], expected: list[Any] | None) -> None:
    """Only the selected cards change."""
    before = board(*cards)
    saved = copy.deepcopy(before)
    result = use_on_cards(before, GROUP, MEMBERS, [f"views/0/cards/{i}" for i in selected])
    assert result.config == board(*(cards if expected is None else expected))
    assert before == saved


def test_nested_cards() -> None:
    """Cards in stacks, sections, conditional cards, the header, and badges."""
    config = {
        "views": [
            {
                "badges": ["light.a", {"type": "entity", "entity": "light.b"}],
                "header": {"card": TILE_A},
                "sections": [
                    {"type": "grid", "cards": [{"type": "vertical-stack", "cards": [TILE_A]}]},
                    {"cards": [{"type": "conditional", "conditions": [], "card": TILE_B}]},
                ],
            },
            "x",
        ]
    }
    ids = [c.id for c in use_on_cards(config, GROUP, MEMBERS, []).cards]
    assert ids == [
        "views/0/badges/0",
        "views/0/badges/1",
        "views/0/sections/0/cards/0/cards/0",
        "views/0/sections/1/cards/0/card",
        "views/0/header/card",
    ]
    result = use_on_cards(config, GROUP, MEMBERS, ids).config["views"][0]
    assert result["badges"] == [GROUP, {"type": "entity", "entity": GROUP}]
    assert result["sections"][0]["cards"][0]["cards"] == [TILE]
    assert result["sections"][1]["cards"][0]["card"] == TILE
    assert use_on_cards({"strategy": {}}, GROUP, MEMBERS, []).cards == []


PLUG = {"type": "tile", "entity": "light.plug"}
LIST = {"type": "entities", "entities": ["light.a", "light.plug", "sensor.x"]}


@pytest.mark.parametrize(
    ("cards", "selected", "expected"),
    [
        pytest.param([TILE_A, PLUG], ["0"], [TILE, PLUG], id="the added light keeps its card"),
        pytest.param([TILE_A, PLUG], ["0", "1+"], [TILE], id="one card for both"),
        pytest.param([PLUG], ["0+"], [TILE], id="only the added light"),
        pytest.param(
            [LIST],
            ["0"],
            [{**LIST, "entities": [GROUP, "light.plug", "sensor.x"]}],
            id="its row stays in a list",
        ),
        pytest.param(
            [LIST], ["0", "0+"], [{**LIST, "entities": [GROUP, "sensor.x"]}], id="one row for both"
        ),
        pytest.param(
            [LIST],
            ["0+"],
            [{**LIST, "entities": ["light.a", GROUP, "sensor.x"]}],
            id="only its row",
        ),
    ],
)
def test_cards_of_added_lights(cards: list[Any], selected: list[str], expected: list[Any]) -> None:
    """A light that the group gets has choices of its own, also on a card with a member."""
    paths = [f"views/0/cards/{i}" for i in selected]
    result = use_on_cards(board(*cards), GROUP, ["light.a"], paths, ["light.plug"])
    assert result.config == board(*expected)
    assert {c.id for c in result.cards if c.added} == {
        f"views/0/cards/{i}+" for i, c in enumerate(cards) if "light.plug" in str(c)
    }


class Dashboard:
    """A dashboard that the panel can save."""

    mode = "storage"
    config: ClassVar = {"title": "Home"}

    def __init__(self) -> None:
        self.content = board(TILE_A, TILE_B)

    async def async_load(self, _force: bool) -> dict[str, Any]:
        """Its configuration."""
        return self.content


type Send = Callable[..., Awaitable[dict[str, Any]]]


@pytest.fixture
async def house(hass: HomeAssistant, hass_ws_client, group_setup: None, tmp_path: Path) -> Any:
    """Two lights and their group, used in all kinds of places."""
    hass.config.config_dir = str(tmp_path)
    for entity_id in MEMBERS:
        add_entity(hass, "demo", entity_id)
    base = {"triggers": [{"trigger": "event", "event_type": "x"}]}
    registry_id = er.async_get(hass).async_get("light.b").id
    step = {"type": "turn_off", "device_id": "d", "domain": "light"}
    saved = [
        {"id": "on", "alias": "On", **base, "actions": [on("light.a", brightness_pct=45), B]},
        {"id": "one", "alias": "One", **base, "actions": [{**step, "entity_id": registry_id}]},
        {"id": "odd", "alias": "Odd", **base, "actions": [A, act("light.turn_off", "light.b")]},
        {"id": "tpl", "alias": "Template", **base, "actions": [on("{{ 'light.a' }}")]},
        {"id": "state", "alias": "State", **base, "actions": [on("{{ states('light.a') }}")]},
        {"id": "none", "alias": "None", **base, "actions": [on("light.x")]},
    ]
    in_yaml = {"id": "y", "alias": "In YAML", **base, "actions": [A, B]}
    path = tmp_path / "automations.yaml"
    path.write_text(yaml.safe_dump(saved), encoding="utf-8")
    with patch("homeassistant.components.blueprint.models.DomainBlueprints", autospec=True):
        config = {"automation": [*saved, in_yaml]}
        assert await async_setup_component(hass, "automation", config)
    dashboard = Dashboard()
    hass.data["lovelace"] = type("Data", (), {"dashboards": {"home": dashboard}})
    binding = ConfigSubentryData(
        data={"node_id": 1, "channel": 1, "target": "light.a", "hold_target": "light.z"},
        subentry_type="binding",
        title="Wheel · CH 1",
        unique_id=None,
    )
    remote = MockConfigEntry(domain="ikea_bilresa", subentries_data=[binding])
    remote.add_to_hass(hass)
    entry_id = await async_create(hass, domain="light", name="Outdoor", entities=MEMBERS)
    await hass.async_block_till_done()
    index = (await setup_group_manager(hass)).runtime_data
    index.group_usage._controls = lambda: [Control("z", "zha", "Dimmer", {"light.a": []})]
    index.group_usage._screens = lambda: [
        Screen("tessera:t", "tessera", "Hall", "/t", [Place("Page 1", ["light.a"])])
    ]
    client = await hass_ws_client(hass)

    async def send(step: str, **data: Any) -> dict[str, Any]:
        await client.send_json_auto_id(
            {"type": f"group_manager/use_group/{step}", "group": f"helper:{entry_id}", **data}
        )
        return await client.receive_json()

    def save(item: dict[str, Any]) -> None:
        """As the panel does."""
        if item["kind"] == "dashboard":
            assert dashboard.content == item["before"]
            dashboard.content = item["after"]
            return
        content = yaml.safe_load(path.read_text(encoding="utf-8"))
        [place] = [i for i, c in enumerate(content) if c["id"] == item["key"]]
        assert content[place] == item["before"]
        content[place] = item["after"]
        path.write_text(yaml.safe_dump(content), encoding="utf-8")

    return type(
        "House",
        (),
        {
            "send": staticmethod(send),
            "client": client,
            "save": staticmethod(save),
            "entry_id": entry_id,
            "remote": remote,
            "dashboard": dashboard,
            "saved": saved,
            "registry_id": registry_id,
        },
    )


async def test_tiles(hass: HomeAssistant, house: Any, hass_admin_user) -> None:
    """The tiles of a Tessera screen change through the app, and back."""
    index = hass.config_entries.async_entries("group_manager")[0].runtime_data
    screen = Screen("tessera:text.t", "tessera", "Hall", "/t", entity_id="text.t")
    screen.layout = before = layout([tile("light.a"), tile("light.b", 1), tile("light.x", 2)])
    index.group_usage._screens = lambda: [screen]
    saved = []

    async def save(user_id: str, entity_id: str, expected: list[Any], new: Any) -> None:
        assert (user_id, entity_id) == (hass_admin_user.id, "text.t")
        assert screen.layout in expected
        saved.append(new)
        screen.layout = new

    index.group_usage._save_screen = save
    [item] = [i for i in (await house.send("preview"))["result"]["items"] if i["name"] == "Hall"]
    assert [(c["view"], c["lights"], c["extra"], c["selected"]) for c in item["choices"]] == [
        ("Page 1", ["light.a"], ["light.b"], False),
        ("Page 1", ["light.b"], ["light.a"], False),
    ]
    assert (item["key"], item["left"], item["change"]) == ("text.t", [], False)
    selected = [c["id"] for c in item["choices"]]
    items = (await house.send("start", selected=selected))["result"]["items"]
    [item] = [i for i in items if i["kind"] == "tessera"]
    assert [c["removed"] for c in item["choices"]] == [False, True]
    group = f"helper:{house.entry_id}"

    async def tiles(**data: Any) -> dict[str, Any]:
        message = {"type": "group_manager/tiles", "group": group, "screen": "text.t"} | data
        await house.client.send_json_auto_id(message)
        return await house.client.receive_json()

    assert (await tiles())["success"]
    assert saved == [item["after"]] == [layout([tile(GROUP), tile("light.x", 2)])]
    [back] = (await house.send("preview"))["result"]["back"]
    assert (back["kind"], back["ready"], back["after"]) == ("tessera", True, before)
    assert (await tiles(back=True))["success"]
    assert screen.layout == before
    assert (await tiles(screen="text.other"))["error"]["code"] == "not_found"


async def test_choices(hass: HomeAssistant, house: Any) -> None:
    """Selected from the start: only what already switches all members together."""
    result = (await house.send("preview"))["result"]
    items = {i["name"]: i for i in result["items"]}
    assert {n: ([c["selected"] for c in i["choices"]], i["left"]) for n, i in items.items()} == {
        "On": ([True], []),
        "One": ([False], []),
        "Odd": ([], ["apart"]),
        "State": ([], ["template"]),
        "Template": ([False], []),
        "Home": ([False, False], []),
        "Wheel · CH 1": ([False], []),
        "In YAML": ([], ["yaml"]),
        "Dimmer": ([], ["device"]),
        "Hall": ([], ["tessera"]),
    }
    assert items["On"]["after"]["actions"] == [
        {**ALL, "target": {"entity_id": GROUP}, "data": {"brightness_pct": 45}}
    ]
    assert (items["On"]["choices"][0]["brightness"], items["On"]["choices"][0]["actions"]) == (
        "45%",
        2,
    )
    assert (items["One"]["choices"][0]["lights"], items["One"]["choices"][0]["extra"]) == (
        ["light.b"],
        ["light.a"],
    )
    assert not items["One"]["change"]
    assert result["back"] == []
    everything = [c["id"] for i in result["items"] for c in i["choices"]]
    result = (await house.send("preview", selected=everything))["result"]
    items = {i["name"]: i for i in result["items"]}
    assert items["Home"]["after"] == board(TILE)
    assert [c["removed"] for c in items["Home"]["choices"]] == [False, True]
    assert items["Wheel · CH 1"]["after"] == {"target": GROUP, "hold_target": "light.z"}
    # people can read the registry id of a device step
    assert result["names"] == {house.registry_id: "light.b"}


async def test_there_and_back(hass: HomeAssistant, house: Any, hass_storage) -> None:
    """Use the group in some places, then in more, then go back in each."""
    wheel = next(iter(house.remote.subentries))
    first = ["automation:one#some", f"bilresa:{wheel}#target"]
    items = (await house.send("start", selected=first))["result"]["items"]
    changed = [i for i in items if i["change"]]
    assert [i["kind"] for i in changed] == ["automation", "bilresa"]
    house.save(changed[0])
    assert (await house.send("remote", subentry_id=wheel))["success"]
    assert dict(house.remote.subentries[wheel].data) == {
        "node_id": 1,
        "channel": 1,
        "target": GROUP,
        "hold_target": "light.z",
    }
    # card by card: the way back is to the state before the first selection
    for _ in range(2):
        items = (await house.send("start", selected=["dashboard:home#views/0/cards/1"]))["result"]
        for item in items["items"]:
            if item["change"]:
                house.save(item)
        house_selected = ["dashboard:home#views/0/cards/0"]
        items = (await house.send("start", selected=house_selected))["result"]["items"]
        for item in items:
            if item["change"]:
                house.save(item)
    assert house.dashboard.content == board(TILE)

    back = {b["kind"]: b for b in (await house.send("preview"))["result"]["back"]}
    assert {k: b["ready"] for k, b in back.items()} == {
        "automation": True,
        "bilresa": True,
        "dashboard": True,
    }
    house.save(back["automation"])
    house.save(back["dashboard"])
    assert (await house.send("remote", subentry_id=wheel, back=True))["success"]
    assert house.dashboard.content == board(TILE_A, TILE_B)
    assert house.remote.subentries[wheel].data["target"] == "light.a"
    result = (await house.send("preview"))["result"]
    assert result["back"] == []
    one = next(i for i in result["items"] if i["key"] == "one")
    assert one["choices"][0]["selected"] is False
    assert len(hass_storage["group_manager.group_usage"]["data"]["groups"]) == 1


async def test_not_ready_to_go_back(hass: HomeAssistant, house: Any) -> None:
    """What somebody changed, or what needs a light that is gone, stays."""
    start = await house.send("start", selected=["automation:on#all"])
    [item] = [i for i in start["result"]["items"] if i["change"]]
    house.save(item)
    hass.states.async_remove("light.b")
    [back] = (await house.send("preview"))["result"]["back"]
    assert (back["ready"], back["after"]) == (False, None)
    hass.states.async_set("light.b", "on")
    house.save({**item, "before": item["after"], "after": {**item["after"], "alias": "New"}})
    [back] = (await house.send("preview"))["result"]["back"]
    assert (back["ready"], back["name"]) == (False, "New")


async def test_errors(hass: HomeAssistant, house: Any) -> None:
    """A group or a binding that is gone, and one that changed."""
    assert (await house.send("remote", subentry_id="x"))["error"]["code"] == "not_found"
    wheel = next(iter(house.remote.subentries))
    await house.send("start", selected=[f"bilresa:{wheel}#target"])
    subentry = house.remote.subentries[wheel]
    hass.config_entries.async_update_subentry(
        house.remote, subentry, data={**subentry.data, "target": "light.z"}
    )
    assert (await house.send("remote", subentry_id=wheel))["error"]["code"] == "invalid"
    await async_delete(hass, house.entry_id)
    await hass.async_block_till_done()
    assert (await house.send("preview"))["error"]["code"] == "not_found"


async def test_a_member_in_place_of_the_group(hass: HomeAssistant, house: Any) -> None:
    """Before the user deletes the group: each use of it gets one of its members."""
    wheel = next(iter(house.remote.subentries))
    selected = [
        "automation:tpl#template",
        f"bilresa:{wheel}#target",
        "dashboard:home#views/0/cards/0",
    ]
    items = (await house.send("start", part="light.a", selected=selected))["result"]["items"]
    for item in items:
        if item["change"] and item["kind"] != "bilresa":
            house.save(item)
    assert (await house.send("remote", subentry_id=wheel))["success"]
    assert house.remote.subentries[wheel].data["target"] == GROUP

    result = (await house.send("preview", to="light.a"))["result"]
    changed = {i["name"]: i for i in result["items"] if i["change"]}
    assert changed.keys() == {"Template", "Home", "Wheel · CH 1"}
    assert all(c["selected"] for i in changed.values() for c in i["choices"])
    assert (result["back"], result["off"]) == ([], [])
    everything = [c["id"] for i in changed.values() for c in i["choices"]]
    items = (await house.send("start", to="light.a", selected=everything))["result"]["items"]
    for item in items:
        if item["change"] and item["kind"] != "bilresa":
            house.save(item)
    assert (await house.send("remote", subentry_id=wheel))["success"]
    assert house.remote.subentries[wheel].data["target"] == "light.a"
    assert house.dashboard.content == board(TILE_A, TILE_B)
    result = (await house.send("preview", to="light.a"))["result"]
    assert not any(i["change"] for i in result["items"])
    assert (await house.send("preview", to="light.z"))["error"]["code"] == "invalid"


async def test_group_around_a_member(hass: HomeAssistant, house: Any) -> None:
    """The group is new, or not there yet: use it where one member is used now."""
    new = {"group": "", "part": "light.a", "name": "All of it"}
    result = (await house.send("preview", **new, skip=["automation.on"]))["result"]
    items = {i["name"]: i for i in result["items"]}
    assert {n: ([c["selected"] for c in i["choices"]], i["left"]) for n, i in items.items()} == {
        "Odd": ([True], []),
        "State": ([], ["template"]),
        "Template": ([True], []),
        "Home": ([True], []),
        "Wheel · CH 1": ([True], []),
        "In YAML": ([], ["yaml"]),
        "Dimmer": ([], ["device"]),
        "Hall": ([], ["tessera"]),
    }
    assert items["Odd"]["after"]["actions"][0]["target"] == {"entity_id": "light.group_all_of_it"}
    assert items["Template"]["after"]["actions"] == [
        {"action": "light.turn_on", "target": {"entity_id": "{{ 'light.group_all_of_it' }}"}}
    ]
    assert items["Odd"]["after"]["actions"][1] == act("light.turn_off", "light.b")

    # now it is there: the same choices
    selected = ["automation:odd#all"]
    result = (await house.send("start", part="light.a", selected=selected))["result"]
    [item] = [i for i in result["items"] if i["change"]]
    assert item["after"]["actions"][0]["target"] == {"entity_id": GROUP}
    assert item["choices"][0]["extra"] == ["light.b"]
    house.save(item)
    [back] = (await house.send("preview", part="light.a"))["result"]["back"]
    assert (back["key"], back["ready"]) == ("odd", True)
    error = (await house.send("start", group="", part="light.a", selected=[]))["error"]
    assert error["code"] == "not_found"


async def test_cards_of_the_lights_that_a_group_gets(hass: HomeAssistant, house: Any) -> None:
    """Only their cards and tiles, not selected; with a part, together with its uses."""
    add_entity(hass, "demo", "light.plug")
    index = hass.config_entries.async_entries("group_manager")[0].runtime_data
    screen = Screen("tessera:text.t", "tessera", "Hall", "/t", entity_id="text.t")
    screen.layout = layout([tile("light.plug"), tile("light.b", 1)])
    index.group_usage._screens = lambda: [screen]
    house.dashboard.content = board(TILE_A, PLUG)

    result = (await house.send("preview", add=["light.plug"]))["result"]
    assert [(i["name"], i["left"], i["change"]) for i in result["items"]] == [
        ("Home", [], False),
        ("Hall", [], False),
    ]
    choices = [c for i in result["items"] for c in i["choices"]]
    assert [(c["lights"], c["extra"], c["added"], c["selected"]) for c in choices] == [
        (["light.plug"], ["light.a", "light.b"], True, False)
    ] * 2
    selected = [choices[0]["id"]]
    result = (await house.send("start", add=["light.plug"], selected=selected))["result"]
    [item] = [i for i in result["items"] if i["change"]]
    assert item["after"] == board(TILE_A, TILE)
    house.save(item)
    [back] = (await house.send("preview"))["result"]["back"]
    assert (back["ready"], back["after"]) == (True, board(TILE_A, PLUG))

    house.dashboard.content = board(TILE_A, PLUG)
    new = {"group": "", "part": "light.a", "name": "All", "add": ["light.plug"]}
    items = (await house.send("preview", **new))["result"]["items"]
    [home] = [i for i in items if i["name"] == "Home"]
    assert [(c["added"], c["selected"]) for c in home["choices"]] == [(False, True), (True, False)]
    assert home["after"] == board({"type": "tile", "entity": "light.group_all"}, PLUG)
    [hall] = [i for i in items if i["name"] == "Hall"]
    assert [(c["added"], c["selected"]) for c in hall["choices"]] == [(True, False)]
