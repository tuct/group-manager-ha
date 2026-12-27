<div align="center">

<img src="https://raw.githubusercontent.com/tuct/group-manager-ha/main/custom_components/group_manager/brand/icon@2x.png" width="112" alt="Group Manager icon: three bulbs joined into one group">

# Group Manager

**All light and switch groups in Home Assistant on one page.**
See the members of each group, the protocol of each member, and how the group switches them.

<img src="https://raw.githubusercontent.com/tuct/group-manager-ha/main/images/overview.png?v=0.1.0" width="720" alt="The Groups page with example groups by area: a Matter Binding Helper group, a Home Assistant group with Zigbee and Matter members marked Mixed, a deCONZ group marked At once, a switch group, and a ZHA group with no entity">

**Status: 0.1.0, the first version.** It shows the groups and makes and changes Group helpers.
It is not tested on a real Home Assistant installation yet.

[![HACS custom repository](https://img.shields.io/badge/HACS-custom-41BDF5)](#installation)
[![Home Assistant 2026.10 or newer](https://img.shields.io/badge/Home%20Assistant-%E2%89%A5%202026.10-18BCF2?logo=homeassistant&logoColor=white)](#requirements)
[![License](https://img.shields.io/github/license/tuct/group-manager-ha?color=6B7A83)](./LICENSE)

</div>

## Why

Home Assistant has groups, but they are in many places:

- Group helpers are in *Settings > Devices & services > Helpers*. You open them one at a time.
- deCONZ, ZHA and Zigbee2MQTT keep their own Zigbee groups, each in their own page.
- Home Assistant has no Matter groups yet.

A group also switches its members in one of two ways:

- **At once**: a native Zigbee group sends one message on the network. All members switch at the same moment.
- **One by one**: a Home Assistant group sends one command to each member. On Zigbee and Thread, the members can switch one after another. This is the "popcorn" effect.

Group Manager shows all groups together, with the way each group switches.

## What it shows

| Source | What Group Manager reads | Edit |
|---|---|---|
| Group helpers (light, switch) | The config entries of the `group` integration | On the page |
| YAML groups (`platform: group`) | The `entity_id` attribute of the group entity | In `configuration.yaml` |
| deCONZ | The groups of the deCONZ gateway | In deCONZ (Phoscon) |
| ZHA | The ZHA groups | On the ZHA *Groups* page |
| Zigbee2MQTT | The topic `zigbee2mqtt/bridge/groups` | In the Zigbee2MQTT frontend |
| Matter | The group entities of the [Matter Binding Helper](https://github.com/cedricziel/ha-matter-binding-helper) | In the Matter Binding Helper |

For each group, the page shows:

- The name, the state and a toggle.
- The source and the way it switches: **At once** or **One by one**.
- The members, with their state and protocol. A click on a member opens its details.
- **Mixed** when the members use different protocols. Such a group cannot be one native group.

<img src="https://raw.githubusercontent.com/tuct/group-manager-ha/main/images/edit-group.png?v=0.1.0" width="560" alt="The Edit group dialog: the name, a member list with search and check boxes, Hide the members, and On only when all members are on">

## Requirements

- Home Assistant 2026.10 or newer.
- For Zigbee2MQTT groups: the MQTT integration.
- For Matter groups: the [Matter Binding Helper](https://github.com/cedricziel/ha-matter-binding-helper).

## Installation

1. In HACS, open the menu and select **Custom repositories**.
2. Add `https://github.com/tuct/group-manager-ha` with the type **Integration**.
3. Search for **Group Manager** and install it.
4. Restart Home Assistant.
5. Go to *Settings > Devices & services > Add integration*.
6. Select **Group Manager**.

The page **Groups** appears in the sidebar. Only administrators see it.

## Use

### Make a group

1. Select **New group**.
2. Type a name.
3. Select **Light group** or **Switch group**.
4. Select the members. Use the search field to find them.
5. Optional: select **Hide the members** or **On only when all members are on**.
6. Select **Create**.

Group Manager makes a normal Group helper. It is the same helper as the one from *Settings > Helpers*.

### Change or delete a group

1. Find the group on the page.
2. Select **Edit** or **Delete**. These buttons are on Group helpers only.

For a native group, select **Edit in …**. This opens the page where you change that group.

### Find groups that switch one by one

1. Select **Only one by one**.
2. Look at the members of each group. When all members are Zigbee devices on one coordinator, a native Zigbee group switches them at once.

## Options

*Settings > Devices & services > Group Manager > Configure*:

- **Zigbee2MQTT base topic**: the base topic of Zigbee2MQTT. The default is `zigbee2mqtt`.

## Development

- Backend tests: `pytest` with [pytest-homeassistant-custom-component](https://github.com/MatthewFlamm/pytest-homeassistant-custom-component).
- Panel tests: `node --test tests/frontend_*.mjs`. No build step and no dependencies.
- Lint: `ruff check .` and `ruff format --check .`.

[Version history](docs/history.md)

## License

MIT. Refer to [LICENSE](./LICENSE).
