# Groups

[All documentation](README.md)

## The kinds of groups

A group switches its members in one of three ways:

| Kind | How it switches | Commands |
|---|---|---|
| **Native** | The devices know the group. All members switch at once. | One |
| **Hybrid** | A software group contains a native group. | One for each native group, and one for each other member |
| **Software** | Home Assistant sends a command to each member. The members can switch unevenly. | One for each member |

Group Manager shows the kind and the number of commands of each group.

## Create a group

1. Select **Create group**.
2. Type a name.
3. Select **Light group** or **Switch group**.
4. Select the members. The search field helps you to find them. A light group can also contain switches, for example smart plugs.
5. Make sure that the **Area** is correct. If necessary, select a different area.
6. Optional: select **Hide the members** or **On only when all members are on**.
7. Select **Create**.
8. Read the preview.
9. Select **Create group**.

<img src="../images/edit-group.png" width="720" alt="The Edit form of a group with example data. The name, the number of commands and the options are on the left. The member list with search and check boxes is on the right">

The form shows the number of commands while you select the members. A native group counts as one member.

Group Manager selects the area for you. It is the area of most members. If that is not clear, Group Manager uses the area of the remotes and automations that control the members.

A switch in a light group stays a switch. It turns on and off with the lights. Nothing that uses the switch changes.

If you select all lights of a native group and other lights, Group Manager uses the native group in place of its lights. To prevent this, select **Keep the lights separate**.

A new light group is a Group Manager group. Refer to [Use a Group Manager group](#use-a-group-manager-group). A new switch group is a normal Group helper. It is the same helper as the one from *Settings > Helpers*.

The entity ID of a new group starts with `light.group_` or `switch.group_`, for example `light.group_kitchen`. The name of the group does not change. To use a different entity ID, change it in the settings of the entity before you use the group. Groups that exist keep their entity ID.

## Use a Group Manager group

A Group Manager group is a normal light in Home Assistant. You can use it on dashboards, in automations, in scenes and with voice assistants. For the difference between a group and a scene, refer to [Group or scene?](scenes.md#group-or-scene).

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

## Change or delete a group

1. Select the group on the start page.
2. Select **Open details**.
3. Select **Edit group** or **Delete**. These buttons are on Group Manager groups and Group helpers only.

To rename a group, change its **Name** in the form. The entity ID stays the same, so everything that uses the group continues to work.

For a native group, select **Edit in …**. This opens the page where you change that group.

If you delete a hybrid group with one native group in it, a preview opens first:

1. Select the automations and dashboards that use the native group again.
2. Optional: select the automations to turn on again. These are automations that are off, and that make the other lights follow the native group.
3. Read the text adjacent to the buttons.
4. If the list **Change these yourself** shows a remote or a Tessera screen, change it back to the native group. Then select **Verify**.
5. Select **Delete group**.

Group Manager changes the selected items first, and then deletes the group. If a change fails, the group stays.

## Make a group faster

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
