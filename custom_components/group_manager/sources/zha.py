"""ZHA groups: native Zigbee groups, shown, edited on ZHA's Groups page.

The data is what the core zha/groups command sends: the gateway proxy's
group proxies (zha/helpers.py, ZHAGroupProxy). Each group has a device in
the device registry; ZHA puts one entity on it per platform its members
share (light, switch, fan). A member is a Zigbee device (by IEEE address,
the device registry's "zigbee" connection) and an endpoint.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr

from ..const import SOURCE_ZHA
from ..model import Group
from . import StaticSource, device_groups

ZHA_DOMAIN = "zha"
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
