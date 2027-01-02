# Suggested groups

[All documentation](README.md)

## Create a group from a suggestion

Group Manager suggests a group in these conditions:

- Automations and scripts switch two or more lights or switches together.
- A remote or an automation controls a light or switch directly, without a group. The group can have only one member. You can add more members later.
- Two or more lights of one area have separate tiles on one page of a Tessera screen. Refer to [Suggestions from screens](#suggestions-from-screens).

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

## Suggestions from screens

Group Manager looks at the tiles of each page of a Tessera screen. It suggests a group for the lights of one area.

There is no suggestion in these conditions:

- A group or a different suggestion contains all these lights already.
- The tiles are for switches. Plugs that are adjacent on a screen are often for different devices.
- The lights have no area.

A group can have some of these lights already. If it has two or more, and they are at least half of the group, you have two choices:

- **Add to** and the name of the group: adds the other lights to this group. For a native group, this makes a hybrid group.
- **Create new group**: makes a separate group with only the lights of the suggestion.

After you create the group, change the tiles in Tessera. You can replace one tile and keep the others, or replace all of them. Refer to [Change a remote or a screen only one time](controls.md#change-a-remote-or-a-screen-only-one-time).

## Select where a group is used

After you create a group, a preview opens if other places use its lights. To open the preview later, select **Change where it is used** on the page of the group.

1. Read the list. Nothing changes yet.
2. Select each place that uses the group. What you do not select stays as it is.
3. Select **Show changes** to see the lines before and after the change.
4. Select **Use group**.

You can select these places:

- Automations and scripts. Group Manager selects the ones that already control all lights of the group.
- Cards on dashboards that are not in YAML. If a view then has two such cards for the group, only one stays. Group Manager does not select cards from the start.

If a place controls only some of the lights, it then controls all lights of the group. The preview names the other lights.

Change the places below **Change these yourself** yourself. Examples are blueprints, YAML files, Tessera screens, and IKEA BILRESA remotes. Automations are also there if their actions are different or have another action between them.

Some remotes control a light or a native group directly, for example from Zigbee to Zigbee. They are below **Works without a change**. Keep this connection, because it also works without Home Assistant.

For IKEA BILRESA and Tessera, the list shows each step and a link. After you make the changes, select **Verify**. You do this only one time, because the group stays when you replace a light. Refer to [Change a remote or a screen only one time](controls.md#change-a-remote-or-a-screen-only-one-time).

Scenes, triggers and conditions stay as they are, because they are about one light.

To go back immediately, select **Undo**. To go back later, open the preview and select **Change back** on a place. This is not possible if you changed the place in the meantime.

Home Assistant removes comments from its YAML files when it saves a change.
