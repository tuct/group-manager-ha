# Show a switch as a light

[All documentation](README.md)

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

It does not change automations from blueprints, YAML files or the settings of other integrations. For IKEA BILRESA remotes and Tessera screens, it shows what to change, and **Verify** checks the result. Refer to [Change a remote or a screen only one time](controls.md#change-a-remote-or-a-screen-only-one-time). If a template selects the entity, it changes only templates where the use of each ID is clear.

Home Assistant removes comments from `automations.yaml`, `scripts.yaml` and `scenes.yaml` when it saves a change. This is the same as in its editor.

To go back, select **Undo** in the message, or select **Show as switch** on the page of the light. The light stays until Group Manager finds no use of it. Before you go back, check the [integrations that Group Manager does not read](integrations.md#helpers-and-other-integrations).

If a switch does not control a lamp, select **Dismiss** on its page.

On the start page, a light bulb with a plug is the icon of a switch that Home Assistant shows as a light. The small icon adjacent to it shows the connection of the switch, for example Zigbee, Matter or ESPHome.
