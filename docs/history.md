# Version history

## 0.1.0

The first version.

- The **Groups** page in the sidebar, for administrators.
- Sources: Group helpers (light, switch), YAML groups, deCONZ, ZHA, Zigbee2MQTT and the Matter groups of the Matter Binding Helper.
- Each group shows its source, its members with their protocol, its kind and its number of commands. The kinds are **Native**, **Hybrid** and **Software**.
- **Can be faster**: Group Manager finds groups that can need fewer commands. If a native group already contains some of the members, one button puts it in their place. **Undo** puts the members back.
- **Suggested**: Group Manager finds lights or switches that automations and scripts switch together, and suggests a group. It does not change the automations.
- Create, change and delete light and switch Group helpers. Group Manager uses the flows of the `group` integration.
- Filters: kind, source, type, only the groups that can be faster, and a search field. The groups are sorted by area or by source.
- The page follows the Home Assistant design guidelines, in light and dark, on a desktop and on a phone.
- Each group, light and switch shows what controls it: automations, scripts, IKEA BILRESA bindings, deCONZ rules, and Zigbee bindings from Zigbee2MQTT and ZHA. For a remote, it shows what each button does. The new view **Lights** shows the lights and switches that are not groups. The new view **Remotes** shows each remote with its buttons.

Tested with the automatic tests on Home Assistant 2026.10.4. Every module also imports on Home Assistant 2026.12.3. It runs on one real installation, with deCONZ and Matter. ZHA and Zigbee2MQTT are tested with simulated data only.
