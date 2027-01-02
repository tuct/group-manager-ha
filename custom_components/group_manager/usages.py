"""Where entities are used, and the same configurations with other entities (replace.py).

It only reads. What the editor of Home Assistant can save has the configuration
before and after: automations, scripts and scenes from the editor's own files,
and dashboards that are not in YAML. The bindings of IKEA BILRESA remotes change
through their integration (show_as.py). All other places are manual: the user
must change them.
"""

from __future__ import annotations

from collections.abc import Collection, Iterator, Mapping
from dataclasses import dataclass, field
import json
import logging
from typing import Any

from homeassistant.config import AUTOMATION_CONFIG_PATH, SCENE_CONFIG_PATH, SCRIPT_CONFIG_PATH
from homeassistant.config_entries import ConfigEntry, ConfigSubentry
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.json import json_dumps
from homeassistant.helpers.target import TargetSelection, async_extract_referenced_entity_ids
from homeassistant.util.yaml import load_yaml

from .const import DOMAIN, GROUP_DOMAINS
from .model import device_entities
from .replace import INDIRECT_TARGETS, NOTE_ACTION, NOTE_TEXT, Entities, replace
from .screens import Screen
from .suggestions import as_list
from .tiles import replace_on_tiles

_LOGGER = logging.getLogger(__name__)

BILRESA_DOMAIN = "ikea_bilresa"
GROUP_DOMAIN = "group"
SWITCH_AS_X_DOMAIN = "switch_as_x"
_FILES = {
    "automation": AUTOMATION_CONFIG_PATH,
    "script": SCRIPT_CONFIG_PATH,
    "scene": SCENE_CONFIG_PATH,
}
_SCENE_PLATFORM = "homeassistant_scene"
_LOVELACE = "lovelace"
ENERGY = "energy"
ENERGY_URL = "/config/energy"
BILRESA_TARGETS = (
    "target",
    "click_target",
    "hold_target",
    "double_press_target",
    "triple_press_target",
)
# config entries that name the entities on purpose, or that have their own place here
_OWN_ENTRIES = frozenset({DOMAIN, GROUP_DOMAIN, SWITCH_AS_X_DOMAIN, BILRESA_DOMAIN})


def own_entries() -> frozenset[str]:
    """Integrations whose settings are not in the list of other integrations."""
    return _OWN_ENTRIES


@dataclass(slots=True)
class Usage:
    """One automation, script, scene, dashboard, remote or other place."""

    # automation, script, scene, dashboard, bilresa, tessera, energy, group or integration
    kind: str
    key: str  # its id in the editor, the path of a dashboard, or the id of a config entry
    name: str
    url: str | None = None
    manual: bool = False  # Group Manager cannot change it
    change: bool = False  # something is replaced
    notes: list[str] = field(default_factory=list)  # the NOTE_ words of replace.py
    before: Any = None
    after: Any = None

    @property
    def id(self) -> str:
        """Unique in a list of usages."""
        return f"{self.kind}:{self.key}"

    @property
    def names_old(self) -> bool:
        """It uses the old entity now."""
        return self.change or self.manual or bool(set(self.notes) & _USES)


# notes about a use of the old entity that stays; a text does nothing
_USES = frozenset({"action", "dynamic", "mixed", "blueprint"})


def plain(config: Any) -> Any:
    """The configuration as the panel and the storage have it."""
    return json.loads(json_dumps(config))


@callback
def registry_names(hass: HomeAssistant, configs: Any) -> dict[str, str]:
    """The entity ids for the registry ids in these configurations, which people cannot read."""
    registry = er.async_get(hass)
    found: dict[str, str] = {}
    todo = [configs]
    while todo:
        value = todo.pop()
        if isinstance(value, dict):
            todo += value.values()
        elif isinstance(value, list):
            todo += value
        elif (
            isinstance(value, str)
            and len(value) == 32
            and (entry := registry.entities.get_entry(value))
        ):
            found[value] = entry.entity_id
    return found


async def async_usages(
    hass: HomeAssistant,
    entities: Entities,
    screens: Collection[Screen] = (),
    without: Collection[str] = (),
) -> list[Usage]:
    """Each place that uses the old entities. without: config entries to leave out."""
    files = await hass.async_add_executor_job(read_files, hass)
    found = [
        *_edited(hass, entities, files),
        *await _async_dashboards(hass, entities),
        *_remotes(hass, entities),
        *_groups(hass, entities, without),
        *_integrations(hass, entities, without),
        *_tessera(entities, screens),
        *await _async_energy(hass, entities),
    ]
    order = ("automation", "script", "scene", "dashboard", "bilresa", "tessera")
    found.sort(
        key=lambda u: (
            order.index(u.kind) if u.kind in order else len(order),
            u.name.casefold(),
            u.key,
        )
    )
    return found


