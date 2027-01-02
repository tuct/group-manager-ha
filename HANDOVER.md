# Handover: Group Manager 0.1.0

Status on 2026-12-28. For the next person or session that works on this repo.

## State

- The branch is `main`. The first commit is `2e2daad` ("Group Manager 0.1.0: all light and switch groups on one page"). The commit "Redesign the Groups page" adds the new panel design.
- The design is a private canvas: https://claude.ai/artifact/HGNNnKNfQr6GayJWrbMMuv. The panel is the reference where the two differ.
- The public repo is https://github.com/tuct/group-manager-ha. The release 0.1.0 is from 2026-12-31.
- It runs on the owner's Home Assistant 2026.12.3 since 2026-12-28 (commit `ec62747`, installed through the built-in marketplace): 18 groups, no errors. The controls ("Controlled by", `controls.py`) run there since commit `bf2c56d`. Automations, scripts and BILRESA are correct. One line for each button and the view **Remotes** run there since commit `960c30e`.
- Newest change (2026-12-28): the new start page with lines, one page for each item, the networks of the Matter devices, and deleted deCONZ groups. Ask the owner before you commit, push or install the next change.
- The owner's setup: deCONZ (most Zigbee groups), IKEA Matter-over-Thread devices, Group helpers. ZHA and Zigbee2MQTT are supported but are not in their setup.

## What it does

A sidebar page **Groups** (administrators only). The start page has one block for each area, below each other, with three lists: remotes and automations, groups, lights and switches (owner's choice). Lines show the connections, also between areas and without a selection (owner's choice: no second card for a remote in the other area). A selection highlights what is connected, and hides and moves nothing. The user can change this to **Related** or **Only connected** below the bar (owner's choice). **Related** also keeps what each connected item is connected to, but not highlighted (`_related`). The browser keeps it in `localStorage`. There are no toggles on the start page, only on the pages of groups and lights (owner's choice).

For each group:

- the members, each with its protocol (Zigbee, Matter, MQTT, ...);
- the source (HA group, YAML group, deCONZ, ZHA, Zigbee2MQTT, Matter Binding Helper);
- the kind and the number of commands: **Native** (the devices know the group, one command), **Hybrid** (a software group with a native group in it) or **Software** (one command for each member);
- **Can be faster**: a hint when the group can need fewer commands, with a button that puts an existing native group in place of its members.

Group Manager groups and Group helpers can be made, changed, renamed and deleted on the page. Native groups are read-only, with a link to where they are edited.

## Structure

The structure is copied from `room-climate-ha`: a plain web component with no build step, `panel_custom`, WebSocket commands, pytest-homeassistant-custom-component and node tests.

