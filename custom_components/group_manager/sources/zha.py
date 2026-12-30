"""ZHA groups: native Zigbee groups, shown, edited on ZHA's Groups page.

The data is what the core zha/groups command sends: the gateway proxy's
group proxies (zha/helpers.py, ZHAGroupProxy). Each group has a device in
the device registry; ZHA puts one entity on it per platform its members
share (light, switch, fan). A member is a Zigbee device (by IEEE address,
the device registry's "zigbee" connection) and an endpoint.

ZHA does not know the bindings of a remote. So ZhaReader asks the remote, and
only when the user wants it: it must be awake.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Iterable, Mapping
import logging
from typing import Any, ClassVar

from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from ..const import DOMAIN, GROUP_DOMAINS, PROTOCOL_ZIGBEE
from ..controls import Does, device_targets
from ..integration import Integration, register
from ..model import Control, Group, device_name
from . import Parts, StaticSource, device_groups

_LOGGER = logging.getLogger(__name__)

ZHA_DOMAIN = "zha"
SOURCE_ZHA = "zha"
ZIGBEE_CONNECTION = "zigbee"


def _gateway_proxy(hass: HomeAssistant) -> Any:
    """ZHA's gateway proxy; imported here, so Group Manager loads without ZHA."""
    from homeassistant.components.zha.helpers import (  # noqa: PLC0415
        get_zha_gateway_proxy,
    )

    return get_zha_gateway_proxy(hass)


class ZhaSource(StaticSource):
    """The ZHA groups."""

    name = SOURCE_ZHA

    def __init__(self, gateway_proxy: Callable[[HomeAssistant], Any] = _gateway_proxy) -> None:
        """The gateway proxy comes from ZHA; the tests hand in their own."""
        self._gateway_proxy = gateway_proxy

    @callback
    def groups(self, hass: HomeAssistant) -> list[Group]:
        """The groups of ZHA's gateway, one per group entity."""
        # not hass.config.components: the zha component can be there with no ZHA set up
        if not hass.config_entries.async_loaded_entries(ZHA_DOMAIN):
            return []
        devices = dr.async_get(hass)
        groups = []
        for proxy in self._gateway_proxy(hass).group_proxies.values():
            group_id = int(proxy.group.group_id)
            groups += device_groups(
                hass,
                source=SOURCE_ZHA,
                key=str(group_id),
                name=proxy.group.name,
                group_device_id=proxy.device_id,
                member_devices=[
                    device
                    for m in proxy.group.members
                    for device in devices.async_get_devices(
                        connections={(ZIGBEE_CONNECTION, str(m.device.ieee))}
                    )[:1]
                ],
                member_count=len(proxy.group.members),
                edit_url=f"/config/zha/group/{group_id}",
            )
        return groups


# ---- the bindings of a remote ----

_STORAGE_VERSION = 1
_TIMEOUT = 30  # seconds to press a button on the remote
_RETRY = 0.5  # seconds between two tries
_ADDRESS_GROUP = 1  # a binding to a group; 3 is a binding to a device


class ReadError(HomeAssistantError):
    """A remote's bindings could not be read; the message is for the user."""

    def __init__(self, code: str, message: str) -> None:
        """The code is for the panel."""
        super().__init__(message)
        self.code = code


def _zha_device_proxy(hass: HomeAssistant, device_id: str) -> Any:
    """ZHA's proxy of a device; imported here, so Group Manager loads without ZHA."""
    from homeassistant.components.zha.helpers import (  # noqa: PLC0415
        async_get_zha_device_proxy,
    )

    return async_get_zha_device_proxy(hass, device_id)


