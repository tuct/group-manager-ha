"""IKEA BILRESA remotes: the bindings of the IKEA BILRESA integration (HACS).

github.com/Vituhlos/ha-ikea-bilresa. The remote sends each press to Home
Assistant, and the integration sends the commands. Each channel or button is one
subentry of its config entry.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr, entity_registry as er

from ..const import GROUP_DOMAINS, PROTOCOL_MATTER
from ..controls import Does
from ..integration import Integration, register
from ..model import Control, device_name
from ..networks import matter_nodes
from . import Parts

WARNING_REMOTE_MISSING = "remote_missing"
BILRESA_DOMAIN = "ikea_bilresa"
_BILRESA_MODES = {"brightness": "dim", "color_temp": "white", "color": "color"}
_BILRESA_RAMPS = {"up": "brighter", "down": "darker"}


class BilresaReader:
    """The bindings of the IKEA BILRESA integration: one subentry per channel or button."""

    name = "controls_bilresa"

    @callback
    def controls(self, hass: HomeAssistant) -> list[Control]:
        """One control per remote that has a light or a switch."""
        remotes: dict[str, dr.DeviceEntry] = {}
        for node_id, device in matter_nodes(hass):
            remotes.setdefault(str(node_id), device)
        registry = er.async_get(hass)
        found: dict[str, tuple[str, str | None, Does, set[str]]] = {}
        scenes: dict[str, Does] = {}
        for entry in hass.config_entries.async_loaded_entries(BILRESA_DOMAIN):
            for subentry in entry.subentries.values():
                if subentry.subentry_type != "binding":
                    continue
                data = subentry.data
                node = str(data.get("node_id"))
                endpoint = data.get("endpoint")
                part = f"Button {endpoint}" if endpoint else f"Channel {data.get('channel')}"
                for target, press, word in _bilresa_does(data):
                    if target.split(".", 1)[0] not in GROUP_DOMAINS or not (
                        registry.async_get(target) or hass.states.get(target)
                    ):
                        continue
                    if node not in found:
                        remote = remotes.get(node)
                        # the title is "<remote> · CH 1"
                        name = device_name(remote) if remote else subentry.title.split(" · ")[0]
                        # with no Matter device at all, Matter itself is not ready
                        missing = WARNING_REMOTE_MISSING if remotes and not remote else None
                        found[node] = (name, missing, Does(), set())
                    found[node][2].add(target, [word], part, press)
                    if word == "next_scene":
                        for scene in _bilresa_scenes(subentry.data):
                            scenes.setdefault(node, Does()).add(scene, [word], part, press)
                    found[node][3].add(part)
        return [
            Control(
                id=f"bilresa:{node}",
                kind="bilresa",
                name=name,
                does=does.result(),
                scenes=scenes[node].result() if node in scenes else {},
                buttons=_bilresa_buttons(parts),
                warning=missing,
                edit_url="/ikea-bilresa",
                device_id=remotes[node].id if node in remotes else None,
            )
            for node, (name, missing, does, parts) in found.items()
        ]


def _bilresa_buttons(used: set[str]) -> list[str]:
    """The scroll wheel has three channels, the dual button two buttons."""
    if any(part.startswith("Channel") for part in used):
        return ["Channel 1", "Channel 2", "Channel 3"]
    return ["Button 1", "Button 2"]


def _bilresa_scenes(data: Mapping[str, Any]) -> list[str]:
    """The scenes that a press goes through."""
    return [s for s in data.get("scenes") or [] if isinstance(s, str) and s.startswith("scene.")]


def _bilresa_does(data: Mapping[str, Any]) -> list[tuple[str, str, str]]:
    """What a channel or button does: (target, press, word)."""
    found: list[tuple[str, str, str]] = []

    def add(target: Any, press: str, word: str | None) -> None:
        if isinstance(target, str) and word:
            found.append((target, press, word))

    target = data.get("target")
    if "mode" in data:
        add(target, "turn", _BILRESA_MODES.get(data["mode"]))
    if data.get("scenes"):  # a press goes to the next scene, in place of the click action
        add(target, "press", "next_scene")
    elif (click := data.get("click_action", "toggle")) in ("on", "off", "toggle"):
        add(data.get("click_target") or target, "press", click)
    add(data.get("double_press_target"), "double", "toggle")
    add(data.get("triple_press_target"), "triple", "toggle")
    hold = data.get("hold_action", "toggle")
    if hold == "ramp":
        ramp = _BILRESA_RAMPS.get(data.get("ramp_direction", ""), "dim")
        add(data.get("hold_target") or target, "hold", ramp)
    elif hold == "toggle":
        add(data.get("hold_target"), "hold", "toggle")
    return found


BILRESA = register(
    Integration(
        key="bilresa",
        label="IKEA BILRESA",
        where="IKEA BILRESA",
        domain=BILRESA_DOMAIN,
        protocol=PROTOCOL_MATTER,
        remotes=True,
        reads="IKEA BILRESA bindings",
    )
)


def make(hass: HomeAssistant, options: Mapping[str, Any]) -> Parts:
    """It has remotes only."""
    return Parts(readers=[BilresaReader()])
