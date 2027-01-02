# The start page

[All documentation](README.md)

The start page has one block for each area. The blocks are below each other. Areas with many connections between them are adjacent. Areas without a connection to another area are after them, and items without an area are in the last block. Each block has these lists:

- **Remotes and automations**: the remotes, automations and scripts that control lights and switches. **Dashboards and screens** can be below them.
- **Groups**: each group, with its kind, the number of its lights and the number of its controls. Suggested groups are here too.
- **Scenes**: the scenes, below the groups. Refer to [Scenes](scenes.md).
- **Lights and switches**: each light and switch. The page of the item shows its groups and its controls.

Icons at the left show how an item is connected, for example with Zigbee, or with Matter over Thread. For lights and switches, they are adjacent to the icon of the item. Remotes and groups show them in place of an icon. Matter over Thread has the Thread icon. Matter over Wi-Fi or Ethernet has the Matter icon. Point to an icon to see its name.

The cards of remotes, automations, lights and switches show only the name, the icons and the hints. Lines connect the items, also between areas. For example, a remote in the kitchen can also control lights in the living room. The legend at the bottom of the window explains the lines.

- A thin line: Home Assistant sends the commands.
- A thick line: the devices do it. This also works without Home Assistant.
- A dashed line: these lights follow a different light. Refer to [Add lights to a group](hybrid-groups.md#add-lights-to-a-group).
- A red line: a direct connection, without a group. If a suggested group can replace the connection, the line goes through the card of that group. This card has a dashed border. If you dismiss the suggestion, the line is gray.

Groups that no remote, automation or script controls are at the end of their area, with the mark **No remote or automation**. A crossed-out icon shows a remote, light or switch that is not available. Items that are not available are at the end of their list.

The mark **1 member not found** shows a group with a light or switch that Home Assistant does not have any more. Open the group, select **Edit group**, and select **Save**. This removes the member. If you added the device again, it has a new entity ID. Then replace the old one in all places. Refer to [Replace a light or switch](lights-and-switches.md#replace-a-light-or-switch).

These buttons are at the top right, adjacent to the search field. On a phone, they are below the search field.

- **Lights and switches** opens the page with all lights and switches. The number shows how many of them need attention. Refer to [Lights and switches](lights-and-switches.md).
- **Set areas** opens the page that sets the area of many items. The number shows how many used items have no area. Refer to [Set areas](areas.md).

The mark **Direct** with a remote icon shows a light or switch that a remote controls directly, or through an automation. We recommend a group between a remote and its lights. To replace, add or remove a light later, you change only the group. The remote and the automations stay the same. Group Manager suggests a group for each of these lights and switches. Refer to [Create a group from a suggestion](suggestions.md#create-a-group-from-a-suggestion).

The mark **Direct** with a robot icon shows a light or switch that an automation controls directly. A group is optional here, but it can make later changes easier. The mark does not show for scripts, and for automations that are off or not available.

Some automations select their lights with a template. Group Manager can put the group in a template that only selects a light. The preview shows this change, and you can clear it. Group Manager does not change a template that also reads states or compares lights. Put the entity ID of the group in these templates yourself. They are below **Change these yourself**.

The mark **Needs repair** shows a scene with a problem. For example, a light does not exist any more, or the scene sets a lamp two times. Refer to [Repair a scene](scenes.md#repair-a-scene).

The mark **Hybrid group recommended** on a scene shows that it sets only a part of a hybrid group. Refer to [When a group and a scene overlap](scenes.md#when-a-group-and-a-scene-overlap).

The mark **Can be a light** shows a switch that you can show as a light.

A dashboard icon or a screen icon on a card shows that the item is on a dashboard or on a Tessera touch screen. Point to the icon to see the names. The page of the item also shows them.

The blocks show only the lights and switches that are in a group or a scene, or have a control. If dashboards or screens show, their available lights and switches show too. To see the others, select **Show … others** at the end of an area. They show in these lists: **Lights**, **Switches**, **From remotes** and **Unavailable**. **From remotes** has the switches and lights that are a part of a remote. The search field also finds the others.

A small window and a phone show the blocks without lines.

## Show or hide types

The buttons adjacent to **Show** have these types: **Remotes**, **Automations**, **Dashboards**, **Screens** and **Scenes**. **Automations** also includes scripts and the rules of deCONZ. From the start, the page shows remotes, automations and scenes.

1. Select a type to show it.
2. Select the type again to hide it.

Your browser keeps this choice. The numbers on the cards do not change, because hidden items still control their lights. A suggested group does not show when all its remotes and automations are hidden.

**Dashboards** shows the views of your dashboards. A view has one card in each area where it is used, with the name of its dashboard. This card shows only the lights and groups of that area. To open the view, select the card, and select **Open view**.

**Screens** are Tessera touch screens. A screen has one card, in the area of its device. It can also control lights in other areas. To change its tiles, select the card, and select **Open screen editor**.

## See what is connected

1. Select an item on the start page. Group Manager highlights all connected items.
2. Optional: select a different view. Your browser keeps this choice.
3. Select **Open details** to see the page of the item.
4. Select **Back** to go to the page before.
5. Select **Clear selection** to go back to the full lists.

<img src="../images/start-page-selected.png" width="720" alt="The start page with example data. The scene Movie is selected. Lines go from an automation, a touch screen and a dashboard to the scene, and from the scene to a group, a lamp and a plug. Related items that are not connected to the scene are dimmed">

These are the views:

| View | What it shows |
|---|---|
| **Highlight** | All items. The connected items are highlighted |
| **Related** | The connected items, highlighted, and the items that share a connection with them. All other items are hidden |
| **Only connected** | Only the connected items |

For example, select a light. **Only connected** shows its groups and its remotes. **Related** also shows the other groups and lights of these remotes.

The bar at the top shows the entity ID, the area, the type and the connection of the item. For a group with other groups in it, the bar also shows these groups. The bar has these links:

- The entity ID opens the entity in Home Assistant.
- The area opens the dialog that changes it.
- The name of a group opens the page of that group.

The back button of the browser, the mouse or the phone goes back one step. A step is, for example, a selection or an opened page.

On a phone, Group Manager shows only the connected items, and the type of each connection.

The search field finds names, areas, kinds, sources and connections. Examples are "Kitchen", "native" and "Zigbee".

## The page of an item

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
