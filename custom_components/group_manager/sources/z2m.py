"""Zigbee2MQTT groups: native Zigbee groups, shown, edited in the Zigbee2MQTT frontend.

Zigbee2MQTT publishes its groups, retained, on <base>/bridge/groups: a list
of {id, friendly_name, members: [{ieee_address, endpoint}]}. Through MQTT
discovery a device gets the identifier ("mqtt", "zigbee2mqtt_<ieee>"), and a
group's device gets ("mqtt", "zigbee2mqtt_1221051039810110150109113116116_<id>").

<base>/bridge/devices, retained too, has the bindings of each device: which
groups and devices a remote controls by itself (controls.py reads them). It has
the name of each device too: a remote sends its buttons on <base>/<name>/action,
or in the "action" of <base>/<name>, and automations can listen to these topics.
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
        """Follow <base_topic>/bridge/groups and bridge/devices."""
        self._base = f"{base_topic.rstrip('/')}/"
        self.topic = f"{self._base}bridge/groups"
        self.devices_topic = f"{self._base}bridge/devices"
        self._groups: list[dict[str, Any]] = []
        # each device with bindings: {ieee_address, name, bindings: [{cluster, target}]}
        self.bound: list[dict[str, Any]] = []
        self._names: dict[str, str] = {}  # the ieee address of each device by its name

    async def async_start(
        self, hass: HomeAssistant, notify: Callable[[], None]
    ) -> CALLBACK_TYPE | None:
        """Subscribe to the topics, if MQTT is set up."""
        if MQTT_DOMAIN not in hass.config.components:
            return None
        from homeassistant.components import mqtt  # noqa: PLC0415

        @callback
        def received(msg: Any) -> None:
            self.update(msg.payload)
            notify()

        @callback
        def received_devices(msg: Any) -> None:
            before = self.bound, self._names
            self.update_devices(msg.payload)
            if (self.bound, self._names) != before:
                notify()

        unsubs = [
            await mqtt.async_subscribe(hass, self.topic, received),
            await mqtt.async_subscribe(hass, self.devices_topic, received_devices),
        ]

        @callback
        def stop() -> None:
            for unsub in unsubs:
                unsub()

        return stop

    @callback
    def update(self, payload: str | bytes) -> None:
        """New groups from Zigbee2MQTT; anything that is not a list of groups is ignored."""
        if (data := self._list(self.topic, payload)) is not None:
            self._groups = [g for g in data if "id" in g]

    @callback
    def update_devices(self, payload: str | bytes) -> None:
        """New devices from Zigbee2MQTT; only their names and bindings are kept."""
        if (data := self._list(self.devices_topic, payload)) is None:
            return
        self._names = {
            str(device["friendly_name"]): str(device["ieee_address"])
            for device in data
            if device.get("friendly_name") and device.get("ieee_address")
        }
        self.bound = [
            {
                "ieee_address": device.get("ieee_address"),
                "name": str(device.get("friendly_name") or device.get("ieee_address")),
                "bindings": bindings,
            }
            for device in data
            if (
                bindings := [
                    binding
                    for endpoint in (device.get("endpoints") or {}).values()
                    for binding in endpoint.get("bindings") or []
                ]
            )
        ]

    @callback
    def sender(self, topic: str) -> tuple[str, bool] | None:
        """The address of the device that sends on this topic, and if it is the action topic."""
        if not topic.startswith(self._base):
            return None
        name = topic.removeprefix(self._base)
        if ieee := self._names.get(name):
            return ieee, False
        # a name can have a slash in it
        if name.endswith("/action") and (ieee := self._names.get(name.removesuffix("/action"))):
            return ieee, True
        return None

    @staticmethod
    def _list(topic: str, payload: str | bytes) -> list[dict[str, Any]] | None:
        """The objects of a JSON list; None, with a warning, if it is something else."""
        try:
            data = json.loads(payload)
        except ValueError:
            _LOGGER.warning("Not JSON on %s: ignored", topic)
            return None
        if not isinstance(data, list):
            _LOGGER.warning("Not a list on %s: ignored", topic)
            return None
        return [item for item in data if isinstance(item, dict)]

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
