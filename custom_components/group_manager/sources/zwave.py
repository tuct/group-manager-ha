"""Z-Wave associations: what a remote or a wall switch controls by itself.

An association says that a device sends its commands to another device, also
without Home Assistant. Z-Wave JS knows them, and answers from its own memory:
no device must be awake. It does not tell when they change, so it is asked each
time a panel opens.

Each association group of a device has a name, for example "Button 1 On/Off",
and tells which commands it sends. The first one, the lifeline, only reports to
the controller. A light or switch entity has the unique id
"<home id>.<node>-<command class>-<endpoint>-<value>".
"""

from __future__ import annotations

import asyncio
from collections.abc import Iterable, Mapping
import logging
from typing import Any

from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er

from ..const import GROUP_DOMAINS
from ..controls import Does, device_id
from ..integration import Integration, register
from ..model import Control
from . import Parts

_LOGGER = logging.getLogger(__name__)

ZWAVE_DOMAIN = "zwave_js"
SOURCE_ZWAVE = "zwave"
_TIMEOUT = 10  # seconds

# the command classes that control a light or a switch
_BASIC, _SWITCH, _DIMMER, _COLOR, _SCENE = 0x20, 0x25, 0x26, 0x33, 0x2B
_LEVEL_CHANGES = frozenset({4, 5})  # a dimmer starts and stops to change
# the command classes of light and switch entities; others are settings, for example
_ENTITY_CLASSES = frozenset({_SWITCH, _DIMMER, _COLOR})


def _words(commands: Mapping[Any, Iterable[Any]]) -> set[str]:
    """What an association group sends; its commands by command class."""
    words: set[str] = set()
    for key, sent in commands.items():
        command_class = int(key)
        if command_class in (_BASIC, _SWITCH):
            words |= {"on", "off"}
        elif command_class == _DIMMER:
            numbers = {int(number) for number in sent}
            words |= {"dim"} if numbers & _LEVEL_CHANGES else set()
            words |= {"on", "off"} if numbers - _LEVEL_CHANGES else set()
        elif command_class == _COLOR:
            words.add("color")
        elif command_class == _SCENE:
            words.add("scene")
    return words


class ZwaveReader:
    """The associations of the devices of each Z-Wave network."""

    name = "controls_zwave"

    def __init__(self) -> None:
        """Nothing is read yet."""
        # by home id and node: the name, and (button, what it does, target node, target endpoint)
        self._read: dict[tuple[int, int], tuple[str, list[tuple[str, frozenset[str], int, int]]]]
        self._read = {}
        self._error: Exception | None = None

    async def async_refresh(self, hass: HomeAssistant) -> bool:
        """Ask Z-Wave JS for the associations; True if something is different."""
        before = (self._read, repr(self._error))
        read: dict[tuple[int, int], Any] = {}
        error: Exception | None = None
        for entry in hass.config_entries.async_loaded_entries(ZWAVE_DOMAIN):
            home = None
            try:
                if (driver := entry.runtime_data.client.driver) is None:  # not ready yet
                    continue
                home = driver.controller.home_id
                async with asyncio.timeout(_TIMEOUT):
                    read |= await self._network(driver.controller)
            except Exception as err:
                _LOGGER.warning("Could not read the associations of Z-Wave: %r", err)
                error = HomeAssistantError(f"Z-Wave JS did not answer ({type(err).__name__})")
                read |= {key: value for key, value in self._read.items() if key[0] == home}
        self._read, self._error = read, error
        return before != (read, repr(error))

    async def _network(self, controller: Any) -> dict[tuple[int, int], Any]:
        """The devices of one network that control another device."""
        nodes = [node for node in controller.nodes.values() if not node.is_controller_node]
        found = await asyncio.gather(*(self._node(controller, node) for node in nodes))
        return {
            (controller.home_id, node.node_id): (str(node.name or f"Node {node.node_id}"), targets)
            for node, targets in zip(nodes, found, strict=True)
            if targets
        }

    async def _node(self, controller: Any, node: Any) -> list[tuple[str, frozenset[str], int, int]]:
        """What one device controls."""
        # here, so Group Manager loads without Z-Wave; the integration has it loaded already
        from zwave_js_server.model.association import AssociationAddress  # noqa: PLC0415

        source = AssociationAddress(controller, node_id=node.node_id)
        targets = {
            group: [a for a in addresses if a.node_id != controller.own_node_id]
            for group, addresses in (await controller.async_get_associations(source)).items()
        }
        if not any(targets.values()):
            return []
        groups = await controller.async_get_association_groups(source)
        return sorted(
            (groups[group].label, frozenset(_words(groups[group].issued_commands)), a.node_id, end)
            for group, addresses in targets.items()
            if group in groups and not groups[group].is_lifeline
            for a in addresses
            for end in (a.endpoint or 0,)
        )

    @callback
    def controls(self, hass: HomeAssistant) -> list[Control]:
        """One control per device with an association to a light or switch."""
        if self._error is not None and not self._read:
            raise self._error
        if not self._read:
            return []
        lights = self._lights(hass)
        found = []
        for (home, node), (name, targets) in self._read.items():
            does = Does()
            for button, words, target, endpoint in targets:
                of_node = lights.get((home, target), {})
                # endpoint 0 is the full device; it can have entities on its other endpoints only
                whole = [e for entity_ids in of_node.values() for e in entity_ids]
                for entity_id in of_node.get(endpoint, whole if endpoint == 0 else []):
                    does.add(entity_id, words, button)
            buttons = list(dict.fromkeys(button for button, *_ in targets))
            if result := does.result(buttons):
                found.append(
                    Control(
                        id=f"zwave:{home}:{node}",
                        kind=SOURCE_ZWAVE,
                        name=name,
                        does=result,
                        buttons=buttons,
                        device_id=device_id(hass, identifiers={(ZWAVE_DOMAIN, f"{home}-{node}")}),
                    )
                )
        return found

    @staticmethod
    def _lights(hass: HomeAssistant) -> dict[tuple[int, int], dict[int, list[str]]]:
        """The lights and switches by home id and node, and then by endpoint."""
        found: dict[tuple[int, int], dict[int, list[str]]] = {}
        for entry in er.async_get(hass).entities.values():
            if entry.platform != ZWAVE_DOMAIN or entry.domain not in GROUP_DOMAINS:
                continue
            home, _, value = entry.unique_id.partition(".")
            parts = value.split("-")
            if len(parts) < 4 or not all(p.isdigit() for p in (home, *parts[:3])):
                continue
            node, command_class, endpoint = (int(p) for p in parts[:3])
            if command_class in _ENTITY_CLASSES:
                by_endpoint = found.setdefault((int(home), node), {})
                by_endpoint.setdefault(endpoint, []).append(entry.entity_id)
        return found


ZWAVE = register(
    Integration(
        key=SOURCE_ZWAVE,
        label="Z-Wave",
        where="Z-Wave JS",
        domain=ZWAVE_DOMAIN,
        remotes=True,
        by_device=True,
        reads="Z-Wave associations",
    )
)


def make(hass: HomeAssistant, options: Mapping[str, Any]) -> Parts:
    """It has associations only."""
    return Parts(readers=[ZwaveReader()])
