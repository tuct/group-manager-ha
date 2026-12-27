# Version history

## 0.1.0

The first version.

- The **Groups** page in the sidebar, for administrators.
- Sources: Group helpers (light, switch), YAML groups, deCONZ, ZHA, Zigbee2MQTT and the Matter groups of the Matter Binding Helper.
- Each group shows its source, its members with their protocol, and the way it switches them: **At once** (native) or **One by one**.
- Make, change and delete light and switch Group helpers. Group Manager uses the flows of the `group` integration.
- Filters: source, type, only the groups that switch one by one, and a search field. The groups are sorted by area or by source.

Tested with the automatic tests on Home Assistant 2026.10.4. Every module also imports on Home Assistant 2026.12.3. Not tested on a real installation.
