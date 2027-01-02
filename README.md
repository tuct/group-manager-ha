<div align="center">

<img src="https://raw.githubusercontent.com/tuct/group-manager-ha/main/custom_components/group_manager/brand/icon@2x.png" width="112" alt="Group Manager icon: three bulbs joined into one group">

# Group Manager

**See what controls your lights, and keep it simple when they change.**
All remotes, groups, scenes, lights and switches in Home Assistant on one page.

▶ **[Watch the video: Swap a light without breaking Home Assistant](https://youtu.be/aaGmM67J3ag)** (3 minutes, on YouTube)

**Status: 0.1.1, an early version.** It shows what is connected, makes and changes groups, and helps you to replace lights.
It runs on one real Home Assistant installation, with deCONZ, Matter, IKEA BILRESA and Tessera. The tests of ZHA, Zigbee2MQTT, Philips Hue and Z-Wave use simulated data only.

<!-- ha-marketplace:exclude-start -->

[![Marketplace: custom repository](https://img.shields.io/badge/Marketplace-custom%20repository-41BDF5)](#installation)
[![Home Assistant 2026.10 or newer](https://img.shields.io/badge/Home%20Assistant-%E2%89%A5%202026.10-18BCF2?logo=homeassistant&logoColor=white)](#requirements)
[![Nightly check with the newest Home Assistant and its beta](https://img.shields.io/github/actions/workflow/status/tuct/group-manager-ha/compat.yml?event=schedule&label=nightly%20check)](https://tuct.github.io/group-manager-ha/docs/compatibility/)
[![License](https://img.shields.io/github/license/tuct/group-manager-ha?color=6B7A83)](./LICENSE)

<!-- ha-marketplace:exclude-end -->

</div>

## Main features

<img src="https://raw.githubusercontent.com/tuct/group-manager-ha/main/images/main-features.webp" width="830" alt="A short animation. The left side shows an example home, and the right side shows its connections. Each new lamp adds links. One lamp is replaced, and links break. Group Manager puts a group in between, and the lines become clean. Lights are replaced, and the rest continues to work. Then one press activates the scene Movie in the living room: the dining lights go off, and the lights at the couch are dim. The kitchen does not change">

- **[See everything on one page](#all-your-lights-on-one-page).** Remotes, automations, dashboards, touch screens, groups, scenes and lights. Lines show what controls what.
- **[Replace a light or switch without broken links](#correct-a-light-or-switch-that-you-replaced-or-added-again).** Group Manager finds what is gone and proposes the new device. It corrects groups, automations, scenes and dashboards.
- **[Put all your lights in one group](#combine-zigbee-matter-and-the-others-in-one-group).** Zigbee, Matter and Wi-Fi lights work together, also with smart plugs. The Zigbee part still needs only one command.
- **[Find the groups that are missing](#find-the-groups-that-are-missing).** Group Manager suggests a group, and uses it in your automations and dashboards.
- **[Use groups and scenes together](#use-groups-and-scenes-together).** See what each scene sets. Repair scenes with lights that are gone or set two times.
- **[Check each change first](#check-each-change-first).** A preview shows what changes. You can undo most changes.

## Why

A smart home starts simple: one remote and one light. Then it grows.

1. **Mixed lights need glue.** A Zigbee group cannot contain a Matter light or a Wi-Fi light. You add automations that make the other lights follow.
2. **Each control has its own links.** Remotes, automations, dashboards and touch screens all name the same lights.
3. **You replace one lamp, and the links break.** You must find and change each of them.

The solution is a group between the controls and the lights. When you replace a light, you change only the group.

Some remotes and touch screens have their settings in a different app. Select a group there one time, and you do not change them again.

Group Manager shows you where a group is missing. It makes the group, also with lights of different types, and uses it in your automations and dashboards.

For more about this problem, refer to the blog post: [How Home Assistant lights turn into spaghetti, one lamp at a time](https://tuct.github.io/blog/mixed-light-groups/).

## All your lights on one page

Each area has its own block. Remotes and automations are on the left, groups and scenes are in the middle, and lights and switches are on the right.

<img src="https://raw.githubusercontent.com/tuct/group-manager-ha/main/images/start-page.png" width="830" alt="The start page with example data. The kitchen and the living room each have a block. Lines connect the remotes and automations to the groups and scenes, and these to Zigbee and Matter lights and a Tasmota plug. One scene has the mark Needs repair. Red lines go through a suggested group for a window lamp that has no group">

## See what controls every light

Select a light, a group or a remote. Lines show everything that is connected to it, also between areas. The page of the light shows what each button and automation does.

<img src="https://raw.githubusercontent.com/tuct/group-manager-ha/main/images/loop-see.webp" width="830" alt="An animation with example data. The user selects a window lamp. Lines to a remote, an automation and a scene light up. Then only the connected items show, and the page of the lamp lists what controls it">

Refer to [The start page](https://github.com/tuct/group-manager-ha/blob/main/docs/start-page.md) and [Lights and their controls](https://github.com/tuct/group-manager-ha/blob/main/docs/controls.md).

## Replace a light, and the rest continues to work

Clear the old light in the group and select the new one. The preview shows what changes. Remotes and automations that control the group stay as they are.

<img src="https://raw.githubusercontent.com/tuct/group-manager-ha/main/images/loop-replace.webp" width="830" alt="An animation with example data. The user edits a kitchen group, clears the old Zigbee lamp, and selects a new Matter lamp. A preview shows the change. After the save, the same remote and automation control the group with the new lamp">

You can change from Zigbee to Matter in this way, one device at a time. Refer to [Groups](https://github.com/tuct/group-manager-ha/blob/main/docs/groups.md).

## Correct a light or switch that you replaced or added again

A device that you remove and add again can get a new entity ID. A new device always has one. Groups, automations, scenes and dashboards still use the old ID, and then they have no effect.

Group Manager finds these devices and proposes what is in their place now:

- **You added the same device again:** give it the old ID. Everything that uses this ID works again.
- **You have a new device:** Group Manager changes each place to the new ID. The sensors of a plug change with it.

<img src="https://raw.githubusercontent.com/tuct/group-manager-ha/main/images/loop-again.webp" width="830" alt="An animation with example data. A group shows that one member is not found. The page Lights and switches shows a plug that is gone, and the same plug with a new ID. The user gives it the old ID. The group, the scene, the automation and the dashboard then find the plug again">

You can also swap two devices, or remove the ones that are gone. Refer to [Lights and switches](https://github.com/tuct/group-manager-ha/blob/main/docs/lights-and-switches.md).

## Combine Zigbee, Matter and the others in one group

Add a Matter light, a Wi-Fi light or a smart plug to a Zigbee group. The Zigbee group stays in the new group, and still needs only one command. The other lights follow, also when a remote controls the Zigbee group directly.

<img src="https://raw.githubusercontent.com/tuct/group-manager-ha/main/images/loop-combine.webp" width="830" alt="An animation with example data. The user adds a Matter lamp and a Tasmota plug to a Zigbee group. A preview lists the automations and the dashboard that change. Then the new group shows on the start page, with all five members">

This is a hybrid group. Refer to [Hybrid groups](https://github.com/tuct/group-manager-ha/blob/main/docs/hybrid-groups.md).

## Find the groups that are missing

Group Manager finds lights that automations, remotes or screens control without a group, and suggests one. You select where the new group is used.

<img src="https://raw.githubusercontent.com/tuct/group-manager-ha/main/images/loop-suggested.webp" width="830" alt="An animation with example data. A card suggests a group for three patio lights that two automations switch together. The user creates the group, and the two automations then use it">

Refer to [Suggested groups](https://github.com/tuct/group-manager-ha/blob/main/docs/suggestions.md).

## Use groups and scenes together

A group and a scene do different jobs:

| | Group | Scene |
|---|---|---|
| What it tells | Which lights belong together | How each light looks |
| What you do with it | Turn on, turn off, dim, and change the color of all lights together | Activate one saved look |
| Example | **Couch**: all couch lights | **Movie**: the couch lights at 30%, the corner lamp blue |

<img src="https://raw.githubusercontent.com/tuct/group-manager-ha/main/images/groups-and-scenes.webp" width="830" alt="An animation. One press on a remote turns on the group Couch, and a hold dims all its lights together. Two presses activate the scene Movie: the couch lights get 30% warm white, the shelf lamp gets blue, and the plug turns off. After that, the group still dims its lights. Then a new lamp replaces an old one in the group. The scene does not change, and the new lamp gets the same look">

You can use the two for the same lights. For example, one button toggles the group **Couch**, and a different button activates the scene **Movie**. A scene can also contain a group.

Problems start when they overlap in the wrong way, or when you replace a light. Home Assistant does not tell you. Group Manager finds these problems and helps you to correct them:

| Problem | What happens | What Group Manager does |
|---|---|---|
| A scene sets a group, and also a light of that group | The light gets two settings at the same time. The result can be different each time | Lets you select which setting stays |
| A scene sets only the Zigbee part of a hybrid group | The other lights of the group do not change | Suggests the full group for the scene |
| A scene contains a light that does not exist any more | The scene sets only the other lights | Puts the new light in its place, with the same setting |

<img src="https://raw.githubusercontent.com/tuct/group-manager-ha/main/images/scene-overlap.png" width="830" alt="The page of the scene Movie with example data. A warning tells that the group Couch contains Corner lamp, and that the scene sets both. A second message suggests the group Living room, because the scene sets only a part of it. Below them, Couch has 30% warm white and Corner lamp has 30% blue">

Select a scene on the start page to see what activates it, and what it sets:

<img src="https://raw.githubusercontent.com/tuct/group-manager-ha/main/images/start-page-selected.png" width="830" alt="The start page with example data. The scene Movie is selected. Lines go from an automation, a touch screen and a dashboard to the scene, and from the scene to a group, a lamp and a plug. Related items that are not connected to the scene are dimmed">

The page of each scene also shows what activates it. Group Manager can change the scenes that you made in the scene editor of Home Assistant. It only shows the others, for example from Philips Hue. Refer to [Scenes](https://github.com/tuct/group-manager-ha/blob/main/docs/scenes.md).

## Check each change first

Group Manager shows a preview before each change in Home Assistant. Nothing changes until you confirm. After most changes, you can select **Undo**. Refer to [Check a change before it happens](https://github.com/tuct/group-manager-ha/blob/main/docs/preview.md).

## More functions

- **Make groups faster.** Group Manager shows how many commands a group needs, and which groups can need fewer. Refer to [The kinds of groups](https://github.com/tuct/group-manager-ha/blob/main/docs/groups.md#the-kinds-of-groups).
- **Use readable IDs.** Group Manager can change internal IDs in automations to entity IDs, for example `light.shelf`. Refer to [Readable IDs](https://github.com/tuct/group-manager-ha/blob/main/docs/lights-and-switches.md#readable-ids).
- **Change remotes and screens only one time.** For IKEA BILRESA and Tessera, Group Manager shows what to change, and checks the result. Refer to [Change a remote or a screen only one time](https://github.com/tuct/group-manager-ha/blob/main/docs/controls.md#change-a-remote-or-a-screen-only-one-time).
- **Set areas** for many items at the same time. Refer to [Set areas](https://github.com/tuct/group-manager-ha/blob/main/docs/areas.md).
- **Show a switch as a light**, and use the light in all places. Refer to [Show a switch as a light](https://github.com/tuct/group-manager-ha/blob/main/docs/show-as-light.md).

## What it reads

- **Groups**: Group helpers, YAML groups, deCONZ, ZHA, Zigbee2MQTT, Philips Hue, and the Matter Binding Helper.
- **Controls**: automations, scripts, IKEA BILRESA, deCONZ, ZHA, Zigbee2MQTT, Philips Hue and Z-Wave.
- **Uses**: dashboards, Tessera screens and scenes.

[Integrations](https://github.com/tuct/group-manager-ha/blob/main/docs/integrations.md) shows the details and the limits.

Each night, a check runs with the newest Home Assistant and its beta. Refer to [Compatibility](https://tuct.github.io/group-manager-ha/docs/compatibility/).

## Requirements

- Home Assistant 2026.10 or newer.
- For Zigbee2MQTT groups: the MQTT integration.
- For Matter groups: the [Matter Binding Helper](https://github.com/cedricziel/ha-matter-binding-helper).

<!-- ha-marketplace:exclude-start -->

## Installation

[![Open your Home Assistant instance and open a repository in the Marketplace.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=tuct&repository=group-manager-ha&category=integration)

The button opens Group Manager in the Marketplace of your Home Assistant. On Home Assistant 2026.10, it opens HACS.

To install Group Manager without the button, use the steps for your version.

**Home Assistant 2026.11 or newer**

1. Go to *Settings > Marketplace*.
2. Select **Add from link**.
3. In **GitHub link**, enter `https://github.com/tuct/group-manager-ha`.
4. Select **Add**.
5. Install **Group Manager**.
6. Restart Home Assistant.

**Home Assistant 2026.10 with HACS**

1. In HACS, open the menu and select **Custom repositories**.
2. Add `https://github.com/tuct/group-manager-ha` with the type **Integration**.
3. Search for **Group Manager** and install it.
4. Restart Home Assistant.

<!-- ha-marketplace:exclude-end -->

## Set up Group Manager

1. Go to *Settings > Devices & services > Add integration*.
2. Select **Group Manager**.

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

- [Documentation site](https://tuct.github.io/group-manager-ha/), with a search
- [All pages on GitHub](https://github.com/tuct/group-manager-ha/blob/main/docs/README.md)
- [Development](https://github.com/tuct/group-manager-ha/blob/main/docs/development.md)
- [Version history](https://github.com/tuct/group-manager-ha/blob/main/docs/history.md)

## Questions and feedback

- Ask questions and give feedback in the [Home Assistant Community](https://community.home-assistant.io/t/group-manager-see-what-controls-your-lights-and-replace-one-without-breaking-things/1042117).
- To report a problem, [open an issue](https://github.com/tuct/group-manager-ha/issues).

## License

MIT. Refer to [LICENSE](./LICENSE).
