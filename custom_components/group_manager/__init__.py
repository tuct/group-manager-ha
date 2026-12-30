"""Group Manager: every light and switch group in Home Assistant on one page.

The sources (sources/) find the groups: Group helpers, YAML groups, deCONZ,
ZHA and Zigbee2MQTT groups, and the Matter Binding Helper's Matter groups.
The readers (controls.py) find what controls them, and on which dashboards and
Tessera screens they are (screens.py). The index (index.py) collects all of it
and follows changes. The sidebar panel
(panel.py, frontend/) shows them through the WebSocket commands
(websocket.py), and makes and changes groups: its own (own_groups.py, light.py)
and Group helpers (helpers_flow.py).
"""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.start import async_at_started
from homeassistant.helpers.typing import ConfigType

from . import websocket
from .const import CONF_Z2M_BASE_TOPIC, DEFAULT_Z2M_BASE_TOPIC, DOMAIN
from .controls import AutomationReader, BilresaReader, DeconzReader, Z2mReader, ZhaReader
from .index import GroupIndex
from .panel import async_register_panel, async_remove_panel
from .screens import DashboardReader, TesseraReader
from .sources.deconz import DeconzSource
from .sources.helper import HelperSource
from .sources.hue import HueSource
from .sources.matter_helper import MatterHelperSource
from .sources.yaml_group import YamlGroupSource
from .sources.z2m import Z2mSource
from .sources.zha import ZhaSource

type GroupManagerConfigEntry = ConfigEntry[GroupIndex]

PLATFORMS = [Platform.LIGHT]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register the panel's commands, once."""
    websocket.async_register(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: GroupManagerConfigEntry) -> bool:
    """Collect the groups; follow them once Home Assistant has started."""
    z2m = Z2mSource(entry.options.get(CONF_Z2M_BASE_TOPIC, DEFAULT_Z2M_BASE_TOPIC))
    index = GroupIndex(
        hass,
        [
            HelperSource(),
            YamlGroupSource(),
            DeconzSource(),
            ZhaSource(),
            z2m,
            HueSource(),
            MatterHelperSource(),
        ],
        [
            AutomationReader(z2m),
            BilresaReader(),
            DeconzReader(),
            Z2mReader(z2m),
            ZhaReader(hass),
        ],
        [DashboardReader(), TesseraReader()],
        entry,
    )
    await index.async_load()
    entry.runtime_data = index
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    async def _start(_hass: HomeAssistant) -> None:
        await index.async_start()
        index.async_schedule()
        await index.async_refresh()

    entry.async_on_unload(async_at_started(hass, _start))
    entry.async_on_unload(index.async_stop)
    await async_register_panel(hass)
    # kept for a reload: see async_remove_panel
    entry.async_on_unload(lambda: async_remove_panel(hass, later=True))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: GroupManagerConfigEntry) -> bool:
    """Unload the lights of the own groups; the unload callbacks stop the index."""
    if not await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        return False
    entry.runtime_data.own.async_unload()
    return True


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Deleted: the sidebar entry goes now, not after the grace of an unload."""
    async_remove_panel(hass)
