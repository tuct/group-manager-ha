# Version history

## Next version

- If you give a light or switch the old ID, the page now tells you that everything with this ID works again.

## 0.1.1

- **Scenes**: the start page shows the scenes below the groups, with lines from what activates them and to their lights. The page of a scene shows the setting of each light. The card shows the source of a scene, for example deCONZ. Refer to [Scenes](scenes.md).
- **Repair scene**: Group Manager repairs scenes with lights that do not exist any more, old white tones, or lamps that are set two times.
- **Hybrid group recommended** also shows on a scene that sets only the native part of a hybrid group. Group Manager can put the hybrid group in the scene.
- A group in a scene can become single lamps, each with its own setting.
- **Lights and switches**: a page that finds lights and switches that are gone or not available for a longer time. It can replace, swap and remove them, with a preview and **Undo**. The sensors of a replaced plug change with it. Refer to [Lights and switches](lights-and-switches.md).
- **Readable IDs**: when Group Manager changes an automation, it writes `light.shelf` and not an internal ID. It can also change the internal IDs that are there now, also IDs of devices and IDs in templates.
- A new group automatically gets the area of its members. You can select a different area in the form.
- Corrected: the page now updates automatically after a change to a scene or a script.
- IKEA BILRESA remotes show with the name of the device. If you removed a remote, the list of uses tells you.
- On the start page, the scenes have their own title below the groups.
- On the start page, **Lights and switches** and **Set areas** are at the top right, adjacent to the search field. **Set areas** shows the number of used items without an area.
- On the start page, the legend of the lines stays at the bottom of the window.
- Corrected: when you add lights to a native group, the entity ID and the area of the new group are on separate lines.
- Each list of places tells you if an automation is off.
- **Native group still used**: a mark on a hybrid group if a screen, a dashboard, an automation or a remote still uses its native group through Home Assistant.
- **Verify**: Group Manager does not change IKEA BILRESA remotes and Tessera screens any more. It shows each step with a link, and **Verify** checks the result. Select a group there, and you change them only one time. Refer to [Change a remote or a screen only one time](controls.md#change-a-remote-or-a-screen-only-one-time).
- Group Manager reads Tessera screens from the sensors that Tessera makes. It does not connect to the Tessera app any more.
- Group Manager reads only the options of helpers, not the settings of other integrations. Refer to [Helpers and other integrations](integrations.md#helpers-and-other-integrations).
- Suggestions from Tessera screens use the full page. They do not use the sections of a page any more.

## 0.1.0

The first version.

- The **Groups** page in the sidebar, for administrators.
- Sources: Group helpers (light, switch), YAML groups, deCONZ, ZHA, Zigbee2MQTT, the rooms and zones of Philips Hue, and the Matter groups of the Matter Binding Helper.
- Each group shows its source, its members with their protocol, its kind and its number of commands. The kinds are **Native**, **Hybrid** and **Software**.
- **Can be faster**: Group Manager finds groups that can need fewer commands. If a native group already contains some of the members, one button puts it in their place. **Undo** puts the members back.
- **Suggested**: Group Manager finds lights or switches that automations and scripts switch together, and suggests a group. It does not change the automations.
- A change also updates the tiles on Tessera screens, and Group Manager suggests groups from these tiles.
- Each view of a dashboard has its own card on the start page.
- **Hybrid group recommended**: a mark on each native group that automations, dashboards, screens or other remotes use.
- **Create hybrid group**: a native group gets a group around it, with an entity ID that stays the same when you replace the lights.
- **Group Manager groups**: a light group that can contain lights, native groups and switches. Its light shows each lamp, and each native group gets only one command.
- A light Group helper can become a Group Manager group, and go back. The entity ID stays the same, so nothing that uses the group changes. A preview shows the change first.
- Create, change and delete Group Manager groups, and light and switch Group helpers. For Group helpers, Group Manager uses the flows of the `group` integration.
- The start page has one block for each area, with remotes and automations, groups, and lights and switches. Lines show what is connected, also between areas. Select an item to highlight everything that is connected to it, or to show only that. The view **Related** also shows what these items are connected to.
- Each item has its own page. Icons show the connection: Zigbee, Matter over Thread or Wi-Fi, WLED, ESPHome, Tasmota and others.
- The search field finds names, areas, kinds, sources and connections.
- The page follows the Home Assistant design guidelines, in light and dark, on a desktop and on a phone.
- Each group, light and switch shows what controls it: automations, scripts, IKEA BILRESA bindings, deCONZ rules, Zigbee bindings from Zigbee2MQTT and ZHA, remotes in the Hue app, and Z-Wave associations. For a remote, it shows what each button does.
- An automation shows the remote that starts it, also if it listens to the MQTT topic of a Zigbee2MQTT remote.
- The first list can also show dashboards and Tessera screens, with lines to their lights. Buttons at the top show or hide each type.
- Icons on a card show that the item is on a dashboard or on a Tessera touch screen. The page of the item shows the names, below **Also on**.
- The mark **Direct** with a remote icon shows lights and switches that a remote controls directly. The page of the item recommends a group.
- The mark **Direct** with a robot icon shows lights and switches that an automation controls directly.
- Lights and switches with the mark **Direct** also get a suggested group. You can dismiss each suggestion on its card. Red lines show direct connections. They go through the card if the group can replace them, and are gray if you dismiss the suggestion. This includes lights that an automation selects with a template.
- A suggestion tells you if the same automations also control the other type, and offers one light group for all of them.
- **Can be lights**: Group Manager can show a switch as a light and use the light in automations, scripts, scenes, dashboards and IKEA BILRESA bindings. It can convert a full switch group, and it can go back.
- One suggestion in place of two when only some of the lights have a brightness.
- After you create a group, a preview shows each place that uses its lights: automations, scripts, dashboard cards and IKEA BILRESA remotes. You select where the group is used, and you can change each place back later.
- **Add lights** to a group, also to a native Zigbee group: Group Manager makes a hybrid group around it, uses it in place of the native group, and shows a preview first. **Undo** puts everything back.
- The preview of **Add lights** also shows the cards and tiles of the added lights. You select the ones that show the group instead.
- **Keep the lights together**: when a remote controls a part of a hybrid group directly, the other lights follow with the same state, brightness and color.
- Group Manager finds automations that make lights follow a group, and suggests to add these lights to the group. It can turn off the automations that the group replaces.
- The form of a light group also shows switches. They stay switches in the group.
- A group with a member that does not exist any more: the page tells you, and the next save removes the member.
- A hybrid group and its native group are one card while **Keep the lights together** is on.
- The entity ID of a new group starts with `light.group_` or `switch.group_`.
- Before you delete a hybrid group, its native group can take its place again.
- A group can replace a light in a simple template that selects the target of an action.
- Lights and switches with no group and no control are behind a button in each area. The order is by type: lights, switches, from remotes, and unavailable.
- Automations that are off are behind a button. They have no line and give no suggestion.
- A suggestion that fits a group offers **Add to …**.
- The form uses a native group in place of its lights.
- **Show changes** shows the lines before and after a change.
- **A preview for every change**: an overview with one line for each type of change, and the details below each line. If something changes in the meantime, the new preview shows first.
- **Undo** also for a saved group. It shows what goes back before it does this.
- Remotes, automations and scripts show their area. **Set areas** suggests an area for each item that has none, from its connections, and sets many areas together. You can change the area of one item on its page or on the start page.
- A switch that Home Assistant shows as a light has its own icon, and the connection of the switch.

Tested with the automatic tests on Home Assistant 2026.10.4. Every module also imports on Home Assistant 2026.12.3. It runs on one real installation, with deCONZ and Matter. The tests of ZHA, Zigbee2MQTT, Philips Hue and Z-Wave use simulated data only.
