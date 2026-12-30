"""What Group Manager must know about another integration, in one place.

Each integration with groups or remotes has one file in sources/. The file
describes it (Integration), finds its groups (a Source) and reads what its
remotes control (a Reader), as far as it has them. sources/registry.py lists
the files. The page gets the descriptions with the data, so it has no list of
integrations of its own.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import asdict, dataclass
from types import MappingProxyType
from typing import Any

from .const import GROUP_DOMAINS


@dataclass(frozen=True, slots=True, kw_only=True)
class Integration:
    """One integration, in words and facts for the page and the index."""

    key: str  # the source of its groups, and the kind of its controls
    label: str  # its name for people
    where: str = ""  # where the user changes its groups and remotes: "Edit in <where>"
    domain: str = ""  # its domain in Home Assistant; its config entries are followed

    # its lights and switches
    platform: str = ""  # the integration that runs its entities
    device_prefix: str = ""  # only the devices with this start of the identifier, for MQTT
    protocol: str = ""  # what its devices talk over: zigbee or matter
    # the devices of one config entry, or of one bridge device, can be one native group
    native_groups: bool = False
    group_domains: tuple[str, ...] = GROUP_DOMAINS  # what a native group can contain

    # its groups
    group_attribute: str = ""  # the state attribute that marks its group entities
    group_is_device: bool = False  # a group is a device of its own, and that has the area

    # its remotes
    remotes: bool = False
    by_device: bool = False  # its remotes also work without Home Assistant
    sender: str = "The remote"  # what sends the commands then
    reads: str = ""  # what its reader reads, for "Could not read the …"
    rule: str = ""  # the name of a control that no button starts


_ALL: dict[str, Integration] = {}
INTEGRATIONS: Mapping[str, Integration] = MappingProxyType(_ALL)


def register(integration: Integration) -> Integration:
    """Make this integration known; each file in sources/ does it once."""
    _ALL[integration.key] = integration
    return integration


def for_page() -> dict[str, dict[str, Any]]:
    """The descriptions as the page gets them."""
    return {
        key: asdict(integration) | {"group_domains": list(integration.group_domains)}
        for key, integration in sorted(INTEGRATIONS.items())
    }


def device_kinds() -> frozenset[str]:
    """The kinds of controls that work without Home Assistant."""
    return frozenset(key for key, integration in INTEGRATIONS.items() if integration.by_device)
