"""Zigbee2MQTT groups: native Zigbee groups, shown, edited in the Zigbee2MQTT frontend.

Zigbee2MQTT publishes its groups, retained, on <base>/bridge/groups: a list
of {id, friendly_name, members: [{ieee_address, endpoint}]}. Through MQTT
discovery a device gets the identifier ("mqtt", "zigbee2mqtt_<ieee>"), and a
group's device gets ("mqtt", "zigbee2mqtt_<code>_<id>"). The code is the base topic,
each character as its number: 1221051039810110150109113116116 is "zigbee2mqtt".

<base>/bridge/devices, retained too, has the bindings of each device: which
groups and devices a remote controls by itself (Z2mReader reads them). It has
the name of each device too: a remote sends its buttons on <base>/<name>/action,
or in the "action" of <base>/<name>, and automations can listen to these topics.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
import json
import logging
import re
from typing import Any, ClassVar

from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers import device_registry as dr, entity_registry as er

from ..const import CONF_Z2M_BASE_TOPIC, DEFAULT_Z2M_BASE_TOPIC, PROTOCOL_ZIGBEE
from ..controls import Does, action_name, device_id, device_targets
from ..integration import Integration, register
from ..model import Control, Group
from ..suggestions import as_list
from . import Parts, device_groups

_LOGGER = logging.getLogger(__name__)

MQTT_DOMAIN = "mqtt"
SOURCE_Z2M = "z2m"
# Zigbee2MQTT's devices in the MQTT integration: ("mqtt", "zigbee2mqtt_<ieee>")
Z2M_ID_PREFIX = "zigbee2mqtt_"
# the older action sensor of a remote, by platform and unique id
_ACTION_SENSOR = re.compile(r"^mqtt:0x[0-9a-f]+_action_")


def group_id_prefix(base_topic: str) -> str:
    """How the identifiers of the group devices start, as Zigbee2MQTT makes them."""
    return f"{Z2M_ID_PREFIX}{''.join(str(ord(char)) for char in base_topic)}_"


class Z2mSource:
    """The groups Zigbee2MQTT publishes."""

    name = SOURCE_Z2M

    def __init__(self, base_topic: str) -> None:
        """Follow <base_topic>/bridge/groups and bridge/devices."""
        self._base = f"{base_topic.rstrip('/')}/"
        self.group_prefix = group_id_prefix(base_topic.rstrip("/"))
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
                        identifiers={(MQTT_DOMAIN, f"{self.group_prefix}{group_id}")}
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


class Z2mReader:
    """The bindings Zigbee2MQTT publishes with its devices."""

    name = "controls_z2m"

    # the clusters that control a light or switch; the others only report
    _CLUSTERS: ClassVar = {
        "genOnOff": ("on", "off"),
        "genLevelCtrl": ("dim",),
        "lightingColorCtrl": ("color",),
        "genScenes": ("scene",),
    }

    def __init__(self, source: Z2mSource) -> None:
        """The source follows the topic."""
        self._source = source

    @callback
    def controls(self, hass: HomeAssistant) -> list[Control]:
        """One control per device that is bound to a group, light or switch."""
        found = []
        for device in self._source.bound:
            does = Does()
            for binding in device["bindings"]:
                target = binding.get("target") or {}
                if (words := self._CLUSTERS.get(binding.get("cluster"))) is None:
                    continue
                if target.get("type") == "group":
                    key = f"{self._source.group_prefix}{target.get('id')}"
                else:  # the coordinator has no lights or switches, so it adds none
                    key = f"{Z2M_ID_PREFIX}{target.get('ieee_address')}"
                for entity_id in device_targets(hass, identifiers={(MQTT_DOMAIN, key)}):
                    does.add(entity_id, words)
            if result := does.result():
                found.append(
                    Control(
                        id=f"z2m:{device['ieee_address']}",
                        kind="z2m",
                        name=device["name"],
                        does=result,
                        device_id=device_id(
                            hass,
                            identifiers={(MQTT_DOMAIN, f"{Z2M_ID_PREFIX}{device['ieee_address']}")},
                        ),
                    )
                )
        return found

    @callback
    def started_by(
        self, hass: HomeAssistant, trigger: dict[str, Any]
    ) -> list[tuple[dr.DeviceEntry, str | None]]:
        """The device whose topic or action sensor a trigger follows."""
        devices = dr.async_get(hass)
        entities = er.async_get(hass)
        found: list[tuple[dr.DeviceEntry, str | None]] = []
        topic = trigger.get("topic")
        if isinstance(topic, str) and (sender := self._source.sender(topic)):
            ieee, action = sender
            # the topic of the device has all its values; a remote has its button in "action"
            action = action or "action" in str(trigger.get("value_template", ""))
            key = (MQTT_DOMAIN, f"{Z2M_ID_PREFIX}{ieee}")
            for device in devices.async_get_devices(identifiers={key})[:1]:
                found.append((device, action_name(trigger.get("payload")) if action else None))
        for entity_id in as_list(trigger.get("entity_id")):
            entry = entities.async_get(entity_id) if isinstance(entity_id, str) else None
            if entry is None or not _ACTION_SENSOR.match(f"{entry.platform}:{entry.unique_id}"):
                continue
            if entry.device_id and (device := devices.async_get(entry.device_id)):
                found.append((device, action_name(trigger.get("to"))))
        return found


Z2M = register(
    Integration(
        key=SOURCE_Z2M,
        label="Zigbee2MQTT",
        where="Zigbee2MQTT",
        domain=MQTT_DOMAIN,
        platform=MQTT_DOMAIN,
        device_prefix=Z2M_ID_PREFIX,
        protocol=PROTOCOL_ZIGBEE,
        native_groups=True,
        remotes=True,
        by_device=True,
        reads="Zigbee2MQTT bindings",
    )
)


def make(hass: HomeAssistant, options: Mapping[str, Any]) -> Parts:
    """The groups, the bindings, and the remotes that start automations."""
    source = Z2mSource(options.get(CONF_Z2M_BASE_TOPIC, DEFAULT_Z2M_BASE_TOPIC))
    reader = Z2mReader(source)
    return Parts(sources=[source], readers=[reader], trigger_readers=[reader])
