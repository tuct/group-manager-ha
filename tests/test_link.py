"""The other lights of a hybrid group follow a part that a remote controls directly."""

from __future__ import annotations

import asyncio
from datetime import timedelta
from typing import Any

import pytest
from pytest_homeassistant_custom_component.common import async_fire_time_changed

from custom_components.group_manager import link as link_module
from custom_components.group_manager.const import DOMAIN, MECHANISM_NATIVE
from custom_components.group_manager.helpers_flow import HelperError, async_create, async_delete
from custom_components.group_manager.index import GroupIndex
from custom_components.group_manager.model import Control, Group, make_member
from custom_components.group_manager.sources import StaticSource
from homeassistant.components.light import ColorMode, LightEntity
from homeassistant.core import Context, HomeAssistant
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util

SOFA, SHELF, NATIVE = "light.sofa", "light.shelf", "light.zigbee"
STRIP, PLUG, GROUP = "light.strip", "light.plug", "light.group_living"
FULL = {ColorMode.HS, ColorMode.COLOR_TEMP}


class Lamp(LightEntity):
    """A light that can be switched by Home Assistant, or by a remote."""

    _attr_should_poll = False

    def __init__(self, entity_id: str, modes: set[ColorMode], lamps: tuple[Lamp, ...] = ()) -> None:
        self.entity_id = entity_id
        self._attr_name = entity_id
        self._attr_supported_color_modes = modes
        self._attr_color_mode = ColorMode.COLOR_TEMP if modes is FULL else next(iter(modes))
        self._attr_is_on = False
        self.lamps = lamps
        self.commands: list[dict[str, Any] | None] = []

    async def async_turn_on(self, **kwargs: Any) -> None:
        """A command from Home Assistant."""
        self.commands.append(kwargs)
        self.change(True, **kwargs)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """A command from Home Assistant."""
        self.commands.append(None)
        self.change(False)

    def change(self, on: bool, **look: Any) -> None:
        """The light is different now, for example from a remote."""
        for lamp in self.lamps:
            lamp.change(on, **look)
        self._attr_is_on = on
        if "brightness" in look:
            self._attr_brightness = look["brightness"]
        if "hs_color" in look:
            self._attr_color_mode, self._attr_hs_color = ColorMode.HS, look["hs_color"]
        if "color_temp_kelvin" in look:
            self._attr_color_mode = ColorMode.COLOR_TEMP
            self._attr_color_temp_kelvin = look["color_temp_kelvin"]
        self.async_write_ha_state()


class Native(StaticSource):
    """A source with native groups."""

    name = "native"

    def __init__(self) -> None:
        self.found = {NATIVE: [SOFA, SHELF]}

    def groups(self, hass: HomeAssistant) -> list[Group]:
        """The native groups."""
        return [
            Group(
                id=f"native:{entity_id}",
                source="zha",
                name=entity_id,
                domain="light",
                mechanism=MECHANISM_NATIVE,
                entity_id=entity_id,
                members=[make_member(hass, m) for m in members],
            )
            for entity_id, members in self.found.items()
        ]


class Home:
    """A Zigbee group of two lamps, a strip and a plug, in one hybrid group."""

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self.sofa, self.shelf = Lamp(SOFA, FULL), Lamp(SHELF, FULL)
        self.native = Lamp(NATIVE, FULL, (self.sofa, self.shelf))
        self.strip = Lamp(STRIP, FULL)
        self.plug = Lamp(PLUG, {ColorMode.ONOFF})
        self.source = Native()
        self.index: GroupIndex = None  # type: ignore[assignment]
        self.entry_id = ""
        self.kind = "helper"

    @property
    def group(self) -> str:
        """The id of the hybrid group."""
        return f"{self.kind}:{self.entry_id}"

    async def wait(self, seconds: float = 0.4) -> None:
        """Let time pass; the clock of the link too."""
        await self.hass.async_block_till_done()
        self.clock += seconds
        async_fire_time_changed(self.hass, dt_util.utcnow() + timedelta(seconds=seconds))
        await self.hass.async_block_till_done()

    clock = 1000.0

    async def call(self, service: str, *entities: str, **data: Any) -> None:
        """A command from Home Assistant."""
        domain, _, name = service.partition(".")
        await self.hass.services.async_call(
            domain, name, {"entity_id": list(entities), **data}, blocking=True, context=Context()
        )
        await self.wait()

    def clear(self) -> None:
        """Forget the commands."""
        for lamp in (self.sofa, self.shelf, self.native, self.strip, self.plug):
            lamp.commands.clear()

    @property
    def lit(self) -> tuple[bool | None, bool | None]:
        """If the strip and the plug are on."""
        return self.strip.is_on, self.plug.is_on


