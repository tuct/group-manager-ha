# Hybrid groups

[All documentation](README.md)

## Add lights to a group

You can add lights with any connection to a group, also to a Zigbee group. For example, you can add a Matter light or a smart plug to a deCONZ group.

A native group can contain only lights of its own Zigbee network. For other lights, Group Manager makes a new group of its own, which is a hybrid group. It contains the native group and the other lights. The native group stays, and needs only one command.

The hybrid group is a normal light in Home Assistant. You can use it on dashboards, in automations, in scenes and with voice assistants.

1. Open the page of a native group.
2. Select **Add lights**.
3. Select the lights.
4. Select **Show preview**.
5. Read the preview. It shows each automation and dashboard that changes, and what you must change yourself.
6. Optional: change the name of the new group.
7. Optional: clear the uses that must stay as they are.
8. Optional: below **Cards of the added lights**, select the cards that must show the group.
9. Select **Create group** or **Add to …**.

You can also start with a light or a switch. Select it on the start page, and use the button **Add to group** in the bar. This button is also on the page of the light. Then select the group, and continue with step 5.

A switch stays a switch in the group.

The added lights can have their own cards on dashboards. These stay as they are if you do not select them. If a view then has two cards of the same type for the group, only one stays.

To go back, select **Undo**.

Group Manager also finds automations that make lights follow a group. For example, one automation turns on two plugs when the sofa group turns on, and a second automation turns them off. It suggests that you add these plugs to the group. The preview can turn off these automations, because the group replaces them. Group Manager does not delete them.

## Create a hybrid group for a native group

You can create a hybrid group that has only a native group in it. Your automations and dashboards then use the entity ID of the hybrid group. This ID does not change when you replace the lights, for example Zigbee lights with Matter lights.

Group Manager recommends this for each native group that Home Assistant uses. Examples are a native group in an automation, on a dashboard, on a touch screen, or with a Matter remote. The card of the group has the mark **Hybrid group recommended**. A suggestion can also add lights to the group. This makes a hybrid group too, so you can use one or the other. To remove the mark, select **Dismiss** on the page of the group. Remotes in the same Zigbee network do not count, because they control the native group directly.

1. Open the page of the native group.
2. Select **Create hybrid group**.
3. Optional: change the name. The entity ID comes from the name.
4. Read the preview. It shows each automation and dashboard that changes.
5. Select **Create group**.
6. Do the steps in the list **Change these yourself**, for example for an IKEA BILRESA remote or a Tessera screen. Then select **Verify**.

The native group stays, and still needs only one command. The start page shows the two groups as one card.

These items continue to use the native group:

- Scenes. Group Manager suggests the hybrid group on the page of the scene. Refer to [The scene sets only a part of a hybrid group](scenes.md#the-scene-sets-only-a-part-of-a-hybrid-group).
- The triggers and conditions of automations.
- The places below **Change these yourself**, for example automations from blueprints. IKEA BILRESA remotes and Tessera screens use it until you change them. Refer to [Change a remote or a screen only one time](controls.md#change-a-remote-or-a-screen-only-one-time).
- Remotes that control the native group directly. They work without a change.

If one of these items uses the native group through Home Assistant, the card of the hybrid group has the mark **Native group still used**. An example is a Tessera screen.

1. Open the page of the hybrid group.
2. Select **Show what to change**.
3. Select the automations, scripts and dashboards that must use the hybrid group, and select **Use group**.
4. Do the steps in the list **Change these yourself**, and select **Verify**.

If the native group is correct there, select **Dismiss**.

To replace the lights later:

1. Add the new lights to Home Assistant.
2. Open the page of the hybrid group.
3. Select **Edit group**.
4. Remove the native group.
5. Select the new lights.
6. Select **Save**, and confirm the preview.
7. Change the items that continue to use the native group.

## Keep the lights of a hybrid group together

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
- The other lights do not follow scenes, because a scene sets each light. Use the hybrid group in the scene. Refer to [Scenes](scenes.md#the-scene-sets-only-a-part-of-a-hybrid-group).
- When only some lights of a native group are on, the other lights do not turn on.
