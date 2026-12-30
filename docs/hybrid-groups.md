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
5. Read the preview. It shows each automation, dashboard and remote that changes.
6. Optional: change the name of the new group.
7. Optional: clear the uses that must stay as they are.
8. Select **Create group** or **Add to …**.

You can also start with a light or a switch. Select it on the start page, and use the button **Add to group** in the bar. This button is also on the page of the light. Then select the group, and continue with step 5.

A switch stays a switch in the group.

To go back, select **Undo**.

Group Manager also finds automations that make lights follow a group. For example, one automation turns on two plugs when the sofa group turns on, and a second automation turns them off. It suggests that you add these plugs to the group. The preview can turn off these automations, because the group replaces them. Group Manager does not delete them.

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
- The other lights do not follow scenes, because a scene sets each light.
- When only some lights of a native group are on, the other lights do not turn on.
