"""How a Matter device is connected: Thread, Wi-Fi or Ethernet.

The device registry does not have this. The Matter integration keeps each node
with its attributes; one of them says which kind of network the node can use.
"""

from __future__ import annotations

import logging
import re
from typing import Any

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr

_LOGGER = logging.getLogger(__name__)

MATTER_DOMAIN = "matter"
# the identifier of a Matter device: deviceid_<fabric>-<node>-<endpoint or MatterNodeDevice>
_NODE = re.compile(r"^deviceid_[0-9A-F]{16}-([0-9A-F]{16})-")
# endpoint 0, cluster Network Commissioning, FeatureMap
_FEATURE_MAP = "0/49/65532"
_FEATURES = {1: "wifi", 2: "thread", 4: "ethernet"}


@callback
def matter_nodes(hass: HomeAssistant) -> list[tuple[int, dr.DeviceEntry]]:
    """The Matter devices, each with its node id."""
    registry = dr.async_get(hass)
    return [
        (int(match[1], 16), device)
        for entry in hass.config_entries.async_entries(MATTER_DOMAIN)
        for device in dr.async_entries_for_config_entry(registry, entry.entry_id)
        for identifier in device.identifiers
        if identifier[0] == MATTER_DOMAIN and (match := _NODE.match(str(identifier[1])))
    ]


@callback
def matter_networks(hass: HomeAssistant) -> dict[str, str]:
    """The network of each Matter device, by device id; without the ones that do not say it."""
    networks: dict[int, str] = {}
    for entry in hass.config_entries.async_loaded_entries(MATTER_DOMAIN):
        try:
            for node in entry.runtime_data.adapter.matter_client.get_nodes():
                if (network := _network(node.node_data.attributes)) is not None:
                    networks[node.node_id] = network
        except AttributeError:  # internals of the Matter integration, or it is not ready
            _LOGGER.debug("Could not read the networks of the Matter devices", exc_info=True)
    if not networks:
        return {}
    return {
        device.id: networks[node_id]
        for node_id, device in matter_nodes(hass)
        if node_id in networks
    }


def _network(attributes: dict[str, Any]) -> str | None:
    """The network in the attributes of a node. A bridge or a hub can have more than one: none."""
    return _FEATURES.get(attributes.get(_FEATURE_MAP))  # type: ignore[arg-type]
