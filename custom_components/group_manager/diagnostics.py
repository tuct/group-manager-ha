"""Download diagnostics: the page's data, and the deCONZ rules the controls come from."""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .index import GroupIndex


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: ConfigEntry[GroupIndex]
) -> dict[str, Any]:
    """What the panel shows, and what each reader has to add."""
    index = entry.runtime_data
    snapshot = index.snapshot()
    # how the lights of a home look is not necessary here
    for scene in snapshot["scenes"]:
        for part in ("lights", "others"):
            scene[part] = [
                {k: light[k] for k in ("entity_id", "old_tone", "problem")} for light in scene[part]
            ]
    return {
        "snapshot": snapshot,
        "links": index.links.diagnostics(),
        "readers": {
            reader.name: diagnostics(hass)
            for reader in index.readers
            if (diagnostics := getattr(reader, "diagnostics", None))
        },
    }