| File | What |
|---|---|
| `custom_components/group_manager/__init__.py` | Setup: builds the `GroupIndex` with the parts of `sources/registry.py`, starts it after HA has started, registers the panel |
| `model.py` | `Group` and `Member` dataclasses; `member_protocol()` maps an entity to its protocol, with the descriptions of the integrations |
| `integration.py` | `Integration`: what the shared code and the page must know about an integration (name, app, protocol, native groups, remotes). Each file in `sources/` registers one. The snapshot has them as `integrations`, and `learn()` in the panel puts them in its tables. Do not put a list of integrations in shared code: `test_integrations.py` finds it |
| `sources/registry.py` | The list of the integration files, and `make_all()`. Each file has `make(hass, options)`, which returns `Parts` (sources, readers, trigger readers) |
| `compat/check.py` | The real Home Assistant and libraries in place of stand-ins, without the pytest plugin, because that stays behind Home Assistant. `.github/workflows/compat.yml` runs it each night with the release and the beta. It also checks the sensor of Tessera in the source of that project. It does not check the page or dashboards |
| `sources/__init__.py` | The `Source` protocol, `StaticSource`, and `device_groups()`, shared by ZHA and Zigbee2MQTT (one Group for each group entity on the group's device) |
| `sources/helper.py` | Group helpers: config entries of domain `group`, `options["group_type"]` light/switch, members from `options["entities"]` |
| `sources/yaml_group.py` | YAML groups: states with an `entity_id` attribute on platform `group` with no config entry. Skips Group helpers and entities of other sources |
| `sources/deconz.py` | `entry.runtime_data.api.groups`. Group entity unique id `<bridgeid>-<deconz_id>`; member lights by `light.unique_id`, as a light or (plugs) a switch. pydeconz ignores the event of a deleted group, so `async_refresh` reads `GET /groups` each time a panel opens and hides the groups that are gone. It also hides `Phoscon_All_Off` by its name: Phoscon makes this group by itself, and deCONZ does not mark it |
| `sources/zha.py` | `zha.helpers.get_zha_gateway_proxy(hass).group_proxies`; members by the device registry connection `("zigbee", ieee)` |
| `sources/z2m.py` | Subscribes to the retained `<base>/bridge/groups`. Group device identifier `("mqtt", "zigbee2mqtt_<code>_<id>")` (the code is the base topic, each character as its number), members `("mqtt", "zigbee2mqtt_<ieee>")` |
| `sources/hue.py` | Lights of the platform `hue` with the attribute `is_hue_group`. The attribute `entity_id` has the lights, and `lights` has their names. It uses no internals of the integration. An unavailable group has no attributes, so the source keeps the lights from before. API v1 has no `entity_id`, so its groups do not show |
| `sources/zwave.py` | The associations of each Z-Wave device, without the lifeline. Lights and switches by unique id `<home>.<node>-<command class>-<endpoint>-…` |
| `sources/matter_helper.py` | Entities with the attribute `matter_group_id` (Matter Binding Helper). Panel path `/matter-binding-helper-panel` |
| `index.py` | `GroupIndex`: asks every source, catches errors for each source (shown as `errors`), and follows changes with a 1 s debounce. It listens to registry events, member changes (the `entity_id` attribute), `SIGNAL_CONFIG_ENTRY_CHANGED` and source events |
| `own_groups.py` | The groups of Group Manager itself (owner's choice: a Group helper is no longer a requirement). Each one is a config subentry of type `group` in the Group Manager entry. The unique id of its light is the subentry id. Its id on the page is `own:<subentry id>`. `make_layout` finds the lamps to show and the parts that get a command. `async_from_helper` and `async_to_helper` change the type and keep the same entity registry entry (`async_update_entity_platform`), so the entity ID, area, labels and voice settings stay |
| `light.py` | `OwnLight`: the state comes from core's `LightGroup`, the commands do not: one for each native group, or its lamps if it is unavailable, and `switch.turn_on` / `turn_off` for switches. Do not set core's `GenericGroup` on it: Home Assistant would then send each command to the lamps. The attribute `entity_id` lists the lamps |
| `helpers_flow.py` | Create, update and delete Group helpers through the core flows. Checks: domain, members exist, no duplicates, no group inside itself (at any depth). A rename sets the entry title and reloads, because the group entity takes its name from the title |
| (panel) `_wholeOf`, `_partOf` | A hybrid group that is kept together, and the one native group in it, are one group for the user (owner's choice: the native group is only a vehicle). Not if the link is off, or if the native group is also in a different group: then the lines would not be true |
| `suggestions.py` | The groups to suggest. `switched_together()` finds the sets in one configuration, and `candidates()` ranks them. `async_suggestions()` reads `raw_config` of the loaded automations and scripts (core has blueprints filled in there). The panel adds a group for each light or switch with the mark **Direct** (`_directIdeas`, ids `direct:…`). The dismissed ids are in the snapshot and the store `group_manager.dismissed` (`index.py`) |
| `controls.py` | What controls each light and group: automations and scripts, and the words for what a button does. The readers of IKEA BILRESA subentries, deCONZ rules, Zigbee2MQTT bindings and ZHA binding tables are in their files in `sources/`. A reader can have `async_load` and `async_refresh`; the index calls them. Read-only |
| `screens.py` | The dashboards and Tessera screens that a light or group is on. Read-only. Dashboards: `hass.data["lovelace"]`, event `lovelace_updated`. Tessera: the sensors `sensor.esp_screens_<screen>` with the attributes `tiles` and `page_list`, which Tessera documents for other integrations. No Supervisor token, no ingress session |
| `replace.py` | Replaces entities in one configuration (pure). What is not certain stays, with a `NOTE_` word. A mixed on/off/toggle action becomes `homeassistant.*`; never with an area target, because that reaches everything in the area |
| `usages.py` | Finds each place that uses entities, with the configuration before and after. Reads the files of the core editor (`automations.yaml` and others) and the loaded automations, scripts and scenes. `Usage.steps` has the steps that the user does (`by_hand.py`). Also reads dashboards, BILRESA subentries, groups, the options of helpers (`helper_entries`, never `entry.data` of other integrations) and Tessera screens |
| `use_group.py` | Puts a group in place of its members in the actions of one configuration (pure). Mode `all`: actions that name all members together. Mode `some`: also a part of the members, if the user selects it. Stricter than `suggestions.py`. Mode `template`: the ids in a template that selects the target, if each id is certain to be a target. A device id becomes the entity id of its one light, only in the last action: an empty entity id is an error, an empty device id is not |
| `by_hand.py` | IKEA BILRESA and Tessera: Group Manager does not write there. It makes the steps (`place`, `old`, `new`) for the user. `async_check` finds if each step is `done`, `open` or `unknown`. A step is done when the old entity is not at that place any more. The command is `group_manager/by_hand/check` |
| `cards.py` | The same for a dashboard, card by card (pure). A card id is its path (`views/0/cards/3`) |
| `group_usage.py` | `GroupUsage`: each place that uses the members, its choices, and the configuration before and after for a selection. The store `group_manager.group_usage` has what each place was before, for **Change back** |
| `scenes.py` | The scenes: each light with its setting, and what the scene does not set any more. Scenes of a gateway come from a `SceneReader` in `sources/` |
| `scene_repair.py` | Repairs a scene of the scene editor: other lights in place of the ones that are gone, old white tones, single lamps in place of a group. Preview, start and revert, the same as `group_usage.py` |
| (panel) `_overlapsIn`, `_partsIn` | Where a group and a scene overlap: a lamp that a scene sets two times, and a scene with only the native part of a hybrid group |
| `show_as.py` | A switch to a light through core's `switch_as_x` flow, whole switch groups, and the way back. Records with the configurations from before are in the store `group_manager.show_as`. The panel saves through `config/<domain>/config/<id>` and `lovelace/config/save`, so core validates, locks and reloads |
| `link.py` | `GroupLinks`: keeps a hybrid group together. Follows the state of the leaders (native groups, lights with a direct remote, or what the user selected). Sends what is different to the other members. The context of a state shows if Home Assistant did it: a command that also reached the followers, and a scene, do not lead; a state against the command is a remote. The store `group_manager.link` has the groups by config entry. The last 50 decisions are in the diagnostics |
| `follow.py` | Automations that make lights follow another light, on and off (`follow_of` is pure). `async_followers` makes the suggestions with `follow`: the leader, the automations that the group replaces, and entities that do not exist. These automations give no other suggestion |
| `networks.py` | The network of each Matter device (Thread, Wi-Fi, Ethernet), from the feature map of the Network Commissioning cluster (attribute `0/49/65532`). In the snapshot as `networks` |
| `websocket.py` | `group_manager/groups` (a subscription: the full snapshot now and after each change); `group_manager/helper/create`, `update`, `delete` and `change`. A light group is a Group Manager group, and a switch group is a helper. `change` goes from one type to the other. The others: `group_manager/suggestion/dismiss`; `group_manager/use_group/preview` and `start`; `group_manager/show_as/preview`, `start` and `finish`; `group_manager/by_hand/check`; `group_manager/link/set`; `group_manager/zha/read_bindings`. `use_group` takes `part` (only the uses of one member, all selected) and, before the group exists, `name` with an empty `group`. `to` is the other way, for the page before a hybrid group is deleted: this member in place of the group, and in `off` the automations that did the work before (`follow.async_replaced`) |
| (panel) `_preview`, `_ask`, `_line` | The preview of a change (owner's choice: every change, in a large dialog or a page, with an overview and details). `build` makes the preview from the data of now, and runs again when the user confirms: if the result is different, the new one shows and nothing happens. `_line` is one line of it, `_groupLine`, `_areaLines`, `_placesLine`, `_typeLine` and `_linkLine` make the usual ones. A page that is a preview has `_foot`: the overview adjacent to the button, and no second question. `_toast` with `back` shows what Undo does first. Give each new change a preview |
| `config_flow.py` | One entry. The option is the Zigbee2MQTT base topic (default `zigbee2mqtt`) |
| `panel.py` | Copied from room-climate-ha without the dashboard cards. URL `/group-manager`, static `/group_manager_static`, version and hash cache key, 60 s grace on reload |
| `frontend/group-manager-panel.js` | The panel: the start page, one page for each item, the form, the dialogs. `_map` makes the items and the connections, `_path` finds what is connected to an item, and `_areaBlocks` puts the items in their areas. `nearOrder` puts connected areas near each other (owner's choice). `linePaths` makes the lines from the positions of the cards. Each step is an entry in the browser history (`_go`, `_popped`), so the back button of the mouse works. Back in the toolbar goes back `steps` entries. A remote is unavailable when all entities of its device are (`_isUnavailable`). `_walk` counts commands through nested groups, `_talks` finds the Zigbee network of an entity from `hass.entities` and `hass.devices`, `_advise` makes the hints. `_areaPlace` finds where Home Assistant keeps an area (the device, or the entity if it has its own). `_suggestAreas` finds areas from the connections, and `_writeAreas` saves them with the registry commands of core. A group uses its device only for deCONZ, because the device of a ZHA group is the coordinator. Toasts go through the `hass-notification` event |

## Differences from the plan

- `group_manager/groups` is one subscription command. The plan had a separate `subscribe` command.
- The minimum in `hacs.json` is **2026.10.0**, not 2026.11.0. The reason: the tests can only run on 2026.10.4 (refer to Tests).
- Device lookups use `device_registry.async_get_devices(...)`. HA 2026.10 deprecates `async_get_device(identifiers=..., connections=...)`; it breaks in 2027.8.

- Hints for faster groups were a v2 idea. The owner moved them to v1.
- The words are Native, Hybrid and Software (owner's choice), not "At once" and "One by one".
- The sources add the warning `other_members` when a native group can control more than the members shown. The panel does not suggest such a group, because the swap would switch other devices too.

## Tests

| What | Command | Result on 2027-01-02 |
|---|---|---|
| Backend | `pytest -q -p no:cacheprovider` | 438 passed, HA 2026.10.4 |
| Panel | `node --test tests/frontend_panel.mjs` | 176 passed |
| Lint | `ruff check .` and `ruff format --check .` | clean |

**On Windows:** HA does not support Windows. Use a Python 3.14.8 venv from uv and a POSIX shim on `PYTHONPATH`. The memory note `ha-tests-on-windows` has the details. The session's copies (`gm-venv`, `gm-shim` in the scratchpad) can be gone; build them again:

1. Run `uv venv -p 3.14.8 <venv>`.
2. Run `uv pip install -p <venv>/Scripts/python.exe -r requirements_test.txt`.
3. Make the shim: `fcntl.py` and `resource.py` stubs, and a `sitecustomize.py` that fixes `socket.socketpair` and registers a stub `bluetooth_adapters.systems.linux.LinuxAdapters`. That class needs `adapters` as a **class** attribute.
4. Run `PYTHONPATH=<shim> <venv>/Scripts/python.exe -m pytest -q -p no:cacheprovider`.

Node is not installed. Run the panel tests with `uvx --from nodejs-wheel-binaries python -c "import nodejs_wheel,sys; sys.exit(nodejs_wheel.node(sys.argv[1:]))" --test tests/frontend_panel.mjs`.

**HA 2026.12:** the newest test plugin (0.13.375) pins HA 2026.10.4. HA 2026.12.3 does not run under it, also with `uv --override`: 2026.12 aliases `httpx` to `httpx2`, and the plugin imports the removed `logger._clear_logger_overwrites`. On 2026.12.3, only these checks were possible:
- every module imports;
- the core APIs the code uses exist (group flow steps and option keys, `group_proxies`, the deCONZ unique id format, `async_get_devices`, the config entry signal).

Run the full tests on 2026.12 when a newer plugin is on PyPI.

**Stubs:** deCONZ and ZHA are not installed in the test venv (no `pydeconz`, no `zha`). Their tests use `SimpleNamespace` stubs that copy the core data shapes. The deCONZ test sets the stub entry back to `NOT_LOADED` before teardown. Otherwise HA tries to unload it and imports `pydeconz`.

## Known gaps and risks

- The ZHA and Zigbee2MQTT adapters rest on the source code of these projects, not on a live system. The deCONZ groups run on the owner's system.
- deCONZ: groups with no lights are skipped, as the deCONZ integration skips them. Light groups only; deCONZ has no switch groups.
- ZHA and Zigbee2MQTT: a group with no entity is shown once, with the warning `no_entity`, in the domain its members have (default light).
- Zigbee2MQTT: the link to its frontend is missing (the ingress URL is not known). The card says "Edit in the Zigbee2MQTT frontend" with no link.
- The hints rest on `primary_config_entry`, `via_device_id` and `identifiers` in `hass.devices`. Check them on the owner's system: a hint must only name lights of one coordinator.
- The number of commands is what Home Assistant sends to integrations. An integration can still split or join them.
- The panel draws its own buttons and switches with the design tokens. A custom panel cannot rely on the `ha-*` components, because Home Assistant loads them only when it needs them.
- The member picker shows only entities that have a state.
- Only `light` and `switch`. Old-style `group.*` entities and cover, fan and valve groups are not shown.
- `images/overview.png` and `images/edit-group.png` show **example data** from a fake `hass` in headless Edge, not a real installation. Replace them after the first real run.

- Suggestions: the analysis ran on the owner's live configurations on 2026-12-27 (read only) and found the two expected switch groups. The installed integration gives the same result. `raw_config` and `hass.data["automation"]` are core internals; check them after a core update.
- Show as light: tested with core's real `switch_as_x` and `group`, and with simulated saves. The owner converted two ESPHome relays with it on 2026-12-29, also in two automations and a dashboard. The way back is not used there yet. Deleting a Group helper makes its members visible, so `show_as.py` hides the switches again.
- Add to a group: `_runAdd` does the steps in this order. (1) If the user adds a switch to a Group helper, change it to a Group Manager group. (2) Create or change the group. (3) Link. (4) Use the group. (5) Turn off the automations. `_undoAdd` goes back in reverse order. The panel remembers the steps only while the page is open. After that, each part has its own way back.
- Link: tested with simulated remotes only. Check the times on a real system: 0.3 s between two copies, and 1 s until most lights of a native group are enough. The link does not copy a remote that dims in the 5 seconds after a command for the full group. The state still has the context of the command.
- Later (owner's decision, ask first): add lights to native groups and create them in deCONZ, ZHA and Zigbee2MQTT.
- Suggestions: a group helper for switches does not make them faster. It only makes the automations simpler.

- Controls: the owner's deCONZ remotes are members of empty groups only, so group membership says nothing. The reader uses the rules (`/rules`). Phoscon names the sensors in its rules by their unique id, not by their number. The reader accepts both (confirmed on the owner's gateway with `960c30e`: 7 of 9 remotes have rules). **Download diagnostics** (`diagnostics.py`) has the conditions of each rule and the ids of the sensors.
- Controls: `Control.does` has one entry for each button and press. The button names of a deCONZ remote come from `REMOTES` in the core file `deconz/device_trigger.py`. The numbers of the presses are in `_PRESS_CODES`.
- Controls: deCONZ sends no event for rules. They are read at the start and each time a panel opens. The error text never has the address, because the address contains the API key.
- Controls: a template target counts for every entity id and device id in its text. A target in a variable is not found.
- Controls: none of the owner's Matter devices has the Binding cluster, so there is no reader for Matter bindings.
- Controls: `HueReader` reads `api.config.behavior_instance` of the bridge object. The Hue API does not document the format. The dimmer switch has `buttons` by id, and the tap dial has `button1` to `button4` and `rotary`. Samples: the fixtures of `aiohue`. No real bridge is tested.
- Controls: `ZwaveReader` asks Z-Wave JS for the associations each time a panel opens. It answers from its memory, so no device must be awake. No real network is tested.
- Next integration (owner, 2026-12-30): Switch Manager, after the others. Its settings are in the store `switch_manager`.
- Controls: `Z2mSource.sender` finds the device of an MQTT trigger by its topic, with the names from `bridge/devices`. Topics with a wildcard or a template are not found.

## Next steps

In this order:

1. Done on 2026-12-27: the public repo exists and `main` is pushed.
2. Done on 2026-12-28: installed on the owner's HA. Ask the owner before each installation, because it needs a restart.
3. Fix what the first run shows. Then take real screenshots, ideally with `scripts/screenshots.py` from room-climate-ha, adapted.
4. Copy the Starlight `site/` folder and `pages.yml` from room-climate-ha, with a new `site/config.json`.
5. Release 0.1.0: a git tag and a GitHub release. Add a card to `tuct.github.io` (the `index.html` of the repo `tuct/tuct.github.io`).
6. v2 ideas from the plan:
   - Create the native group from the hint. The `zha/group/add` and `zha/group/members/add` commands exist.
   - Edit native ZHA and Zigbee2MQTT groups on the page.
   - Matter groupcast when HA supports it (OpenHomeFoundation roadmap #216).
   - Cover, fan and valve groups.

## Rules from the owner

- Group Manager links to automations. Each change has a preview (owner's decision on 2026-12-30). It changes automations only after a preview that the user confirms: to show a switch as a light, or back, and to put a group in place of its members (owner's decision on 2026-12-29). For a group, the user selects each place. Only the automations that already control all members are selected from the start.
- Follow https://contributors.home-assistant.io/design/ for all UI work.
- Dashboards and screens on the start page (owner's choices): only remotes and automations show from the start. A view of a dashboard has no area. Thus it has one card in each area where it is used, with only the connections there (`_map`, `_path`). A Tessera screen is an ESPHome device and has the area of that device. They are no controls: they do not count, and get no red line. `_hiddenLeft` hides types, but the facts stay.
- A hybrid group can have only a native group in it (owner's request): automations use its entity ID, which stays the same after a change from Zigbee to Matter. The page `add-to` with `|only`. There is no link, because nothing follows. The two groups are one card.
- Do not suggest to change a remote that controls a light or a native group directly, for example Zigbee to Zigbee (owner's decision on 2027-01-02). It shows below **Works without a change**.
- IKEA BILRESA and Tessera (owner's decision on 2027-01-02): only tell the user what to change, give a link, and check the result, until these projects have an official interface. Advise a group each time, because the user then changes the remote or the screen only one time. The writers (`tiles.py`, `async_save`, `async_remote`) are in the git history before this date.
- A native group that is used through Home Assistant gets the recommendation for a hybrid group (`_wrapFor`, owner's request). Remotes in the same network do not count.
- Suggestions from screens (`async_on_screens`): only lights, only one area, and only if nothing has all of them already. Switches gave bad suggestions, for example three printers.
- A view of a dashboard is an item on the start page, not the dashboard (owner's choice): the owner knows the views by name.
- The README is short: what it does, installation and first steps. All other user documentation is in `docs/`, with one page for each task. Links from the README are absolute, because HACS shows it in Home Assistant.
- Write READMEs and user docs in ASD-STE100 (Simplified Technical English).
- Do not commit secrets, tokens or photo EXIF data.
- The owner merges PRs and decides about pushes. Ask before an outward action.
- Do not poll CI in long foreground waits. The owner watches CI.
- Plan: `C:\Users\tobis\.claude\plans\hazy-tickling-nautilus-of-7c4c7e74-544c-42c1-8f5b-b103537e54dd.md`.
