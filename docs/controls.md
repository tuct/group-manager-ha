# Lights and their controls

[All documentation](README.md)

## Find what controls a light

1. Select the light on the start page. Group Manager highlights the remotes, automations and groups that control it.
2. Select **Open details**.
3. Read **Controlled by**. It shows the automations, scripts and remotes that control the light itself.
4. Read **Together with …**. It shows the automations, scripts and remotes that control a group with this light in it.
5. Read **In scenes**. It shows the scenes that set this light, and the setting. Refer to [Scenes](scenes.md).
6. Read **Also on**. It shows the dashboards and Tessera screens with this light, or with a group of this light.
7. Select a control to see its page.

To change the control, use the button on its page. For a remote in deCONZ, use Phoscon.

For a remote, each line shows one button and its actions. An example is "Button 1 · Press: turn on · Hold: brighten".

Group Manager reads the cards, badges and actions of your dashboards. It does not include these items:

- Dashboards that Home Assistant makes automatically, because they have no list of cards.
- Cards that only show data, for example graphs.
- Cards that find their entities with a template or an area.

Tessera screens need the Tessera Screen Manager app. Tessera makes one sensor for each screen, and Group Manager reads the tiles from this sensor. The page shows a change of the tiles automatically. A crossed-out icon shows a screen that is not available. After a restart of Home Assistant, a screen that is off can be missing until it is on again.

## Change a remote or a screen only one time

Some remotes and screens have their settings in a different app. Examples are IKEA BILRESA remotes, Tessera screens, and remotes in deCONZ, ZHA, Zigbee2MQTT, Philips Hue and Z-Wave. Group Manager shows these settings, but it does not change them.

Select a group there, not single lights. You then make this change only one time. When you replace a light later, you change only the group. The remote and the screen stay as they are.

| Remote or screen | Group to select |
|---|---|
| IKEA BILRESA, Tessera | A group in Home Assistant, for example a Group Manager group. |
| deCONZ, ZHA, Zigbee2MQTT, Philips Hue, Z-Wave | A group of the same system, if the system has groups. To add other lights, make a [hybrid group](hybrid-groups.md) around it. |

If a remote controls a native group directly, do not change it. This connection is fast, and it also works without Home Assistant.

A group can have only one light. This is useful for a light that you will possibly replace.

For IKEA BILRESA and Tessera, Group Manager shows what to change, and it can check the result:

1. Find the list **Change these yourself**. It shows in the preview, and after the change.
2. Read each step. It shows the button or the page, the old light, and what to select.
3. If you do not have a group for the light, select **Create group** after the change.
4. Select **Open IKEA BILRESA** or **Open Tessera**. The link opens a new tab.
5. Make the changes, and save them.
6. Go back to Group Manager, and select **Verify**.

Each step then shows **Done** or **Not changed yet**. If Group Manager cannot read the remote or the screen, it tells you.

## Find what a remote does

1. Select the remote on the start page.
2. Select **Open details**.
3. Read the list below each button. It shows the lights, groups, scenes and automations of the button.

**No use found** means that Group Manager did not find an action for this button. An automation can still use the button in a way that Group Manager cannot read.

These are the actions that Group Manager can show for a button:

| Remote | How you use the button | Actions |
|---|---|---|
| IKEA BILRESA | Turn, press, double press, triple press, hold | Toggle, turn on, turn off, brighten, dim, change color temperature, change color, next scene |
| deCONZ | Press, double press, triple press, hold | The same actions, and also previous scene and activate scene |
| Philips Hue | Turn, press, hold | Toggle, turn on, turn off, brighten, dim, next scene, activate scene |

Group Manager gets the button names of a deCONZ remote from the deCONZ integration. If the integration does not know the model, the names are "Button 1", "Button 2" and so on.

To see which controls Group Manager can read, refer to [Integrations](integrations.md#controls).

## Texts that show with a control

- **Can also control other lights**: the automation selects its targets when it runs. Group Manager shows all lights and switches that the template names.
- **Show 1 automation that is off**: an automation that is off controls nothing. It has no card and no line, and it does not count as a control. Turn it on to see it again.
- **Show 1 old remote**: these are remotes that you removed, but their settings are still there. You can delete the settings in the IKEA BILRESA integration or in deCONZ.
- **Works without Home Assistant**: the remote sends its commands directly to the lights, or the deCONZ gateway or the Hue bridge sends them.
- **Needs Home Assistant**: Home Assistant receives each press and sends the commands.

## Read the bindings of a ZHA remote

ZHA does not know which lights a remote controls directly. Group Manager must ask the remote. A remote with a battery answers only when it is awake.

1. Go to **ZHA remotes** below the remotes and automations. It is there only if you use ZHA.
2. Select the remote.
3. Select **Read bindings**.
4. Press a button on the remote immediately.

Group Manager keeps the result and shows its date. Do these steps again after you change the bindings.
