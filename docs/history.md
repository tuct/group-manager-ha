# Version history

## 0.1.0

The first version.

- The **Groups** page in the sidebar, for administrators.
- Sources: Group helpers (light, switch), YAML groups, deCONZ, ZHA, Zigbee2MQTT and the Matter groups of the Matter Binding Helper.
- Each group shows its source, its members with their protocol, its kind and its number of commands. The kinds are **Native**, **Hybrid** and **Software**.
- **Can be faster**: Group Manager finds groups that can need fewer commands. If a native group already contains some of the members, one button puts it in their place. **Undo** puts the members back.
- **Suggested**: Group Manager finds lights or switches that automations and scripts switch together, and suggests a group. It does not change the automations.
- Create, change and delete light and switch Group helpers. Group Manager uses the flows of the `group` integration.
- The start page has three lists: remotes and automations, groups, and lights and switches. Lines show what is connected. Select an item to highlight everything that is connected to it, or to show only that.
- Each item has its own page. Icons show the connection: Zigbee, Matter over Thread or Wi-Fi, WLED, ESPHome and others.
- The search field finds names, areas, kinds, sources and connections.
- The page follows the Home Assistant design guidelines, in light and dark, on a desktop and on a phone.
- Each group, light and switch shows what controls it: automations, scripts, IKEA BILRESA bindings, deCONZ rules, and Zigbee bindings from Zigbee2MQTT and ZHA. For a remote, it shows what each button does.
- Icons on a card show that the item is on a dashboard or on a Tessera touch screen. The page of the item shows the names, below **Also on**.
- The mark **Remote without a group** shows lights and switches that a remote controls directly. The page of the item recommends a group.
- The mark **Automation without a group** shows lights and switches that an automation controls directly.
- A suggestion tells you if the same automations also control lights or switches that the group cannot contain.
- **Can be lights**: Group Manager can show a switch as a light and use the light in automations, scripts, scenes, dashboards and IKEA BILRESA bindings. It can convert a full switch group, and it can go back.
- One suggestion in place of two when only some of the lights have a brightness.
- **Review changes**: Group Manager can use a group in the automations and scripts that switch its members separately. The preview opens after you create the group.
- A switch that is shown as a light has its own icon, and the connection of the switch.

Tested with the automatic tests on Home Assistant 2026.10.4. Every module also imports on Home Assistant 2026.12.3. It runs on one real installation, with deCONZ and Matter. ZHA and Zigbee2MQTT are tested with simulated data only.