@pytest.fixture(params=["helper", "own"])
async def home(
    hass: HomeAssistant,
    group_setup: None,
    monkeypatch: pytest.MonkeyPatch,
    request: pytest.FixtureRequest,
) -> Home:
    """The hybrid group, kept together."""
    made = Home(hass)
    monkeypatch.setattr(link_module.time, "monotonic", lambda: made.clock)
    assert await async_setup_component(hass, "homeassistant", {})
    assert await async_setup_component(hass, "light", {})
    assert await async_setup_component(hass, "scene", {})
    await hass.data["light"].async_add_entities(
        [made.sofa, made.shelf, made.native, made.strip, made.plug]
    )
    from .conftest import setup_group_manager  # noqa: PLC0415

    entry = await setup_group_manager(hass)
    made.index = entry.runtime_data
    made.index.sources.append(made.source)
    made.kind = request.param
    members = [NATIVE, STRIP, PLUG]
    if made.kind == "own":
        made.entry_id = await made.index.own.async_create(name="Living", entities=members)
    else:
        made.entry_id = await async_create(hass, domain="light", name="Living", entities=members)
    await made.index.links.async_set(made.group, True)
    await hass.async_block_till_done()
    return made


async def test_on_and_off(home: Home) -> None:
    """A remote switches the native group: the others follow at once, one time."""
    home.native.change(True)
    await home.hass.async_block_till_done()
    assert home.lit == (True, True)
    home.native.change(False)
    await home.hass.async_block_till_done()
    assert home.lit == (False, False)
    await home.wait(2)
    assert (len(home.strip.commands), len(home.plug.commands)) == (2, 2)
    assert not home.native.commands
    assert not home.sofa.commands


async def test_brightness_and_color(home: Home) -> None:
    """They copy how it looks; a plug has nothing to copy."""
    home.native.change(True, brightness=100, color_temp_kelvin=3000)
    await home.wait()
    assert (home.strip.brightness, home.strip.color_temp_kelvin) == (100, 3000)
    home.clear()
    for level in (120, 140, 160):  # a button is held
        home.native.change(True, brightness=level)
        await home.hass.async_block_till_done()
    await home.wait()
    assert [c["brightness"] for c in home.strip.commands] == [160]
    home.native.change(True, hs_color=(120.0, 80.0))
    await home.wait()
    assert home.strip.hs_color == (120, 80)
    assert not home.plug.commands


async def test_dimming_turns_nothing_on(home: Home) -> None:
    """A light that is off stays off when the others get another brightness."""
    home.native.change(True, brightness=100)
    await home.wait()
    await home.wait(3)
    home.strip.change(False)
    home.clear()
    home.native.change(True, brightness=200)
    await home.wait()
    assert home.lit == (False, True)
    assert not home.strip.commands


@pytest.mark.parametrize("service", ["light.turn_on", "light.toggle", "homeassistant.turn_on"])
async def test_command_for_the_group(home: Home, service: str) -> None:
    """Home Assistant switches the hybrid group: each light gets one command."""
    await home.call(service, GROUP)
    await home.wait(2)
    assert home.lit == (True, True)
    assert [len(x.commands) for x in (home.native, home.strip, home.plug)] == [1, 1, 1]


async def test_command_for_the_native_group(home: Home) -> None:
    """Home Assistant switches only the native part: the others follow."""
    await home.call("light.turn_on", NATIVE, brightness=50)
    assert home.lit == (True, True)
    assert home.strip.brightness == 50
    await home.call("light.toggle", NATIVE)
    assert home.lit == (False, False)


async def test_different_on_purpose(home: Home) -> None:
    """One command or a scene that names the members decides itself."""
    context = Context()
    for service, entity_id in (("turn_on", NATIVE), ("turn_off", STRIP)):
        await home.hass.services.async_call(
            "light", service, {"entity_id": entity_id}, blocking=True, context=context
        )
    await home.wait()
    assert home.lit == (False, False)
    await home.call("light.turn_off", GROUP)
    await home.hass.services.async_call(
        "scene", "apply", {"entities": {NATIVE: "on"}}, blocking=True
    )
    await home.wait(2)
    assert home.native.is_on
    assert home.lit == (False, False)


async def test_remote_after_a_command(home: Home) -> None:
    """The state has the context of the command for some seconds, but it is against it."""
    await home.call("light.turn_on", GROUP)
    home.native.change(False)  # the entity still has the context
    assert home.hass.states.get(NATIVE).context.id in home.index.links._calls
    await home.wait()
    assert home.lit == (False, False)


async def test_one_lamp_is_not_the_group(home: Home) -> None:
    """deCONZ says that a group is on when one lamp is on."""
    home.sofa.change(True)
    home.native._attr_is_on = True
    home.native.async_write_ha_state()
    await home.wait(0.5)
    await home.wait(1)
    assert home.lit == (False, False)
    home.shelf.change(True)  # now it is
    await home.wait()
    assert home.lit == (True, True)


