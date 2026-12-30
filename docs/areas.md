# Set areas

[All documentation](README.md)

Remotes, automations, scripts, groups, lights, switches and Tessera screens can each have an area. The start page shows the items of each area together.

Group Manager suggests an area for each item that has none. The suggestion comes from the items that are connected to it:

- A remote or an automation: the lights and groups that it controls.
- A screen: the area with the same name, or the lights and groups that it controls.
- A light or a switch: its groups, and the remotes and automations that control it.
- A group: its members, and what controls it.

## Set the area of one item

1. Select the item.
2. Select **Set area** or **Change area**.
3. Select a suggested area or an area from the list. The dialog shows what moves.
4. Select **Set area**.

If the device has more entities, the dialog has the buttons **Device** and **Entity**. **Device** is the default. It moves the full device with all its entities. An entity with its own area stays there. **Entity** moves only this light or switch. The page of an item without an area also has a button for each suggestion.

## Set the suggested areas of many items

1. Select **Set areas** on the start page.
2. Check the suggestions. Group Manager selects the ones that are certain.
3. If the area in a line is not correct, change it.
4. Select **Set areas of … items**. A preview opens.
5. Confirm the preview.

To use one area for all selected suggestions, select the area adjacent to the button before step 4.

## Set the areas of the other items

1. Optional: select **Show … items with an area**, if you also want to move these items.
2. Select the items.
3. Select an area.
4. Select **Set area**. A preview opens.
5. Confirm the preview.

To go back, select **Undo** in the message.

An action for a complete area also controls the lights and switches that you put in that area. Sensors and other parts of a device move with the device.

Rules in deCONZ, and groups and automations without a unique ID, cannot have an area.
