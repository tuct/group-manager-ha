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

| Kind | How it switches | Commands |
|---|---|---|
| **Native** | The devices know the group. All members switch at once. | One |
| **Hybrid** | A software group contains a native group. | One for each native group, and one for each other member |
| **Software** | Home Assistant sends a command to each member. The members can switch unevenly. | One for each member |

Group Manager shows all groups together, with the kind and the number of commands. It also shows which groups can need fewer commands.

## What it shows

| Source | What Group Manager reads | Edit |
|---|---|---|
| Group Manager groups (light) | Its own groups. They can contain lights, native groups and switches | On the page |
| Group helpers (light, switch) | The config entries of the `group` integration | On the page |
| YAML groups (`platform: group`) | The `entity_id` attribute of the group entity | In `configuration.yaml` |
| deCONZ | The groups of the deCONZ gateway, but not the internal group `Phoscon_All_Off` | In deCONZ (Phoscon) |
| ZHA | The ZHA groups | On the ZHA *Groups* page |
| Zigbee2MQTT | The topic `zigbee2mqtt/bridge/groups` | In the Zigbee2MQTT frontend |
| Philips Hue | The rooms and zones of the Hue bridge, but not of the first, square bridge | In the Hue app |
| Matter | The group entities of the [Matter Binding Helper](https://github.com/cedricziel/ha-matter-binding-helper) | In the Matter Binding Helper |

The start page has one block for each area. The blocks are below each other. Areas with many connections between them are adjacent. Areas without a connection to another area are after them, and items without an area are in the last block. Each block has three lists:

- **Remotes and automations**: the remotes, automations and scripts that control lights and switches.
- **Groups**: each group, with its kind, the number of its lights and the number of its controls.
- **Lights and switches**: each light and switch. The page of the item shows its groups and its controls.

Icons at the left show how an item is connected, for example with Zigbee, or with Matter over Thread. For lights and switches, they are adjacent to the icon of the item. Remotes and groups show them in place of an icon. Matter over Thread has the Thread icon. Matter over Wi-Fi or Ethernet has the Matter icon. Point to an icon to see its name.

The cards of remotes, automations, lights and switches show only the name, the icons and the hints. Lines connect the items, also between areas. For example, a remote in the kitchen can also control lights in the living room.

- A thin line: Home Assistant sends the commands.
- A thick line: the devices do it. This also works without Home Assistant.
- A dashed line: these lights follow a different light. Refer to [Add lights to a group](#add-lights-to-a-group).
- A red line: a direct connection, without a group. If a suggested group can replace the connection, the line goes through the card of that group. This card has a dashed border. If you dismiss the suggestion, the line is gray.

Groups that no remote, automation or script controls are at the end of their area, with the mark **No remote or automation**. A crossed-out icon shows a remote, light or switch that is not available. Items that are not available are at the end of their list.

The mark **1 member not found** shows a group with a light or switch that Home Assistant does not have any more. Open the group, select **Edit group**, and select **Save**. This removes the member. If you added the device again, it has a new entity ID. Then select its new light or switch before you save.

The mark **Direct** with a remote icon shows a light or switch that a remote controls directly, or through an automation. We recommend a group between a remote and its lights. To replace, add or remove a light later, you change only the group. The remote and the automations stay the same. Group Manager suggests a group for each of these lights and switches. Refer to [Create a group from a suggestion](#create-a-group-from-a-suggestion).

The mark **Direct** with a robot icon shows a light or switch that an automation controls directly. A group is optional here, but it can make later changes easier. The mark does not show for scripts, and for automations that are off or not available.

Some automations select their lights with a template. Group Manager can put the group in a template that only selects a light. The preview shows this change, and you can clear it. Group Manager does not change a template that also reads states or compares lights. Put the entity ID of the group in these templates yourself. They are below **Change these yourself**.

The mark **Can be a light** shows a switch that you can show as a light.

A dashboard icon or a screen icon on a card shows that the item is on a dashboard or on a Tessera touch screen. Point to the icon to see the names. The page of the item also shows them.

The blocks show only the lights and switches that are in a group or have a control. To see the others, select **Show … others** at the end of an area. They show in these lists: **Lights**, **Switches**, **From remotes** and **Unavailable**. **From remotes** has the switches and lights that are a part of a remote. The search field also finds the others.

A small window and a phone show the blocks without lines.

Each item has a page with its details. The page of a group shows:

- The name, the state and a toggle.
- The kind and the number of commands, for example **Software · 4 commands**.
- The source and the protocols of the members.
- The members, with their state and protocol.
- **Controlled by**: the automations, scripts and remotes that control the group. For a remote, it shows what each button does.
- **Also on**: the dashboards and Tessera screens with this group, and the view or page.
- **Keep the lights together**, for a group with a part that a remote can control directly.
- **Can be hybrid** or **Can be native**, when the group can need fewer commands.

The page also suggests new groups for lights and switches that your automations switch together.

<img src="https://raw.githubusercontent.com/tuct/group-manager-ha/main/images/edit-group.png?v=0.1.0-2" width="720" alt="The Edit form of a group with example data. The name, the number of commands and the options are on the left. The member list with search and check boxes is on the right">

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

### See what is connected

1. Select an item on the start page. Group Manager highlights all connected items.
2. Optional: select **Only connected** to hide all other items. Your browser keeps this choice.
3. Select **Open details** to see the page of the item.
4. Select **Back** to go to the page before.
5. Select **Clear selection** to go back to the full lists.

To show all items again after step 2, select **Highlight**.

The bar at the top shows the entity ID, the area, the type and the connection of the item. For a group with other groups in it, the bar also shows these groups. The bar has these links:

- The entity ID opens the entity in Home Assistant.
- The area opens the dialog that changes it.
- The name of a group opens the page of that group.

The back button of the browser, the mouse or the phone goes back one step. A step is, for example, a selection or an opened page.

On a phone, Group Manager shows only the connected items, and the type of each connection.

The search field finds names, areas, kinds, sources and connections. Examples are "Kitchen", "native" and "Zigbee".

### Check a change before it happens

Group Manager shows a preview before each change in Home Assistant. Nothing changes until you confirm.

1. Read the overview. It has one line for each type of change, for example a group, automations or areas.
2. Select a line to see its details. Examples are the members that you add and remove, and the lines of an automation before and after.
3. Select the button with the name of the action.

To change nothing, select **Cancel**.

If something changes while the preview is open, Group Manager shows the new preview first.

After most changes, a message has the button **Undo**. **Undo** also shows what goes back. You cannot undo the deletion of a group. Thus the preview shows what stops working.

These actions have no preview: the toggle of a light or a group, and lights that follow because of **Keep the lights together**.

### Create a group

1. Select **Create group**.
2. Type a name.
3. Select **Light group** or **Switch group**.
4. Select the members. The search field helps you to find them. A light group can also contain switches, for example smart plugs.
5. Optional: select **Hide the members** or **On only when all members are on**.
6. Select **Create**.
7. Read the preview.
8. Select **Create group**.

The form shows the number of commands while you select the members. A native group counts as one member.

A switch in a light group stays a switch. It turns on and off with the lights. Nothing that uses the switch changes.

If you select all lights of a native group and other lights, Group Manager uses the native group in place of its lights. To prevent this, select **Keep the lights separate**.

A new light group is a Group Manager group. Refer to [Use a Group Manager group](#use-a-group-manager-group). A new switch group is a normal Group helper. It is the same helper as the one from *Settings > Helpers*.

The entity ID of a new group starts with `light.group_` or `switch.group_`, for example `light.group_kitchen`. The name of the group does not change. To use a different entity ID, change it in the settings of the entity before you use the group. Groups that exist keep their entity ID.

### Use a Group Manager group

A Group Manager group is a normal light in Home Assistant. You can use it on dashboards, in automations, in scenes and with voice assistants.

It is different from a Group helper in these points:

- It can contain switches, for example smart plugs. You do not need to convert them.
- Its light shows each lamp and each plug, also the lamps of a native group in it.
- It sends one command to each native group in it, and one command to each other member. It sends all commands at the same time.
- If a native group is not available, it sends the commands to the lamps of that group.

**Caution:** Do not remove Group Manager while you use these groups. If you remove it, Home Assistant also deletes its groups. The lights, the switches and the native groups stay.

You can change a light Group helper to a Group Manager group:

1. Open the page of the group.
2. Below **This can be a Group Manager group**, select **Show preview**.
3. Read what changes and what stays the same.
4. Select **Change group**.

The entity ID, the name, the area and the icon stay the same. All automations, dashboards and remotes continue to work without a change. You can change one group at a time.

To go back, select **Undo**, or select **Change to a Home Assistant group** on the page of the group. This is not possible while the group contains a switch.

To keep the Group helper, select **Dismiss**. You can continue to use Group helpers.

If you add a switch to a light Group helper, Group Manager must change the group first. The preview tells you before this happens.

### Change or delete a group

1. Select the group on the start page.
2. Select **Open details**.
3. Select **Edit group** or **Delete**. These buttons are on Group Manager groups and Group helpers only.

For a native group, select **Edit in …**. This opens the page where you change that group.

If you delete a hybrid group with one native group in it, a preview opens first:

1. Select the automations, dashboards and remotes that use the native group again.
2. Optional: select the automations to turn on again. These are automations that are off, and that make the other lights follow the native group.
3. Read the text adjacent to the buttons.
4. Select **Delete group**.

Group Manager changes the selected items first, and then deletes the group. If a change fails, the group stays.

### Make a group faster

1. Find a group with the text **Can be faster**. You can also type "can be faster" in the search field.
2. Select the group.
3. Select **Open details**.
4. Read the hint.
5. If the hint shows a **Use …** button, select it. A preview opens.
6. Confirm the preview. The native group then replaces its members in your group.

If the hint tells you to create a native group, do these steps:

1. Create the native group in deCONZ, ZHA or Zigbee2MQTT.
2. Add the native group to your group.

To go back after you confirm the preview, select **Undo** in the message.

Group Manager gives a hint only in these conditions:

- The members are on the same Zigbee network.
- The native group contains no other devices.

There is no hint for these groups:

- Groups with only Matter members. Home Assistant has no native Matter groups yet.
- Groups of switches on deCONZ. deCONZ has groups for lights only.

### Add lights to a group

You can add lights with any connection to a group, also to a Zigbee group. For example, you can add a Matter light or a smart plug to a deCONZ group.

A native group can contain only lights of its own Zigbee network. For other lights, Group Manager makes a new group of its own, which is a hybrid group. It contains the native group and the other lights. The native group stays, and needs only one command.

The hybrid group is a normal light in Home Assistant. You can use it on dashboards, in automations, in scenes and with voice assistants.

1. Open the page of a native group.
2. Select **Add lights**.
3. Select the lights.
4. Select **Show preview**.
5. Read the preview. It shows each automation, dashboard and remote that changes.
6. Optional: change the name of the new group.
7. Optional: clear the uses that must stay as they are.
8. Select **Create group** or **Add to …**.

You can also start with a light or a switch. Select it on the start page, and use the button **Add to group** in the bar. This button is also on the page of the light. Then select the group, and continue with step 5.

A switch stays a switch in the group.

To go back, select **Undo**.

Group Manager also finds automations that make lights follow a group. For example, one automation turns on two plugs when the sofa group turns on, and a second automation turns them off. It suggests that you add these plugs to the group. The preview can turn off these automations, because the group replaces them. Group Manager does not delete them.

### Keep the lights of a hybrid group together

Some remotes control a Zigbee group or a light directly, without Home Assistant. Such a remote does not reach the other lights of a hybrid group.

With **Keep the lights together**, Group Manager switches the other lights too. They get the same state, brightness and color. Lights that cannot dim only turn on and off.

While this is on, the start page shows the hybrid group and its native group as one card. The card has the lines of the two groups. The page of the hybrid group shows the native part and the lights that follow it. Select the name of the native group to open its page.

| Remote | What it controls | Without Home Assistant |
|---|---|---|
| It works through Home Assistant, for example IKEA BILRESA | The hybrid group, with all lights | Does not work |
| It controls a native group directly | The native group. The other lights follow | The native group works |
| It controls one light directly, for example with a Matter binding | That light. The other lights follow | That light works |

1. Open the page of the group.
2. Turn on **Keep the lights together**.
3. Optional: select **Change leading lights**.
4. Optional: select what the remote controls directly.

Group Manager finds native groups, and lights that a Zigbee or Z-Wave remote controls directly. It does not find Matter bindings. Select these lights yourself.

These limits apply:

- This works only while Home Assistant and Group Manager operate. If you remove Group Manager, the other lights do not follow any more.
- The other lights do not follow scenes, because a scene sets each light.
- When only some lights of a native group are on, the other lights do not turn on.

### Create a group from a suggestion

Group Manager suggests a group in these two conditions:

- Automations and scripts switch two or more lights or switches together.
- A remote or an automation controls a light or switch directly, without a group. The group can have only one member. You can add more members later.

1. Find a card with the text **Suggested group**. It is below the groups of the area.
2. Select **Open details** on a suggestion. The page shows the members and what controls them.
3. Select **Create group**. The form contains the members, and a name if Group Manager finds one.
4. Select **Create**. A preview opens.
5. Confirm the preview. A second preview opens. It shows each place that uses the lights.
6. Select the places that use the group. Refer to [Select where a group is used](#select-where-a-group-is-used).
7. Select **Use group**.

If a group with the same members exists, the suggestion shows that group. Select **Show preview** to use it.

To ignore a suggestion, select the **X** on its card, or **Dismiss** on its page. To see it again, select **Show dismissed suggestions** below the groups.

A direct light or switch gets its own suggestion. If the same buttons of a remote control some lights in the same way, they get one suggestion together. Lights and switches that are in a different suggestion, or not available, get none.

Group Manager suggests a group for items that switch together only in these conditions:

- The actions are in the same sequence, with no delay, wait or condition between them.
- The actions have the same command and the same data, for example the same color.
- The lights have one brightness, or only some of them have a brightness. The page tells you, because a group gives the brightness to all its lights. Lights that cannot dim only turn on.
- The members are all lights or all switches.

If the same automations also control the other type, the suggestion tells you. Select **Create one group** to put all of them in one light group.

Group Manager ignores these actions:

- Actions that find their entities with a template.
- Actions for an area, a floor or a label.
- Scenes.

### Set areas

Remotes, automations, scripts, groups, lights and switches can each have an area. The start page shows the items of each area together.

Group Manager suggests an area for each item that has none. The suggestion comes from the items that are connected to it:

- A remote or an automation: the lights and groups that it controls.
- A light or a switch: its groups, and the remotes and automations that control it.
- A group: its members, and what controls it.

To set the area of one item:

1. Select the item.
2. Select **Set area** or **Change area**.
3. Select a suggested area or an area from the list. The dialog shows what moves.
4. Select **Set area**.

If the device has more entities, the dialog has the buttons **Device** and **Entity**. **Device** is the default. It moves the full device with all its entities. An entity with its own area stays there. **Entity** moves only this light or switch. The page of an item without an area also has a button for each suggestion.

To set the suggested areas of many items:

1. Select **Set areas** on the start page.
2. Check the suggestions. Group Manager selects the ones that are certain.
3. If the area in a line is not correct, change it.
4. Select **Set areas of … items**. A preview opens.
5. Confirm the preview.

To use one area for all selected suggestions, select the area adjacent to the button before step 4.

To set the areas of the other items:

1. Optional: select **Show … items with an area**, if you also want to move these items.
2. Select the items.
3. Select an area.
4. Select **Set area**. A preview opens.
5. Confirm the preview.

To go back, select **Undo** in the message.

An action for a complete area also controls the lights and switches that you put in that area. Sensors and other parts of a device move with the device.

Rules in deCONZ, and groups and automations without a unique ID, cannot have an area.

### Select where a group is used

After you create a group, a preview opens if other places use its lights. To open the preview later, select **Change where it is used** on the page of the group.

1. Read the list. Nothing changes yet.
2. Select each place that uses the group. What you do not select stays as it is.
3. Select **Show changes** to see the lines before and after the change.
4. Select **Use group**.

You can select these places:

- Automations and scripts. Group Manager selects the ones that already control all lights of the group.
- Cards on dashboards that are not in YAML. If a view then has two such cards for the group, only one stays.
- Bindings of the IKEA BILRESA integration.

If a place controls only some of the lights, it then controls all lights of the group. The preview names the other lights.

Change the places below **Change these yourself** yourself. Examples are blueprints, YAML files, Tessera screens, and remotes in deCONZ, Zigbee2MQTT and ZHA. Automations are also there if their actions are different or have another action between them.

Scenes, triggers and conditions stay as they are, because they are about one light.

To go back immediately, select **Undo**. To go back later, open the preview and select **Change back** on a place. This is not possible if you changed the place in the meantime.

Home Assistant removes comments from its YAML files when it saves a change.

### Show a switch as a light

A lamp on a smart plug is a switch in Home Assistant. Home Assistant can show the switch as a light. It then makes a new light entity and hides the switch.

This is not necessary for a Group Manager group, because it can contain switches. It is useful if you want to see the plug as a light, or use it in a light Group helper.

Group Manager does this for you. It also uses the new light in the places that use the switch.

1. Type "can be a light" in the search field to find these switches. They have the mark **Can be a light**.
2. Select a switch.
3. Select **Open details**.
4. Select **Show as light**. A page opens and shows each place that uses the switch. Nothing changes yet.
5. Optional: select **Show changes** to see the lines before and after the change.
6. If the switch is in a switch group, select if you want to convert the group. A light group with the same name then replaces it.
7. Read the list **Change these yourself**. These places continue to use the hidden switch, which continues to work.
8. Read the list **Will not control it any more**. These actions are for all switches in an area, a floor, a label or a device. They do not include the light.
9. Select **Show as light**.

Do not close the page before the change is complete. If you close it, select **Find uses of the switch** or **Show as switch** on the page of the light.

Group Manager can change these places:

- Automations, scripts and scenes that you can edit in Home Assistant.
- Dashboards that are not in YAML.
- Bindings of the IKEA BILRESA integration.

It does not change automations from blueprints, YAML files, Tessera screens or the settings of other integrations. If a template selects the entity, it changes only templates where the use of each ID is clear.

Home Assistant removes comments from `automations.yaml`, `scripts.yaml` and `scenes.yaml` when it saves a change. This is the same as in its editor.

To go back, select **Undo** in the message, or select **Show as switch** on the page of the light. The light stays until nothing uses it.

If a switch does not control a lamp, select **Dismiss** on its page.

On the start page, a light bulb with a plug is the icon of a switch that Home Assistant shows as a light. The small icon adjacent to it shows the connection of the switch, for example Zigbee, Matter or ESPHome.

### Find what controls a light

1. Select the light on the start page. Group Manager highlights the remotes, automations and groups that control it.
2. Select **Open details**.
3. Read **Controlled by**. It shows the automations, scripts and remotes that control the light itself.
4. Read **Together with …**. It shows the automations, scripts and remotes that control a group with this light in it.
5. Read **Also on**. It shows the dashboards and Tessera screens with this light, or with a group of this light.
6. Select a control to see its page.

To change the control, use the button on its page. For a remote in deCONZ, use Phoscon.

For a remote, each line shows one button and its actions. An example is "Button 1 · Press: turn on · Hold: brighten".

Group Manager reads the cards, badges and actions of your dashboards. It does not include these items:

- Dashboards that Home Assistant makes automatically, because they have no list of cards.
- Cards that only show data, for example graphs.
- Cards that find their entities with a template or an area.

Tessera screens need the Tessera Screen Manager app on the same Home Assistant. Group Manager reads the screens each time that you open the page. A crossed-out icon shows a screen that is not available.

### Find what a remote does

1. Select the remote on the start page.
2. Select **Open details**.
3. Read the list below each button. It shows the lights, groups and automations of the button.

**No use found** means that Group Manager did not find an action for this button. An automation can still use the button in a way that Group Manager cannot read.

These are the actions that Group Manager can show for a button:

| Remote | How you use the button | Actions |
|---|---|---|
| IKEA BILRESA | Turn, press, double press, triple press, hold | Toggle, turn on, turn off, brighten, dim, change color temperature, change color, next scene |
| deCONZ | Press, double press, triple press, hold | The same actions, and also previous scene and activate scene |
| Philips Hue | Turn, press, hold | Toggle, turn on, turn off, brighten, dim, next scene, activate scene |

Group Manager gets the button names of a deCONZ remote from the deCONZ integration. If the integration does not know the model, the names are "Button 1", "Button 2" and so on.

| Control | What Group Manager reads |
|---|---|
| Automations and scripts | The lights and switches in all actions, also through areas, floors and labels. Also the remote that starts them |
| IKEA BILRESA | The bindings of the [IKEA BILRESA integration](https://github.com/Vituhlos/ha-ikea-bilresa) |
| deCONZ | The rules of the gateway. Phoscon makes these rules for remotes and motion sensors |
| Zigbee2MQTT | The bindings of each device, from the topic `zigbee2mqtt/bridge/devices` |
| ZHA | The bindings of each remote that you ask |
| Philips Hue | The buttons and the dial of each remote that you set in the Hue app |
| Z-Wave | The associations of each device, for example of a remote or a wall switch |

Group Manager only shows the controls. It does not change them.

These texts can show with a control:

- **Can also control other lights**: the automation selects its targets when it runs. Group Manager shows all lights and switches that the template names.
- **Show 1 automation that is off**: an automation that is off controls nothing. It has no card and no line, and it does not count as a control. Turn it on to see it again.
- **Show 1 old remote**: these are remotes that you removed, but their settings are still there. You can delete the settings in the IKEA BILRESA integration or in deCONZ.
- **Works without Home Assistant**: the remote sends its commands directly to the lights, or the deCONZ gateway or the Hue bridge sends them.
- **Needs Home Assistant**: Home Assistant receives each press and sends the commands.

Group Manager does not find these controls:

- Bindings that you make in the deCONZ application.
- Matter bindings.
- Motion sensors, timers and other automations that you set in the Hue app.
- All remotes on the first, square Hue bridge.
- Automations in other applications, for example Node-RED.

### Read the bindings of a ZHA remote

ZHA does not know which lights a remote controls directly. Group Manager must ask the remote. A remote with a battery answers only when it is awake.

1. Go to **ZHA remotes** below the remotes and automations. It is there only if you use ZHA.
2. Select the remote.
3. Select **Read bindings**.
4. Press a button on the remote immediately.

Group Manager keeps the result and shows its date. Do these steps again after you change the bindings.

## Options

*Settings > Devices & services > Group Manager > Configure*:

- **Zigbee2MQTT base topic**: the base topic of Zigbee2MQTT. The default is `zigbee2mqtt`.

## Development

- Backend tests: `pytest` with [pytest-homeassistant-custom-component](https://github.com/MatthewFlamm/pytest-homeassistant-custom-component).
- Panel tests: `node --test tests/frontend_*.mjs`. No build step and no dependencies.
- Lint: `ruff check .` and `ruff format --check .`.
- Compatibility: `python compat/check.py`. It uses the real code of the installed Home Assistant and of the integrations. GitHub runs it each night, with the newest release and the newest beta.

To add an integration:

1. Write its file in `custom_components/group_manager/sources/`. Use `hue.py` as an example for groups, and `bilresa.py` for remotes.
2. Add the file to `MODULES` in `sources/registry.py`.
3. Run the tests. `test_integrations.py` shows the new text for `tests/integrations.json`.
4. Write a test with example data.
5. Add a check to `compat/check.py`.

The page gets the names and abilities of the integration from its file. No change of the page is necessary.

[Version history](docs/history.md)

## License

MIT. Refer to [LICENSE](./LICENSE).