@callback
def make_entities(hass: HomeAssistant, ids: Mapping[str, str]) -> Entities:
    """What to replace, with the registry ids and what an area or a device reaches now."""
    registry = er.async_get(hass)
    registry_ids = {}
    devices = {}
    for old, new in ids.items():
        if (entry := registry.async_get(old)) is None:
            # Home Assistant remembers a deleted one for some time
            registry_ids |= {
                e.id: new for e in registry.deleted_entities.values() if e.entity_id == old
            }
            continue
        registry_ids[entry.id] = new
        if entry.device_id and device_entities(hass, entry.device_id, (entry.domain,)) == [old]:
            devices[entry.device_id] = old

    def indirect(target: Mapping[str, Any]) -> set[str]:
        fixed = {
            key: values
            for key in INDIRECT_TARGETS
            if (values := [v for v in as_list(target.get(key)) if _is_id(v)])
        }
        selected = async_extract_referenced_entity_ids(
            hass, TargetSelection(fixed), expand_group=False
        )
        return selected.referenced | selected.indirectly_referenced

    return Entities(dict(ids), registry_ids, devices, indirect)


def _is_id(value: Any) -> bool:
    return isinstance(value, str) and "{" not in value


def _usage(kind: str, key: str, name: str, config: Any, entities: Entities, **more: Any) -> Usage:
    result = replace(config, entities)
    usage = Usage(kind, key, name, notes=sorted(result.notes), change=result.changed, **more)
    if usage.change:
        usage.before, usage.after = plain(config), plain(result.config)
    return usage


def _manual(usage: Usage) -> Usage:
    """The same place, if Home Assistant cannot save it."""
    usage.manual = usage.names_old
    usage.change, usage.before, usage.after = False, None, None
    return usage


def _worth(usage: Usage) -> bool:
    return usage.names_old or bool(set(usage.notes) - {NOTE_TEXT})


# ---- automations, scripts and scenes ----


def read_files(hass: HomeAssistant) -> dict[str, dict[str, dict[str, Any]]]:
    """What the editor can change, by id, the way the editor reads it."""
    result: dict[str, dict[str, dict[str, Any]]] = {}
    for domain, path in _FILES.items():
        try:
            content = load_yaml(hass.config.path(path)) or {}
        except FileNotFoundError:
            content = {}
        except HomeAssistantError as err:
            _LOGGER.warning("Could not read %s: %s", path, err)
            content = {}
        if isinstance(content, list):
            content = {c["id"]: c for c in content if isinstance(c, dict) and "id" in c}
        result[domain] = {
            key: config
            for key, config in content.items()
            if isinstance(key, str) and isinstance(config, dict)
        }
    return result


@callback
def _edited(
    hass: HomeAssistant, entities: Entities, files: dict[str, dict[str, dict[str, Any]]]
) -> Iterator[Usage]:
    for domain, configs in files.items():
        for key, config in configs.items():
            name = str(config.get("alias") or config.get("name") or key)
            url = f"/config/{domain}/edit/{key}"
            usage = _usage(domain, key, name, config, entities, url=url)
            if _worth(usage):
                yield usage
        for key, name, config in loaded(hass, domain):
            if key in configs:
                continue
            usage = _usage(domain, key or name, name, config, entities)
            if _worth(usage):
                yield _manual(usage)


@callback
def loaded(hass: HomeAssistant, domain: str) -> Iterator[tuple[str | None, str, Any]]:
    """The id, name and configuration of all that is loaded, also from other YAML files."""
    if domain == "scene":
        platform = hass.data.get(_SCENE_PLATFORM)
        for entity in list(platform.entities.values()) if platform else []:
            if (config := getattr(entity, "scene_config", None)) is not None:
                yield config.id, config.name, {"entities": dict.fromkeys(config.states, "")}
        return
    component = hass.data.get(domain)
    for entity in component.entities if component else []:
        if config := getattr(entity, "raw_config", None):
            yield entity.unique_id, str(entity.name or entity.entity_id), config


# ---- dashboards ----


async def async_dashboards(hass: HomeAssistant) -> list[tuple[str, str, bool, dict[str, Any]]]:
    """The path, name and configuration of each dashboard, and if the editor can save it."""
    dashboards = getattr(hass.data.get(_LOVELACE), "dashboards", None) or {}
    found = []
    for path, dashboard in list(dashboards.items()):
        if path is None and _LOVELACE in dashboards:
            continue  # the old place of the default dashboard
        try:
            config = await dashboard.async_load(False)
        except HomeAssistantError:
            continue  # Home Assistant generates it
        info = dashboard.config or {}
        name = info.get("title") or ("Overview" if path in (None, _LOVELACE) else path)
        found.append((path or "", str(name), dashboard.mode == "storage", config))
    return found


async def _async_dashboards(hass: HomeAssistant, entities: Entities) -> list[Usage]:
    found = []
    for path, name, editable, config in await async_dashboards(hass):
        usage = _usage("dashboard", path, name, config, entities, url=f"/{path or _LOVELACE}")
        if _worth(usage):
            found.append(usage if editable else _manual(usage))
    return found


# ---- other places ----


