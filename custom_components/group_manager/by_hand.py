"""Places that only the user can change: bindings of IKEA BILRESA remotes, and Tessera screens.

Group Manager reads them, but it does not write to other integrations or apps. It tells
what to select, gives the link, and checks if it is done. The advice is to select a group
one time. Then a light can change later, and the remote or the screen stays the same.

A step: {place, old, new}. place: a key of BILRESA_TARGETS, or the name of a page.
"""

from __future__ import annotations

from collections.abc import Collection, Iterable, Mapping
from typing import Any

from homeassistant.config_entries import ConfigEntry, ConfigSubentry
from homeassistant.core import HomeAssistant, callback

from .model import device_name
from .networks import matter_nodes
from .screens import KIND_TESSERA, Screen
from .sources.bilresa import BILRESA_DOMAIN

BILRESA = "bilresa"
BILRESA_URL = "/ikea-bilresa"
# here the user can delete the settings of a remote that is gone
BILRESA_SETTINGS_URL = f"/config/integrations/integration/{BILRESA_DOMAIN}"
KINDS = frozenset({BILRESA, KIND_TESSERA})
BILRESA_TARGETS = (
    "target",
    "click_target",
    "hold_target",
    "double_press_target",
    "triple_press_target",
)

# what the check says about a step
DONE, OPEN, UNKNOWN = "done", "open", "unknown"

type Step = dict[str, str]


def targets(data: Mapping[str, Any]) -> dict[str, Any]:
    """The part of a binding that names entities."""
    return {key: data[key] for key in BILRESA_TARGETS if data.get(key)}


@callback
def bindings(hass: HomeAssistant) -> Iterable[tuple[ConfigEntry, ConfigSubentry]]:
    """The bindings of the BILRESA integration."""
    for entry in hass.config_entries.async_entries(BILRESA_DOMAIN):
        for subentry in entry.subentries.values():
            if subentry.subentry_type == "binding":
                yield entry, subentry


@callback
def remotes(hass: HomeAssistant) -> Iterable[tuple[ConfigSubentry, str, bool]]:
    """Each binding, its name, and if the remote is gone: the user removed it from Matter.

    The title is from the time when the user made the binding. The remote can have another
    name since then.
    """
    devices = {str(node): device for node, device in reversed(matter_nodes(hass))}
    for _entry, subentry in bindings(hass):
        device = devices.get(str(subentry.data.get("node_id")))
        name = subentry.title
        if device and " · " in name:
            name = f"{device_name(device)} · {name.rsplit(' · ', 1)[1]}"
        # with no Matter device at all, Matter itself is not ready
        yield subentry, name, bool(devices) and device is None


def remote_steps(data: Mapping[str, Any], ids: Mapping[str, str]) -> list[Step]:
    """What to select in a binding."""
    return [
        {"place": key, "old": old, "new": ids[old]}
        for key, old in targets(data).items()
        if isinstance(old, str) and old in ids and ids[old] != old
    ]


def screen_steps(screen: Screen, ids: Mapping[str, str]) -> list[Step]:
    """What to select on the pages of a Tessera screen."""
    return [
        {"place": page.name, "old": old, "new": new}
        for page in screen.pages
        for old, new in ids.items()
        if old in page.named and new != old
    ]


@callback
def async_check(
    hass: HomeAssistant, screens: Collection[Screen], kind: str, key: str, steps: Iterable[Step]
) -> list[str]:
    """For each step DONE, OPEN, or UNKNOWN if nothing tells about the place now.

    Done is when the old entity is not there any more: the user can select a group in its
    place, and not the entity that the step names.
    """
    if kind == BILRESA:
        entries = hass.config_entries.async_entries(BILRESA_DOMAIN)
        found = next((s.data for _, s in bindings(hass) if s.subentry_id == key), None)
        if found is None:
            # a binding that the user deleted controls nothing
            return [DONE if entries else UNKNOWN for _ in steps]
        return [OPEN if found.get(s["place"]) == s["old"] else DONE for s in steps]
    screen = next((s for s in screens if s.entity_id == key), None)
    if screen is None:
        return [UNKNOWN for _ in steps]
    pages: dict[str, set[str]] = {}
    for page in screen.pages:
        pages.setdefault(page.name, set()).update(page.named)
    return [OPEN if s["old"] in pages.get(s["place"], ()) else DONE for s in steps]
