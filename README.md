<div align="center">

<img src="https://raw.githubusercontent.com/tuct/group-manager-ha/main/custom_components/group_manager/brand/icon@2x.png" width="112" alt="Group Manager icon: three bulbs joined into one group">

# Group Manager

**See what controls your lights, and keep it simple when they change.**
All remotes, groups, lights and switches in Home Assistant on one page.

<img src="https://raw.githubusercontent.com/tuct/group-manager-ha/main/images/overview.png?v=0.1.0-6" width="720" alt="The start page with example data. It has one block for each area, with remotes and automations, groups, and lights and switches. Lines connect the items. A remote in the kitchen is selected. The groups and lights that it controls in the kitchen and in the living room are highlighted">

**Status: 0.1.0, the first version.** It shows what is connected, and it makes and changes groups.
It runs on one real Home Assistant installation, with deCONZ and Matter. The tests of ZHA, Zigbee2MQTT, Philips Hue and Z-Wave use simulated data only.

[![HACS custom repository](https://img.shields.io/badge/HACS-custom-41BDF5)](#installation)
[![Home Assistant 2026.10 or newer](https://img.shields.io/badge/Home%20Assistant-%E2%89%A5%202026.10-18BCF2?logo=homeassistant&logoColor=white)](#requirements)
[![License](https://img.shields.io/github/license/tuct/group-manager-ha?color=6B7A83)](./LICENSE)

</div>

## Why

Home Assistant has groups, but they are in many places:

- Group helpers are in *Settings > Devices & services > Helpers*. You open them one at a time.
- deCONZ, ZHA and Zigbee2MQTT keep their own Zigbee groups, each in their own page.
- Philips Hue keeps its rooms and zones in the Hue app.
- Home Assistant has no Matter groups yet.

A group also switches its members in one of three ways:

- **Native**: the devices know the group. All members switch at once, with one command.
- **Hybrid**: a software group contains a native group.
- **Software**: Home Assistant sends a command to each member. The members can switch unevenly.

Group Manager shows all groups together, with the kind and the number of commands. It also shows which groups can need fewer commands.

## What you can do

- **See what is connected.** Lines connect remotes, automations, groups and lights, also between areas. Refer to [The start page](https://github.com/tuct/group-manager-ha/blob/main/docs/start-page.md).
- **Find what controls a light**, and what each button of a remote does. Refer to [Lights and their controls](https://github.com/tuct/group-manager-ha/blob/main/docs/controls.md).
- **Create and change groups.** A group can contain lights, native groups and smart plugs. Refer to [Groups](https://github.com/tuct/group-manager-ha/blob/main/docs/groups.md).
- **Add any light to a Zigbee group.** The lights stay together, also when a remote controls the Zigbee group directly. Refer to [Hybrid groups](https://github.com/tuct/group-manager-ha/blob/main/docs/hybrid-groups.md).
- **Use suggestions.** Group Manager finds lights that switch together, and puts the new group in your automations and dashboards. Refer to [Suggested groups](https://github.com/tuct/group-manager-ha/blob/main/docs/suggestions.md).
- **Set areas** for many items at the same time. Refer to [Set areas](https://github.com/tuct/group-manager-ha/blob/main/docs/areas.md).
- **Show a switch as a light**, and use the light in all places. Refer to [Show a switch as a light](https://github.com/tuct/group-manager-ha/blob/main/docs/show-as-light.md).

Group Manager shows a preview before each change in Home Assistant. Nothing changes until you confirm. Refer to [Check a change before it happens](https://github.com/tuct/group-manager-ha/blob/main/docs/preview.md).

## What it reads

- **Groups**: Group helpers, YAML groups, deCONZ, ZHA, Zigbee2MQTT, Philips Hue, and the Matter Binding Helper.
- **Controls**: automations, scripts, IKEA BILRESA, deCONZ, ZHA, Zigbee2MQTT, Philips Hue and Z-Wave.
- **Uses**: dashboards and Tessera screens.

[Integrations](https://github.com/tuct/group-manager-ha/blob/main/docs/integrations.md) shows the details and the limits.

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

## First steps

1. Open **Groups** in the sidebar.
2. Select a light or a remote. Group Manager highlights all connected items.
3. Select **Open details** to see the page of the item.
4. Select **Back**.
5. Find a card with the text **Suggested group**.
6. Select **Open details** to read the suggestion.

**Caution:** Do not remove Group Manager while you use its groups. If you remove it, Home Assistant also deletes the groups that it made. Refer to [Use a Group Manager group](https://github.com/tuct/group-manager-ha/blob/main/docs/groups.md#use-a-group-manager-group).

## Documentation

- [All documentation](https://github.com/tuct/group-manager-ha/blob/main/docs/README.md)
- [Development](https://github.com/tuct/group-manager-ha/blob/main/docs/development.md)
- [Version history](https://github.com/tuct/group-manager-ha/blob/main/docs/history.md)

## License

MIT. Refer to [LICENSE](./LICENSE).
