# Lights and switches: replace, swap and remove

[All documentation](README.md)

A new lamp or plug has a new entity ID. Groups, automations, scenes and dashboards continue to use the old ID, and then they have no effect. This page finds these lights and switches, and puts the new ones in their place.

Select **Lights and switches** on the start page. The number on the button shows how many need attention.

![The page Lights and switches with lamps that are gone, with a proposal for a replacement](../images/lights-and-switches.png)

## What the page shows

- **Gone, but still used**: Home Assistant does not have this entity any more, but something uses it.
- **Not provided any more**: Home Assistant still has the entity, but its integration does not.
- **Disabled, but still used**: the entity is disabled in Home Assistant, but something uses it.
- **Unavailable for a longer time**: the device is out of reach for 7 days or more.
- **Unavailable**: the device is out of reach now.
- **Available**: all other lights and switches. Select **All** to see them.

Select **Used in …** to see the places that use the light or switch. The list does not include the settings of other integrations, for example HomeKit Bridge. Refer to [Helpers and other integrations](integrations.md#helpers-and-other-integrations).

If you removed an IKEA BILRESA remote from Matter, its settings can still be there. The list then shows **This remote does not exist any more**. Open the integration from the list, and delete the settings of this remote.

Settings of a device, for example its child lock, show only if something uses them. To see all, select **Also show settings of devices**.

Select **Ignore** to hide a light or switch from **Needs attention**. It stays in the list **All**.

### Is it still here?

Group Manager asks this question after 7 days. Some devices are only unplugged, for example the lights of a Christmas tree. Select **Still here** for these devices. Group Manager then does not ask again until the device was available in between.

## Replace a light or switch

1. Select **Replace**. If the page shows **Probably now** with the correct one, select **Use this** and go to step 3.
2. Select the light or switch that is in its place now. Possible matches are first, with the reason.
3. Select how to replace it. Refer to the table below.
4. Select what the new one takes over from the old one: the area, the name, and the labels, icon and aliases.
5. If the page shows **Other entities of the device**, select what replaces each one. Refer to [Sensors and other entities](#sensors-and-other-entities).
6. Read the list **What changes**. Select **Show changes** to see the lines before and after the change.
7. Optional: with **Change each place**, clear the check box of each place that must stay as it is.
8. Select **Replace**.
9. Do the steps in the list **Change these yourself**. For example, only deCONZ can change the members of a deCONZ group.
10. If the list has an IKEA BILRESA remote or a Tessera screen, select **Verify** after you change it.

Select a group on the remote or the screen, not the new light. You then do not change it again when you replace the next light. Refer to [Change a remote or a screen only one time](controls.md#change-a-remote-or-a-screen-only-one-time).

| How | What happens | When to use it |
|---|---|---|
| **Change each place** | Groups, automations, scripts, scenes and dashboards get the new ID. You change remotes and Tessera screens yourself. | You have a new device. |
| **Give it the old ID** | The new one gets the entity ID of the old one. Everything that uses this ID works again, also YAML files. | You connected the same device again. |

Group Manager compares the hardware addresses of the two devices. If they are the same, it selects **Give it the old ID**. The devices of some integrations have no address, for example some Matter devices. The page then tells you that it does not know.

You can give the old ID only if the old light or switch is gone or not available. A light and a switch cannot have the same ID.

If the old one is a light and the new one is a switch, show the switch as a light first. The page has a button for this. Refer to [Show a switch as a light](show-as-light.md).

<img src="../images/loop-again.webp" width="720" alt="An animation with example data. A group shows that one member is not found. The page Lights and switches shows a plug that is gone, and the same plug with a new ID. The user gives it the old ID. The group, the scene, the automation and the dashboard then find the plug again">

### Sensors and other entities

A plug often has more entities than its switch, for example a power sensor and an energy sensor. If a dashboard, an automation or a different place uses them, the page shows them below **Other entities of the device**.

Group Manager proposes the entity of the new device that has the same function. It is not necessary that the two devices are the same model. You can select a different entity, or **Leave it as it is**. The preview and **Undo** include these entities.

If you use **Give it the old ID**, these entities also get their old IDs.

Group Manager does not change the energy dashboard. It shows the energy dashboard below **Change these yourself**.

If you replaced a light or switch before, the list can show **Replaced, but not complete**. Something then still uses a sensor of the old device. Select **Replace** to correct it, or **Ignore**.

Group Manager does this only for devices with a light or a switch that you replace. It does not look for other sensors that are gone.

## Swap two lights or switches

Two identical plugs can have the ID of each other, for example after you connected them again.

1. Open the page of one of the two.
2. Select **Swap IDs**.
3. Select the other one.
4. Use the toggles to find out which one is which.
5. Select **Swap**.

The two get the entity ID, name, area, labels and icon of each other. Group Manager also swaps their other entities, for example the power sensors. If Home Assistant shows the plugs as lights, Group Manager also swaps the lights. Groups, automations and dashboards stay the same.

## Remove what is gone

1. Select **Remove**. To remove more than one, select their check boxes first.
2. Read the list **What changes**. Group Manager removes the light or switch from groups and scenes.
3. Select **Remove**.
4. Open the places in the list **Change these yourself**. Group Manager does not remove steps from automations, scripts and dashboards.

If the integration does not provide the entity any more, Group Manager also deletes it from Home Assistant. You cannot undo a deletion. If the integration still provides the entity, delete the device in Home Assistant.

## Readable IDs

The automation editor of Home Assistant can write internal IDs, for example `84323453af23c1d2e3f4a5b6c7d8e9f0`. An internal ID belongs to one device. When you replace the device, the automation stops working.

If Group Manager finds internal IDs of entities or devices, the page shows a message. Select **Show changes** to see the places, and then **Use readable IDs**. The automations work as before, but they contain entity IDs, for example `light.shelf`.

A template can select a device, for example for each button of a remote. Group Manager then writes `device_id('light.shelf')` in the template. Home Assistant finds the same device with it.

The list also contains automations that are off, with the text **This automation is off**. They stay off after the change.

These internal IDs stay:

- IDs of devices that do not exist any more.
- IDs of devices with more than one light or switch.
- IDs of devices in triggers, for example the button of a remote.

Each time Group Manager replaces something, it writes the entity ID.

## Undo

Select **Undo** in the message, or later in the list **Last changes**. Group Manager shows what happens before it changes something. It does not change an automation, script, scene or dashboard that you edited in between. If you changed a remote or a Tessera screen yourself, change it back yourself. The message names it.
