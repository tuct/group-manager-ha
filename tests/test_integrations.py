"""The descriptions of the integrations: complete, and the same as the page tests use."""

from __future__ import annotations

import json
from pathlib import Path
import re

from custom_components.group_manager import integration
from custom_components.group_manager.integration import INTEGRATIONS, Integration, for_page
from custom_components.group_manager.sources import registry
from homeassistant.core import HomeAssistant

ROOT = Path(__file__).parent
COMPONENT = ROOT.parent / "custom_components" / "group_manager"
FIXTURE = ROOT / "integrations.json"


async def test_page_fixture(hass: HomeAssistant) -> None:
    """tests/integrations.json is what the page gets. The message has the text to put in it."""
    wanted = json.dumps(for_page(), indent=2) + "\n"
    assert FIXTURE.read_text(encoding="utf-8") == wanted, wanted


async def test_every_file_is_complete(hass: HomeAssistant) -> None:
    """Each module describes one integration, and its parts have the names of that one."""
    assert len(INTEGRATIONS) == len(registry.MODULES)
    for module in registry.MODULES:
        (about,) = [v for v in vars(module).values() if isinstance(v, Integration)]
        assert INTEGRATIONS[about.key] is about
        parts = module.make(hass, {})
        assert {source.name for source in parts.sources} <= {about.key}
        assert {reader.name for reader in parts.readers} <= {f"controls_{about.key}"}
        assert bool(parts.readers) == about.remotes == bool(about.reads)
        assert about.where
        # a native group needs to know which lights are on its network
        assert not about.native_groups or (about.platform and about.protocol)


def test_only_one_list() -> None:
    """The shared code does not name an integration that describes itself."""
    keys = "|".join(sorted(set(INTEGRATIONS) - {"bilresa"}))
    shared = [COMPONENT / "model.py", COMPONENT / "index.py", COMPONENT / "link.py"]
    for file in [*shared, COMPONENT / "group_usage.py", COMPONENT / "controls.py"]:
        assert not re.findall(rf'"(?:{keys})"', file.read_text(encoding="utf-8")), file.name


def test_register() -> None:
    """A new integration is known at once, also to the page."""
    new = integration.register(Integration(key="new", label="New", remotes=True, by_device=True))
    try:
        assert INTEGRATIONS["new"] is new
        assert for_page()["new"]["label"] == "New"
        assert "new" in integration.device_kinds()
    finally:
        integration._ALL.pop("new")
