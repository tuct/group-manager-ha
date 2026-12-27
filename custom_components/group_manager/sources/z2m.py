"""Zigbee2MQTT groups: native Zigbee groups, shown, edited in the Zigbee2MQTT frontend.

Zigbee2MQTT publishes its groups, retained, on <base>/bridge/groups: a list
of {id, friendly_name, members: [{ieee_address, endpoint}]}. Through MQTT
discovery a device gets the identifier ("mqtt", "zigbee2mqtt_<ieee>"), and a
group's device gets ("mqtt", "zigbee2mqtt_1221051039810110150109113116116_<id>").
"""

from __future__ import annotations

from collections.abc import Callable
import json
import logging
from typing import Any

from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers import device_registry as dr

from ..const import SOURCE_Z2M
from ..model import Z2M_ID_PREFIX, Group
from . import device_groups

_LOGGER = logging.getLogger(__name__)

MQTT_DOMAIN = "mqtt"
# Zigbee2MQTT's prefix for the identifiers of group devices
GROUP_ID_PREFIX = f"{Z2M_ID_PREFIX}1221051039810110150109113116116_"


class Z2mSource:
    """The groups Zigbee2MQTT publishes."""

    name = SOURCE_Z2M

    def __init__(self, base_topic: str) -> None:
        """Follow <base_topic>/bridge/groups."""
        self.topic = f"{base_topic.rstrip('/')}/bridge/groups"
        self._groups: list[dict[str, Any]] = []

    async def async_start(
        self, hass: HomeAssistant, notify: Callable[[], None]
    ) -> CALLBACK_TYPE | None:
        """Subscribe to the groups topic, if MQTT is set up."""
        if MQTT_DOMAIN not in hass.config.components:
            return None
        from homeassistant.components import mqtt  # noqa: PLC0415

        @callback
        def received(msg: Any) -> None:
            self.update(msg.payload)
            notify()

        return await mqtt.async_subscribe(hass, self.topic, received)

    @callback
    def update(self, payload: str | bytes) -> None:
        """New groups from Zigbee2MQTT; anything that is not a list of groups is ignored."""
        try:
            data = json.loads(payload)
        except ValueError:
            _LOGGER.warning("Not JSON on %s: ignored", self.topic)
            return
        if not isinstance(data, list):
            _LOGGER.warning("Not a list of groups on %s: ignored", self.topic)
            return
        self._groups = [g for g in data if isinstance(g, dict) and "id" in g]

    @callback
    def groups(self, hass: HomeAssistant) -> list[Group]:
        """The groups Zigbee2MQTT sent last, one per group entity."""
        devices = dr.async_get(hass)
        groups = []
        for data in self._groups:
            group_id = data["id"]
            group_device = next(
                iter(
                    devices.async_get_devices(
                        identifiers={(MQTT_DOMAIN, f"{GROUP_ID_PREFIX}{group_id}")}
                    )
                ),
                None,
            )
            groups += device_groups(
                hass,
                source=SOURCE_Z2M,
                key=str(group_id),
                name=str(data.get("friendly_name") or group_id),
                group_device_id=group_device.id if group_device else None,
                member_devices=[
                    device
                    for m in data.get("members", [])
                    if isinstance(m, dict)
                    for device in devices.async_get_devices(
                        identifiers={(MQTT_DOMAIN, f"{Z2M_ID_PREFIX}{m.get('ieee_address')}")}
                    )[:1]
                ],
                member_count=len(data.get("members", [])),
            )
        return groups
