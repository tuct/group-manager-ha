"""Group Manager's own groups: lights, switches and native groups in one light."""

from __future__ import annotations

from typing import Any

import pytest

from custom_components.group_manager.const import DOMAIN, MECHANISM_NATIVE
from custom_components.group_manager.helpers_flow import HelperError, async_create
from custom_components.group_manager.index import GroupIndex
from custom_components.group_manager.model import Group, Member
from custom_components.group_manager.own_groups import make_layout
from custom_components.group_manager.sources import WARNING_OTHER_MEMBERS
from homeassistant.components.light import ColorMode
from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import Context, HomeAssistant
from homeassistant.helpers import area_registry as ar, entity_registry as er
from homeassistant.setup import async_setup_component

from .conftest import add_entity, setup_group_manager
from .test_link import FULL, NATIVE, SHELF, SOFA, STRIP, Lamp, Native

PLUG, GROUP = "switch.plug", "light.group_living"


class Plug(SwitchEntity):
    """A switch."""

    _attr_should_poll = False
    _attr_is_on = False

    def __init__(self) -> None:
        self.entity_id = PLUG
        self._attr_unique_id = "plug"
        self.commands: list[bool] = []

    async def async_turn_on(self, **kwargs: Any) -> None:
        """A command from Home Assistant."""
        self.commands.append(True)
        self._attr_is_on = True
        self.async_write_ha_state()

    async def async_turn_off(self, **kwargs: Any) -> None:
        """A command from Home Assistant."""
        self.commands.append(False)
        self._attr_is_on = False
        self.async_write_ha_state()


class Home:
    """A Zigbee group of two lamps, a strip and a plug."""

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self.sofa, self.shelf = Lamp(SOFA, FULL), Lamp(SHELF, FULL)
        self.native = Lamp(NATIVE, FULL, (self.sofa, self.shelf))
        self.strip, self.plug = Lamp(STRIP, FULL), Plug()
        self.source = Native()
        self.entry: ConfigEntry = None  # type: ignore[assignment]
        self.index: GroupIndex = None  # type: ignore[assignment]

    async def create(self, *members: str, **options: Any) -> str:
        """An own group."""
        key = await self.index.own.async_create(name="Living", entities=list(members), **options)
        await self.hass.async_block_till_done()
        return key

    async def call(self, service: str, **data: Any) -> None:
        """A command for the group."""
        await self.hass.services.async_call(
            "light", service, {"entity_id": GROUP, **data}, blocking=True, context=Context()
        )
        await self.hass.async_block_till_done()

    @property
    def sent(self) -> list[int]:
        """How many commands each one got."""
        every = (self.native, self.sofa, self.shelf, self.strip, self.plug)
        return [len(x.commands) for x in every]


@pytest.fixture
async def home(hass: HomeAssistant, group_setup: None) -> Home:
    """The lights, and Group Manager."""
    made = Home(hass)
    for domain in ("homeassistant", "light", "switch"):
        assert await async_setup_component(hass, domain, {})
    lamps = [made.sofa, made.shelf, made.native, made.strip]
    for lamp in lamps:
        lamp._attr_unique_id = lamp.entity_id
    await hass.data["light"].async_add_entities(lamps)
    await hass.data["switch"].async_add_entities([made.plug])
    made.entry = await setup_group_manager(hass)
    made.index = made.entry.runtime_data
    made.index.sources.append(made.source)
    return made


def _native(entity_id: str, *lights: str, warnings: list[str] | None = None) -> Group:
    members = [Member(x, x, "zigbee", "zha") for x in lights]
    return Group(
        id=entity_id,
        source="zha",
        name=entity_id,
        domain="light",
        mechanism=MECHANISM_NATIVE,
        entity_id=entity_id,
        members=members,
        warnings=warnings or [],
    )


def test_layout() -> None:
    """The largest native groups that have only lights of the group get the commands."""
    a, b, c, d = (f"light.{x}" for x in "abcd")
    small, large = _native("light.small", a, b), _native("light.large", a, b, c)
    groups = {g.entity_id: g for g in (small, large)}
    layout = make_layout([a, b, c, PLUG], groups)
    assert layout.shown == ("light.large", PLUG)
    assert set(layout.leaves) == {a, b, c, PLUG}
    assert layout.parts == (("light.large", (a, b, c)), (PLUG, ()))
    assert make_layout([a, b, d], groups).shown == ("light.small", d)
    assert make_layout([a, d], groups).shown == (a, d)
    # it controls something else too
    other = {"light.large": _native("light.large", a, b, warnings=[WARNING_OTHER_MEMBERS])}
    assert make_layout([a, b], other).shown == (a, b)
    # a light that is also in a selected native group gets no command of its own
    assert make_layout(["light.small", a, d], groups).parts == (("light.small", (a, b)), (d, ()))