def remote_data(data: Mapping[str, Any], entities: Entities) -> dict[str, Any]:
    """The binding of a BILRESA remote with the new entities."""
    return {
        key: entities.ids.get(value, value) if key in BILRESA_TARGETS else value
        for key, value in data.items()
    }


def targets(data: Mapping[str, Any]) -> dict[str, Any]:
    """The part of a binding that names entities."""
    return {key: data[key] for key in BILRESA_TARGETS if data.get(key)}


@callback
def bindings(hass: HomeAssistant) -> Iterator[tuple[ConfigEntry, ConfigSubentry]]:
    """The bindings of the BILRESA integration."""
    for entry in hass.config_entries.async_entries(BILRESA_DOMAIN):
        for subentry in entry.subentries.values():
            if subentry.subentry_type == "binding":
                yield entry, subentry


@callback
def _remotes(hass: HomeAssistant, entities: Entities) -> Iterator[Usage]:
    for _entry, subentry in bindings(hass):
        if remote_data(subentry.data, entities) != dict(subentry.data):
            yield Usage(
                "bilresa",
                subentry.subentry_id,
                subentry.title,
                "/ikea-bilresa",
                change=True,
                before=plain(targets(subentry.data)),
                after=plain(targets(remote_data(subentry.data, entities))),
            )


@callback
def _groups(hass: HomeAssistant, entities: Entities, without: Collection[str]) -> Iterator[Usage]:
    """A Group helper cannot have lights and switches, so its members cannot be replaced."""
    registry = er.async_get(hass)
    helpers = set()
    own = {
        e.entity_id
        for entry in hass.config_entries.async_entries(DOMAIN)
        for e in er.async_entries_for_config_entry(registry, entry.entry_id)
    }
    for entry in hass.config_entries.async_entries(GROUP_DOMAIN):
        helpers |= {
            e.entity_id for e in er.async_entries_for_config_entry(registry, entry.entry_id)
        }
        members = entry.options.get("entities", [])
        if entry.entry_id not in without and any(entities.new(m) for m in members):
            yield Usage("group", entry.entry_id, entry.title, manual=True)
    for state in hass.states.async_all((*GROUP_DOMAINS, GROUP_DOMAIN)):
        members = state.attributes.get("entity_id")
        if state.entity_id in own or state.entity_id in helpers:
            continue
        if any(m in entities.ids for m in _ids(members)):
            yield Usage("group", state.entity_id, state.name, manual=True)
    # an own group can keep a switch, which continues to work when a light replaces it
    for entry in hass.config_entries.async_entries(DOMAIN):
        for subentry in entry.subentries.values():
            members = _ids(subentry.data.get("entities"))
            if any(m in entities.ids and not m.startswith("switch.") for m in members):
                yield Usage("group", subentry.subentry_id, subentry.title, manual=True)


def _ids(value: Any) -> list[str]:
    return [v for v in value if isinstance(v, str)] if isinstance(value, (list, tuple)) else []


@callback
def _integrations(
    hass: HomeAssistant, entities: Entities, without: Collection[str]
) -> Iterator[Usage]:
    """Helpers and other integrations that have the entity in their settings."""
    for entry in hass.config_entries.async_entries():
        if entry.domain in _OWN_ENTRIES or entry.entry_id in without:
            continue
        parts = [entry.data, entry.options, *(s.data for s in entry.subentries.values())]
        if any(_names(part, entities) for part in parts):
            url = f"/config/integrations/integration/{entry.domain}"
            yield Usage("integration", entry.entry_id, entry.title, url, manual=True)


async def async_energy(hass: HomeAssistant) -> Mapping[str, Any]:
    """The settings of the energy dashboard."""
    if ENERGY not in hass.config.components:
        return {}
    from homeassistant.components.energy.data import async_get_manager  # noqa: PLC0415

    return (await async_get_manager(hass)).data or {}


async def _async_energy(hass: HomeAssistant, entities: Entities) -> list[Usage]:
    """The user must change it: the values of a new entity start at a different number."""
    if not _names(await async_energy(hass), entities):
        return []
    return [Usage(ENERGY, ENERGY, "Energy", ENERGY_URL, manual=True)]


def _names(value: Any, entities: Entities) -> bool:
    if isinstance(value, Mapping):
        return any(_names(v, entities) for part in value.items() for v in part)
    if isinstance(value, (list, tuple, set, frozenset)):
        return any(_names(v, entities) for v in value)
    return isinstance(value, str) and entities.new(value) is not None


def _tessera(entities: Entities, screens: Collection[Screen]) -> Iterator[Usage]:
    for screen in screens:
        usage = Usage("tessera", screen.entity_id or screen.id, screen.name, screen.url)
        if screen.layout:
            result = replace_on_tiles(screen.layout, entities.ids)
            if result.layout != screen.layout:
                usage.change = True
                usage.before, usage.after = plain(screen.layout), plain(result.layout)
            if result.left:
                usage.notes = [NOTE_ACTION]
        else:
            usage.manual = any(e in entities.ids for p in screen.places for e in p.entities)
        if usage.names_old:
            yield usage