async def test_lamp_without_power(home: Home) -> None:
    """A lamp that does not answer does not stop the others."""
    home.shelf._attr_available = False
    home.shelf.async_write_ha_state()
    home.sofa.change(True)
    home.native._attr_is_on = True
    home.native.async_write_ha_state()
    await home.wait()
    assert home.lit == (True, True)
    home.strip._attr_available = False
    home.strip.async_write_ha_state()
    home.clear()
    home.native.change(False)
    await home.wait()
    assert not home.strip.commands
    assert home.plug.is_on is False


async def test_back_after_unavailable(home: Home) -> None:
    """The network starts again: this is not a remote."""
    home.native._attr_available = False
    home.native.async_write_ha_state()
    home.native._attr_available = True
    home.native.change(True)
    await home.wait(2)
    assert home.lit == (False, False)


async def test_fast_presses(home: Home) -> None:
    """On, off, on: the last one counts, also when the lights are slow."""
    release = asyncio.Event()

    async def slow(**_kwargs: Any) -> None:
        await release.wait()

    home.strip.async_turn_on = slow  # type: ignore[method-assign]
    home.native.change(True)
    await asyncio.sleep(0)
    home.native.change(False)
    await asyncio.sleep(0)
    release.set()
    await home.wait()
    assert None in home.strip.commands  # it got the off, though it was not on yet
    assert home.lit == (False, False)


async def test_two_leaders(home: Home) -> None:
    """The strip has a remote of its own: each one leads, and there is no loop."""
    await home.index.links.async_set(home.group, True, [NATIVE, STRIP])
    home.strip.change(True, brightness=80)
    await home.wait()
    assert (home.native.is_on, home.plug.is_on, home.sofa.brightness) == (True, True, 80)
    await home.wait(2)
    home.native.change(False)
    await home.wait(2)
    assert home.lit == (False, False)
    assert len(home.native.commands) == 1
    assert len(home.strip.commands) == 1


async def test_leaders_are_found(home: Home, monkeypatch: pytest.MonkeyPatch) -> None:
    """Native groups, and lights that a remote controls directly; or the ones of the user."""

    def links() -> dict[str, Any]:
        return home.index.snapshot()["links"][home.group]

    assert links() == {"enabled": True, "leaders": [NATIVE], "chosen": False}
    remote = Control("r", "zha", "Remote", {STRIP: []})
    monkeypatch.setattr(home.index, "controls", lambda: ([remote], []))
    assert links()["leaders"] == [NATIVE, STRIP]
    await home.index.links.async_set(home.group, True, [PLUG])
    assert links() == {"enabled": True, "leaders": [PLUG], "chosen": True}
    with pytest.raises(HelperError):
        await home.index.links.async_set(home.group, True, ["light.other"])
    with pytest.raises(HelperError):
        await home.index.links.async_set("helper:gone", True)


async def test_stop(home: Home, hass_storage: dict[str, Any]) -> None:
    """Off, a reload, a changed group and a deleted group."""
    await home.index.links.async_set(home.group, False)
    home.native.change(True)
    await home.wait()
    assert home.lit == (False, False)
    home.native.change(False)
    await home.index.links.async_set(home.group, True)
    home.index.async_stop()
    home.native.change(True)
    await home.wait()
    assert home.lit == (False, False)
    home.native.change(False)
    await home.index.async_start()
    home.native.change(True)
    await home.wait()
    assert home.lit == (True, True)
    assert hass_storage[f"{DOMAIN}.link"]["data"]["groups"][home.entry_id]["enabled"]
    if home.kind == "own":
        await home.index.own.async_delete(home.entry_id)
    else:
        await async_delete(home.hass, home.entry_id)
    await home.wait(2)
    home.native.change(False)
    await home.wait()
    assert home.lit == (True, True)


async def test_websocket(home: Home, hass_ws_client: Any) -> None:
    """The command of the panel, and the diagnostics."""
    client = await hass_ws_client(home.hass)
    message = {"type": "group_manager/link/set", "group": home.group}
    await client.send_json_auto_id({**message, "enabled": False})
    assert (await client.receive_json())["success"]
    assert not home.index.snapshot()["links"][home.group]["enabled"]
    await client.send_json_auto_id({**message, "enabled": True, "leaders": ["light.x"]})
    assert (await client.receive_json())["error"]["code"] == "invalid"
    await client.send_json_auto_id({**message, "enabled": True})
    assert (await client.receive_json())["success"]
    home.native.change(True)
    await home.wait()
    assert home.index.links.diagnostics()["last"][-1]["result"] == "copied"