class ZhaReader:
    """The bindings of ZHA remotes, as each remote sent them when it was asked last."""

    name = "controls_zha"

    _CLUSTERS: ClassVar = {
        0x0006: ("on", "off"),
        0x0008: ("dim",),
        0x0300: ("color",),
        0x0005: ("scene",),
    }

    def __init__(
        self,
        hass: HomeAssistant,
        device_proxy: Callable[[HomeAssistant, str], Any] = _zha_device_proxy,
    ) -> None:
        """The device proxy comes from ZHA; the tests hand in their own."""
        self._device_proxy = device_proxy
        self._store: Store[dict[str, Any]] = Store(hass, _STORAGE_VERSION, f"{DOMAIN}.zha_bindings")
        # by the remote's address: {read_at, groups: [[cluster, id]],
        # devices: [[cluster, address]]}
        self._read: dict[str, dict[str, Any]] = {}

    async def async_load(self) -> None:
        """The bindings read before."""
        self._read = await self._store.async_load() or {}

    async def async_read(self, hass: HomeAssistant, device_id: str) -> int:
        """Ask a remote for its binding table; the number of targets it controls."""
        device = dr.async_get(hass).async_get(device_id)
        ieee = _zigbee_address(device) if device else None
        if ieee is None or not hass.config_entries.async_loaded_entries(ZHA_DOMAIN):
            raise ReadError("not_found", "ZHA does not have this device.")
        try:
            zdo = self._device_proxy(hass, device_id).device.device.zdo
        except (KeyError, ValueError, StopIteration) as err:
            raise ReadError("not_found", "ZHA does not have this device.") from err
        table = await self._table(zdo)
        groups: set[tuple[int, int]] = set()
        devices: set[tuple[int, str]] = set()
        for binding in table:
            if (cluster := int(binding.ClusterId)) not in self._CLUSTERS:
                continue
            target = binding.DstAddress
            if int(target.addrmode) == _ADDRESS_GROUP:
                groups.add((cluster, int(target.nwk)))
            else:
                devices.add((cluster, str(target.ieee)))
        self._read[ieee] = {
            "read_at": dt_util.utcnow().isoformat(),
            "groups": [list(g) for g in sorted(groups)],
            "devices": [list(d) for d in sorted(devices)],
        }
        await self._store.async_save(self._read)
        return len(self._found(hass, self._read[ieee]))

    async def _table(self, zdo: Any) -> list[Any]:
        """All pages of the table. A remote sleeps, so ask until it answers or time is up."""
        table: list[Any] = []
        try:
            async with asyncio.timeout(_TIMEOUT):
                while True:
                    try:
                        status, total, _start, page = await zdo.Mgmt_Bind_req(len(table))
                    except Exception as err:
                        # zigpy's errors, which are not known here: no answer yet
                        _LOGGER.debug("No answer to the binding table request: %r", err)
                        await asyncio.sleep(_RETRY)
                        continue
                    if int(status) != 0:
                        raise ReadError("not_supported", "This device does not share its bindings.")
                    table += page
                    if not page or len(table) >= int(total):
                        return table
        except TimeoutError as err:
            raise ReadError(
                "no_answer",
                "The device did not answer. Press a button on it, and try again immediately.",
            ) from err

    @callback
    def controls(self, hass: HomeAssistant) -> list[Control]:
        """One control per remote that was read and is still in ZHA."""
        if not self._read or not hass.config_entries.async_loaded_entries(ZHA_DOMAIN):
            return []
        registry = dr.async_get(hass)
        found = []
        for ieee, read in self._read.items():
            devices = registry.async_get_devices(connections={(ZIGBEE_CONNECTION, ieee)})
            if devices and (does := self._found(hass, read)):
                found.append(
                    Control(
                        id=f"zha:{ieee}",
                        kind="zha",
                        name=device_name(devices[0]),
                        does=does,
                        device_id=devices[0].id,
                        read_at=read["read_at"],
                    )
                )
        return found

    @callback
    def _found(self, hass: HomeAssistant, read: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
        """What a remote does with the lights, switches and groups in its table."""
        does = Does()
        for cluster, ieee in read["devices"]:  # the coordinator has no lights or switches
            for entity_id in device_targets(hass, connections={(ZIGBEE_CONNECTION, ieee)}):
                does.add(entity_id, self._CLUSTERS[cluster])
        for cluster, group_id in read["groups"]:
            for entity_id in _zha_group(hass, group_id):
                does.add(entity_id, self._CLUSTERS[cluster])
        return does.result()


@callback
def _zha_group(hass: HomeAssistant, group_id: int) -> Iterable[str]:
    """The entities of a ZHA group: their unique ids are "<domain>_zha_group_0x<id>"."""
    registry = er.async_get(hass)
    for domain in GROUP_DOMAINS:
        unique_id = f"{domain}_zha_group_0x{group_id:04x}"
        if entity_id := registry.async_get_entity_id(domain, ZHA_DOMAIN, unique_id):
            yield entity_id


def _zigbee_address(device: dr.DeviceEntry) -> str | None:
    return next((c[1] for c in device.connections if c[0] == ZIGBEE_CONNECTION), None)


ZHA = register(
    Integration(
        key=SOURCE_ZHA,
        label="ZHA",
        where="ZHA",
        domain=ZHA_DOMAIN,
        platform=ZHA_DOMAIN,
        protocol=PROTOCOL_ZIGBEE,
        native_groups=True,
        remotes=True,
        by_device=True,
        reads="ZHA bindings",
    )
)


def make(hass: HomeAssistant, options: Mapping[str, Any]) -> Parts:
    """The groups, and the bindings that the user reads."""
    return Parts(sources=[ZhaSource()], readers=[ZhaReader(hass)])