async def test_commands(home: Home) -> None:
    """One command for the native group, and one for each other member."""
    await home.create(SOFA, SHELF, STRIP, PLUG)
    await home.call("turn_on", brightness=80)
    assert home.sent == [1, 0, 0, 1, 1]
    assert (home.sofa.brightness, home.strip.brightness, home.plug.is_on) == (80, 80, True)
    state = home.hass.states.get(GROUP)
    assert (state.state, state.attributes["brightness"]) == ("on", 80)
    assert set(state.attributes["entity_id"]) == {SOFA, SHELF, STRIP, PLUG}
    await home.call("turn_on", brightness=0)
    assert home.hass.states.get(GROUP).state == "off"
    assert home.plug.commands == [True, False]
    await home.call("toggle")
    assert home.sent == [3, 0, 0, 3, 3]


async def test_other_lights_with_the_same_id(home: Home) -> None:
    """A group with only a native group in it keeps its entity ID when the lights change."""
    key = await home.create(NATIVE)
    before = er.async_get(home.hass).async_get(GROUP)
    await home.call("turn_on", brightness=80)
    assert home.sent == [1, 0, 0, 0, 0]
    assert set(home.hass.states.get(GROUP).attributes["entity_id"]) == {SOFA, SHELF}
    # other lights replace the Zigbee ones
    await home.index.own.async_update_group(key, entities=[STRIP, PLUG])
    await home.hass.async_block_till_done()
    await home.call("turn_off")
    await home.call("turn_on")
    assert home.sent == [1, 0, 0, 2, 2]
    after = er.async_get(home.hass).async_get(GROUP)
    assert (after.id, after.unique_id) == (before.id, before.unique_id)


async def test_native_group_is_not_available(home: Home) -> None:
    """Then its lights get the commands."""
    await home.create(NATIVE, PLUG)
    home.native._attr_available = False
    home.native.async_write_ha_state()
    await home.call("turn_on")
    assert home.sent == [0, 1, 1, 0, 1]


async def test_member_fails(home: Home, monkeypatch: pytest.MonkeyPatch) -> None:
    """The others get their command, and the user sees the error."""
    await home.create(STRIP, PLUG)

    async def fail(**kwargs: Any) -> None:
        raise ValueError("no")

    monkeypatch.setattr(home.strip, "async_turn_on", fail)
    with pytest.raises(ValueError, match="no"):
        await home.call("turn_on")
    assert home.plug.is_on


async def test_only_the_switch_is_on(home: Home) -> None:
    """The group is on, with a color mode that it supports."""
    await home.create(STRIP, PLUG)
    await home.plug.async_turn_on()
    await home.hass.async_block_till_done()
    state = home.hass.states.get(GROUP)
    assert state.state == "on"
    assert state.attributes["color_mode"] in state.attributes["supported_color_modes"]
    assert ColorMode.ONOFF not in state.attributes["supported_color_modes"]


async def test_native_group_changes(home: Home) -> None:
    """A lamp that leaves the native group gets its own command."""
    await home.create(SOFA, SHELF, PLUG)
    home.source.found = {}
    home.index._notify()
    await home.call("turn_on")
    assert home.sent == [0, 1, 1, 0, 1]


async def test_edit_and_delete(home: Home) -> None:
    """Other members, another name, hidden members, and everything back at the end."""
    registry = er.async_get(home.hass)
    key = await home.create(STRIP, PLUG, hide_members=True)
    assert registry.async_get(PLUG).hidden_by is er.RegistryEntryHider.INTEGRATION
    own = home.index.own
    await own.async_update_group(key, name="Lounge", entities=[SOFA, PLUG], hide_members=True)
    await home.hass.async_block_till_done()
    assert registry.async_get(STRIP).hidden_by is None
    assert registry.async_get(SOFA).hidden_by is not None
    state = home.hass.states.get(GROUP)
    assert (state.name, state.attributes["entity_id"]) == ("Lounge", [SOFA, PLUG])
    for entities in ([], [GROUP], ["light.gone"], ["sensor.x"], [SOFA, SOFA]):
        with pytest.raises(HelperError):
            await own.async_update_group(key, entities=entities)
    await own.async_delete(key)
    await home.hass.async_block_till_done()
    assert home.hass.states.get(GROUP) is None
    assert registry.async_get(GROUP) is None
    assert registry.async_get(PLUG).hidden_by is None
    assert not home.entry.subentries


