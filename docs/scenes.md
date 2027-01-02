# Scenes

[All documentation](README.md)

A scene sets many lights at the same time, each with its own brightness and color. Group Manager shows what each scene does and what activates it. It also repairs scenes with lights that do not exist any more.

## Group or scene?

| | Group | Scene |
|---|---|---|
| What it tells | Which lights belong together | How each light looks |
| What you can do | Turn on, turn off, dim, and change the color of all lights together | Activate one look |
| Example | All couch lights | Movie: the couch lights at 30%, the shelf lamp blue, the plug off |

You can use the two together. For example, a press of a button toggles the group, and a double press activates a scene.

A scene can also contain a group. All lamps of the group then get the same setting.

If a scene contains only the native part of a hybrid group, the other lights of the hybrid group do not change. Select the scene on the start page. The card of the hybrid group then shows **Only** and the name of the native group. Group Manager then suggests the hybrid group. The card of the scene has the mark **Hybrid group recommended**. There is no suggestion if the scene also sets one of the other lights.

1. Open the page of the scene.
2. Below **Use … in this scene?**, select **Show preview**.
3. Read **What changes**. It names the lights that the scene then also sets.
4. Select **Change scene**.

If the scene must not change the other lights, select **Dismiss**.

To do this in the scene editor of Home Assistant, add the hybrid group below **Entities**. A Group Manager group is an entity, and it is not in the list of devices. A native group can be a device, for example with deCONZ.

## See what a scene does

1. Find the scene on the start page. Scenes are in the list **Groups and scenes**.
2. Select the scene. Lines show what activates it and which lights it sets.
3. Select **Open details**.
4. Read **What it sets**. Each line shows a light with its setting, for example "30%, warm white".
5. Read **Activated by**. It shows the remotes, automations and scripts that activate the scene.
6. Read **Also on**. It shows the dashboards and Tessera screens with the scene.

Select **Activate** to try the scene. To change a setting, select **Edit in Home Assistant**.

The page of a light or a group shows its scenes below **In scenes**.

A scene without an area shows in the area of its lights, if all its lights are in one area. Its card then has the mark **No area set**. To set the area, select the scene, and select **Set area**. If the lights are in different areas, the scene is in **No area**. A scene without lights, for example with only a fan, has no card on the start page.

## Use a scene on a button

Group Manager shows which button activates a scene, but it does not change this. Select the scene in the settings of the remote, for example in the IKEA BILRESA integration. You can also use an automation.

A scene is not a direct connection. Group Manager does not suggest a group because of a scene.

## Repair a scene

Home Assistant keeps the names of lights that you removed in a scene. It then sets only the other lights. The mark **Needs repair** shows these scenes:

- The scene contains an entity that does not exist any more.
- The scene is old, and has a white tone that Home Assistant cannot read any more. The light gets its brightness, but not its white tone.
- The scene sets a lamp two times: by itself, and with its group. Home Assistant sends both settings at the same time, so the result can be different each time.
- A light was not available when you saved the scene, so it has no setting.

1. Open the page of the scene.
2. Select **Repair scene**.
3. For each item, select the light that replaces it, or **Remove from the scene**. If one light has the same name as the old one, Group Manager selects it. Make sure that it is the correct light.
4. If the scene sets a lamp two times, select what to do. The lamp can keep its own setting, and then the group becomes single lamps. Or all lamps get the setting of the group.
5. Read **What changes**. Select **Show changes** to see each line.
6. Select **Change scene**.
7. Select **Activate** to try the scene.

<img src="../images/repair-scene.png" width="720" alt="The page Repair scene with example data. Two lamps do not exist any more, and each has a list with the light that replaces it. What changes is on the right: two lamps are replaced, and one lamp gets its saved white tone again">

The new light gets the setting of the old one. If it does not support a part of the setting, for example the color, the page tells you. Group Manager changes old white tones automatically. Items without a selection stay as they are.

To go back, select **Undo** in the message, or **Undo the last change** on the page of the scene. This is possible until somebody changes the scene again.

Group Manager does not delete scenes. If no entity of a scene exists any more, you can delete the scene in Home Assistant.

## Set each lamp of a group separately

If a scene contains a group, you can give each lamp its own setting.

1. Open the page of the scene.
2. Select **Set each lamp of … separately**.
3. Select **Change scene**. Each lamp now has the setting that the group had. The scene looks the same.
4. Select **Edit in Home Assistant**, and change the lamps.

If you add a lamp to the group later, it is not in the scene.

## Which scenes Group Manager can read

| Scenes | What the page shows | Repair |
|---|---|---|
| Home Assistant, made in the scene editor | The lights and their settings | Yes |
| Home Assistant, from a YAML file or an automation | The lights and their settings | No. Change them where you made them |
| Philips Hue | The lights and their settings | No. Use the Hue app |
| deCONZ | The lights of the group. The settings are in deCONZ | No. Use Phoscon |
| Other integrations | The name and what activates the scene | No |

The tests of Philips Hue use simulated data only.
