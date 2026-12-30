"""Constants of Group Manager."""

from __future__ import annotations

from typing import Final

DOMAIN: Final = "group_manager"

# the options: Zigbee2MQTT's base topic (its groups come in on <base>/bridge/groups)
CONF_Z2M_BASE_TOPIC: Final = "z2m_base_topic"
DEFAULT_Z2M_BASE_TOPIC: Final = "zigbee2mqtt"

# the group domains the page shows and the Group helpers it makes
GROUP_DOMAINS: Final = ("light", "switch")

# where a group comes from
SOURCE_HELPER: Final = "helper"  # a Group helper (Settings > Helpers)
SOURCE_OWN: Final = "own"  # Group Manager's own group (own_groups.py)
SOURCE_YAML: Final = "yaml_group"  # a group from configuration.yaml
SOURCE_DECONZ: Final = "deconz"
SOURCE_ZHA: Final = "zha"
SOURCE_Z2M: Final = "z2m"
SOURCE_HUE: Final = "hue"  # the rooms and zones of a Philips Hue bridge
SOURCE_MATTER: Final = "matter_helper"  # Matter Binding Helper's group entities

# how a group switches its members
MECHANISM_NATIVE: Final = "native_multicast"  # one message on the network, all at once
MECHANISM_PER_MEMBER: Final = "per_member"  # one command to each member, one after another

# what a member talks over, by the integration that runs its entity
PROTOCOL_ZIGBEE: Final = "zigbee"
PROTOCOL_MATTER: Final = "matter"
PROTOCOL_GROUP: Final = "group"  # a member that is a group itself

# the panel follows changes with this delay, so a burst of events is one refresh
REFRESH_DELAY: Final = 1.0  # seconds
