# Integrations

[All documentation](README.md)

This page shows what Group Manager reads from each integration.

## Groups

| Source | What Group Manager reads | Edit |
|---|---|---|
| Group Manager groups (light) | Its own groups. They can contain lights, native groups and switches | On the page |
| Group helpers (light, switch) | The config entries of the `group` integration | On the page |
| YAML groups (`platform: group`) | The `entity_id` attribute of the group entity | In `configuration.yaml` |
| deCONZ | The groups of the deCONZ gateway, but not the internal group `Phoscon_All_Off` | In deCONZ (Phoscon) |
| ZHA | The ZHA groups | On the ZHA *Groups* page |
| Zigbee2MQTT | The topic `zigbee2mqtt/bridge/groups` | In the Zigbee2MQTT frontend |
| Philips Hue | The rooms and zones of the Hue bridge, but not of the first, square bridge | In the Hue app |
| Matter | The group entities of the [Matter Binding Helper](https://github.com/cedricziel/ha-matter-binding-helper) | In the Matter Binding Helper |

## Controls

| Control | What Group Manager reads |
|---|---|
| Automations and scripts | The lights and switches in all actions, also through areas, floors and labels. Also the remote that starts them |
| IKEA BILRESA | The bindings of the [IKEA BILRESA integration](https://github.com/Vituhlos/ha-ikea-bilresa) |
| deCONZ | The rules of the gateway. Phoscon makes these rules for remotes and motion sensors |
| Zigbee2MQTT | The bindings of each device, from the topic `zigbee2mqtt/bridge/devices` |
| ZHA | The bindings of each remote that you ask |
| Philips Hue | The buttons and the dial of each remote that you set in the Hue app |
| Z-Wave | The associations of each device, for example of a remote or a wall switch |

Group Manager can change automations and scripts. Refer to [Select where a group is used](suggestions.md#select-where-a-group-is-used). It only shows the other controls. For IKEA BILRESA, it also shows what to change, and checks the result.

Group Manager does not find these controls:

- Bindings that you make in the deCONZ application.
- Matter bindings.
- Motion sensors, timers and other automations that you set in the Hue app.
- All remotes on the first, square Hue bridge.
- Automations in other applications, for example Node-RED.

## Dashboards, screens and scenes

| Item | What Group Manager reads | Change |
|---|---|---|
| Dashboards | The cards, badges and actions of each view | On the page, but not for dashboards in YAML |
| Tessera screens | The tiles of each page, from the sensor that Tessera makes for each screen | In Tessera. Group Manager shows what to change, and checks the result |
| Scenes of Home Assistant | The lights and their settings | On the page, for scenes of the scene editor |
| Scenes of other systems, for example deCONZ | The name and the lights, if the system tells them | In that system |

Select a group on remotes and screens, not single lights. Refer to [Change a remote or a screen only one time](controls.md#change-a-remote-or-a-screen-only-one-time).

## Helpers and other integrations

Group Manager reads the options of helpers, for example of a template or a threshold helper. If a helper uses a light, the helper shows below **Change these yourself**.

Group Manager does not search the settings of other integrations, because they can contain passwords and keys. Examples are HomeKit Bridge and Adaptive Lighting. If you replace or remove a light, check these integrations yourself.

## Options

*Settings > Devices & services > Group Manager > Configure*:

- **Zigbee2MQTT base topic**: the base topic of Zigbee2MQTT. The default is `zigbee2mqtt`.