async def test_reload_and_rename(home: Home) -> None:
    """The group is there after a reload, and follows a member with another entity ID."""
    key = await home.create(STRIP, PLUG)
    er.async_get(home.hass).async_update_entity(PLUG, new_entity_id="switch.other")
    await home.hass.async_block_till_done()
    assert home.entry.subentries[key].data["entities"] == [STRIP, "switch.other"]
    assert await home.hass.config_entries.async_reload(home.entry.entry_id)
    await home.hass.async_block_till_done()
    assert home.hass.states.get(GROUP).attributes["entity_id"] == [STRIP, "switch.other"]


async def test_deleted_in_the_settings(home: Home) -> None:
    """Home Assistant deletes the subentry: the members are visible again."""
    key = await home.create(STRIP, PLUG, hide_members=True)
    home.hass.config_entries.async_remove_subentry(home.entry, key)
    home.index._notify()
    await home.hass.async_block_till_done()
    assert home.hass.states.get(GROUP) is None
    assert er.async_get(home.hass).async_get(PLUG).hidden_by is None


async def test_helper_and_back(home: Home) -> None:
    """The entity stays the same, with its settings, its link and its members."""
    hass, registry = home.hass, er.async_get(home.hass)
    area = ar.async_get(hass).async_create("Living room")
    helper = await async_create(
        hass, domain="light", name="Living", entities=[NATIVE, STRIP], hide_members=True
    )
    before = registry.async_update_entity(GROUP, area_id=area.id, icon="mdi:sofa", labels={"x"})
    await home.index.links.async_set(f"helper:{helper}", True)

    group_id = await home.index.async_change_group(helper)
    await hass.async_block_till_done()
    key = group_id.removeprefix("own:")
    after = registry.async_get(GROUP)
    assert (after.id, after.platform, after.unique_id) == (before.id, DOMAIN, key)
    assert (after.area_id, after.icon, after.labels) == (area.id, "mdi:sofa", {"x"})
    assert hass.config_entries.async_get_entry(helper) is None
    assert registry.async_get(STRIP).hidden_by is not None
    assert home.index.snapshot()["links"][group_id]["enabled"]
    await home.call("turn_on")
    assert home.sent == [1, 0, 0, 1, 0]

    await home.index.own.async_update_group(key, entities=[NATIVE, STRIP, PLUG])
    with pytest.raises(HelperError, match="switch"):
        await home.index.async_change_group(key)
    await home.index.own.async_update_group(key, entities=[NATIVE, STRIP], hide_members=True)

    group_id = await home.index.async_change_group(key)
    await hass.async_block_till_done()
    assert (registry.async_get(GROUP).id, registry.async_get(GROUP).platform) == (
        before.id,
        "group",
    )
    assert registry.async_get(GROUP).area_id == area.id
    assert not home.entry.subentries
    assert registry.async_get(STRIP).hidden_by is not None
    assert home.index.snapshot()["links"][group_id]["enabled"]
    assert hass.states.get(GROUP).attributes["entity_id"] == [NATIVE, STRIP]
    assert [e for e in registry.entities if e.startswith("light.group")] == [GROUP]


async def test_helper_stays_after_a_failure(home: Home, monkeypatch: pytest.MonkeyPatch) -> None:
    """The own group does not start: the helper continues to work."""
    hass, registry = home.hass, er.async_get(home.hass)
    helper = await async_create(hass, domain="light", name="Living", entities=[NATIVE, STRIP])

    def fail(*args: Any) -> None:
        raise ValueError("no")

    monkeypatch.setattr(home.index.own, "_start", fail)
    with pytest.raises(HelperError, match="no"):
        await home.index.async_change_group(helper)
    await hass.async_block_till_done()
    assert not home.entry.subentries
    assert registry.async_get(GROUP).config_entry_id == helper
    await home.call("turn_on")
    assert home.strip.is_on


async def test_websocket_change(home: Home, hass_ws_client: Any) -> None:
    """Create one, and change a helper."""
    client = await hass_ws_client(home.hass)
    message = {"type": "group_manager/helper/create", "domain": "light", "name": "Living"}
    await client.send_json_auto_id({**message, "entities": [NATIVE, PLUG]})
    assert (await client.receive_json())["result"]["id"].startswith("own:")
    add_entity(home.hass, "matter", "light.desk")
    helper = await async_create(home.hass, domain="light", name="Desk", entities=["light.desk"])
    change = {"type": "group_manager/helper/change"}
    await client.send_json_auto_id({**change, "entry_id": helper})
    assert (await client.receive_json())["result"]["id"].startswith("own:")
    await client.send_json_auto_id({**change, "entry_id": "no"})
    assert (await client.receive_json())["error"]["code"] == "not_found"
