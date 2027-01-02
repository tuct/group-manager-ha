"""The integrations that Group Manager knows.

To add one, write its file in this folder and put it in MODULES. The file has:

* one Integration (integration.py), which it registers: names, protocol, abilities.
* make(hass, options): its group sources and readers, as Parts.

Nothing else in Group Manager, also not the page, has a list of integrations.
Then add it to compat/, which checks each night that the real integration still
has what the file uses.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from homeassistant.core import HomeAssistant

from . import Parts, bilresa, deconz, hue, matter_helper, z2m, zha, zwave

MODULES = (deconz, zha, z2m, hue, matter_helper, bilresa, zwave)


def make_all(hass: HomeAssistant, options: Mapping[str, Any]) -> Parts:
    """The sources and readers of all integrations."""
    parts = [module.make(hass, options) for module in MODULES]
    return Parts(
        sources=[source for part in parts for source in part.sources],
        readers=[reader for part in parts for reader in part.readers],
        trigger_readers=[reader for part in parts for reader in part.trigger_readers],
        scene_readers=[reader for part in parts for reader in part.scene_readers],
    )
