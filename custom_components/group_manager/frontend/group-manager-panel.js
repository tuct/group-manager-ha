// Group Manager sidebar panel. The start page has every remote and automation, every
// group, and every light and switch, with lines between the ones that are connected.
// Each item has a page of its own: what a remote does, what controls a light, and for a
// group how many commands it needs and how it can need fewer. Groups are created and
// changed here; the rest is only shown. Plain web component, no build step; the
// groups come from the integration's WebSocket commands (group_manager/*),
// admins only. Live states and the entity registry come from the hass object.
//
// The look and the words follow contributors.home-assistant.io/design.

// The version this code was loaded as (panel.py adds ?v=<version>). After an
// update the old code keeps running until the page is reloaded; it says so.
const LOADED_VERSION = (/[?&]v=([^&#]+)/.exec(import.meta.url) || [])[1] || null;
const versionOf = (v) => String(v).replace(/-[0-9a-f]{10}$/, "");

const ICONS = {
  menu: "M3,6H21V8H3V6M3,11H21V13H3V11M3,16H21V18H3V16Z",
  close: "M19,6.41L17.59,5L12,10.59L6.41,5L5,6.41L10.59,12L5,17.59L6.41,19L12,13.41L17.59,19L19,17.59L13.41,12L19,6.41Z",
  back: "M20,11V13H8L13.5,18.5L12.08,19.92L4.16,12L12.08,4.08L13.5,5.5L8,11H20Z",
  check: "M21,7L9,19L3.5,13.5L4.91,12.09L9,16.17L19.59,5.59L21,7Z",
  plus: "M19,13H13V19H11V13H5V11H11V5H13V11H19V13Z",
  info: "M11,9H13V7H11M12,20C7.59,20 4,16.41 4,12C4,7.59 7.59,4 12,4C16.41,4 20,7.59 20,12C20,16.41 16.41,20 12,20M12,2A10,10 0 0,0 2,12A10,10 0 0,0 12,22A10,10 0 0,0 22,12A10,10 0 0,0 12,2M11,17H13V11H11V17Z",
  warning: "M12,2L1,21H23M12,6L19.53,19H4.47M11,10V14H13V10M11,16V18H13V16",
  error:
    "M11,15H13V17H11V15M11,7H13V13H11V7M12,2C6.47,2 2,6.5 2,12A10,10 0 0,0 12,22A10,10 0 0,0 22,12A10,10 0 0,0 12,2M12,20A8,8 0 0,1 4,12A8,8 0 0,1 12,4A8,8 0 0,1 20,12A8,8 0 0,1 12,20Z",
  remote:
    "M12,0C8.96,0 6.21,1.23 4.22,3.22L5.63,4.63C7.26,3 9.5,2 12,2C14.5,2 16.74,3 18.36,4.64L19.77,3.23C17.79,1.23 15.04,0 12,0M7.05,6.05L8.46,7.46C9.37,6.56 10.62,6 12,6C13.38,6 14.63,6.56 15.54,7.46L16.95,6.05C15.68,4.78 13.93,4 12,4C10.07,4 8.32,4.78 7.05,6.05M12,15A2,2 0 0,1 10,13A2,2 0 0,1 12,11A2,2 0 0,1 14,13A2,2 0 0,1 12,15M15,9H9A1,1 0 0,0 8,10V22A1,1 0 0,0 9,23H15A1,1 0 0,0 16,22V10A1,1 0 0,0 15,9Z",
  robot:
    "M12,2A2,2 0 0,1 14,4C14,4.74 13.6,5.39 13,5.73V7H14A7,7 0 0,1 21,14H22A1,1 0 0,1 23,15V18A1,1 0 0,1 22,19H21V20A2,2 0 0,1 19,22H5A2,2 0 0,1 3,20V19H2A1,1 0 0,1 1,18V15A1,1 0 0,1 2,14H3A7,7 0 0,1 10,7H11V5.73C10.4,5.39 10,4.74 10,4A2,2 0 0,1 12,2M7.5,13A2.5,2.5 0 0,0 5,15.5A2.5,2.5 0 0,0 7.5,18A2.5,2.5 0 0,0 10,15.5A2.5,2.5 0 0,0 7.5,13M16.5,13A2.5,2.5 0 0,0 14,15.5A2.5,2.5 0 0,0 16.5,18A2.5,2.5 0 0,0 19,15.5A2.5,2.5 0 0,0 16.5,13Z",
  script: "M17.8,20C17.4,21.2 16.3,22 15,22H5C3.3,22 2,20.7 2,19V18H5L14.2,18C14.6,19.2 15.7,20 17,20H17.8M19,2C20.7,2 22,3.3 22,5V6H20V5C20,4.4 19.6,4 19,4C18.4,4 18,4.4 18,5V18H17C16.4,18 16,17.6 16,17V16H5V5C5,3.3 6.3,2 8,2H19M8,6V8H15V6H8M8,10V12H14V10H8Z",
  dashboard: "M13,3V9H21V3M13,21H21V11H13M3,21H11V15H3M3,13H11V3H3V13Z",
  scene:
    "M17.5,12A1.5,1.5 0 0,1 16,10.5A1.5,1.5 0 0,1 17.5,9A1.5,1.5 0 0,1 19,10.5A1.5,1.5 0 0,1 17.5,12M14.5,8A1.5,1.5 0 0,1 13,6.5A1.5,1.5 0 0,1 14.5,5A1.5,1.5 0 0,1 16,6.5A1.5,1.5 0 0,1 14.5,8M9.5,8A1.5,1.5 0 0,1 8,6.5A1.5,1.5 0 0,1 9.5,5A1.5,1.5 0 0,1 11,6.5A1.5,1.5 0 0,1 9.5,8M6.5,12A1.5,1.5 0 0,1 5,10.5A1.5,1.5 0 0,1 6.5,9A1.5,1.5 0 0,1 8,10.5A1.5,1.5 0 0,1 6.5,12M12,3A9,9 0 0,0 3,12A9,9 0 0,0 12,21A1.5,1.5 0 0,0 13.5,19.5C13.5,19.11 13.35,18.76 13.11,18.5C12.88,18.23 12.73,17.88 12.73,17.5A1.5,1.5 0 0,1 14.23,16H16A5,5 0 0,0 21,11C21,6.58 16.97,3 12,3Z",
  tessera: "M19,18H5V6H19M21,4H3C1.89,4 1,4.89 1,6V18A2,2 0 0,0 3,20H21A2,2 0 0,0 23,18V6C23,4.89 22.1,4 21,4M7,8H13V13H7V8M14,8H17V10H14V8M17,11V16H14V11H17M7,14H13V16H7V14Z",
  trash: "M6,19A2,2 0 0,0 8,21H16A2,2 0 0,0 18,19V7H6V19M8,9H16V19H8V9M15.5,4L14.5,3H9.5L8.5,4H5V6H19V4H15.5Z",
  link: "M3.9,12C3.9,10.29 5.29,8.9 7,8.9H11V7H7A5,5 0 0,0 2,12A5,5 0 0,0 7,17H11V15.1H7C5.29,15.1 3.9,13.71 3.9,12M8,13H16V11H8V13M17,7H13V8.9H17C18.71,8.9 20.1,10.29 20.1,12C20.1,13.71 18.71,15.1 17,15.1H13V17H17A5,5 0 0,0 22,12A5,5 0 0,0 17,7Z",
  area: "M12,5.69L17,10.19V18H15V12H9V18H7V10.19L12,5.69M12,3L2,12H5V20H11V14H13V20H19V12H22L12,3Z",
  next: "M8.59,16.58L13.17,12L8.59,7.41L10,6L16,12L10,18L8.59,16.58Z",
  group: "M15,12C13.89,12 13,12.89 13,14A2,2 0 0,0 15,16A2,2 0 0,0 17,14C17,12.89 16.1,12 15,12M12,20A8,8 0 0,1 4,12A8,8 0 0,1 12,4A8,8 0 0,1 20,12A8,8 0 0,1 12,20M12,2A10,10 0 0,0 2,12A10,10 0 0,0 12,22A10,10 0 0,0 22,12A10,10 0 0,0 12,2M14,9C14,7.89 13.1,7 12,7C10.89,7 10,7.89 10,9A2,2 0 0,0 12,11A2,2 0 0,0 14,9M9,12A2,2 0 0,0 7,14A2,2 0 0,0 9,16A2,2 0 0,0 11,14C11,12.89 10.1,12 9,12Z",
  light: "M12,2A7,7 0 0,0 5,9C5,11.38 6.19,13.47 8,14.74V17A1,1 0 0,0 9,18H15A1,1 0 0,0 16,17V14.74C17.81,13.47 19,11.38 19,9A7,7 0 0,0 12,2M9,21A1,1 0 0,0 10,22H14A1,1 0 0,0 15,21V20H9V21Z",
  switch: "M18.4 1.6C18 1.2 17.5 1 17 1H7C6.5 1 6 1.2 5.6 1.6C5.2 2 5 2.5 5 3V21C5 21.5 5.2 22 5.6 22.4C6 22.8 6.5 23 7 23H17C17.5 23 18 22.8 18.4 22.4C18.8 22 19 21.5 19 21V3C19 2.5 18.8 2 18.4 1.6M16 7C16 7.6 15.6 8 15 8H9C8.4 8 8 7.6 8 7V5C8 4.4 8.4 4 9 4H15C15.6 4 16 4.4 16 5V7Z",
  plug: "M16,7V3H14V7H10V3H8V7H8C7,7 6,8 6,9V14.5L9.5,18V21H14.5V18L18,14.5V9C18,8 17,7 16,7Z",
  zigbee: "M4.06,6.15C3.97,6.17 3.88,6.22 3.8,6.28C2.66,7.9 2,9.87 2,12A10,10 0 0,0 12,22C15,22 17.68,20.68 19.5,18.6L17,18.85C14.25,19.15 11.45,19.19 8.66,18.96C7.95,18.94 7.24,18.76 6.59,18.45C5.73,18.06 5.15,17.23 5.07,16.29C5.06,16.13 5.12,16 5.23,15.87L7.42,13.6L15.03,5.7V5.6H10.84C8.57,5.64 6.31,5.82 4.06,6.15M20.17,17.5C20.26,17.47 20.35,17.44 20.43,17.39C21.42,15.83 22,14 22,12A10,10 0 0,0 12,2C9.22,2 6.7,3.13 4.89,4.97H5.17C8.28,4.57 11.43,4.47 14.56,4.65C15.5,4.64 16.45,4.82 17.33,5.17C18.25,5.53 18.89,6.38 19,7.37C19,7.53 18.93,7.7 18.82,7.82L9.71,17.19L9,17.95V18.06H13.14C15.5,18 17.84,17.81 20.17,17.5Z",
  matter: "M8.925 9.888Q7.5 9.275 6.4 8.2l1.8-1.075q.6.5 1.3.825t1.5.45V3.1l1-.6l1 .6v5.3q.8-.125 1.5-.45t1.3-.825L17.6 8.2q-1.1 1.075-2.525 1.688T12 10.5t-3.075-.612m1.85 9.987l-1.85-.975q.05-.225.063-.45T9 18q0-.575-.1-1.137T8.6 15.8l-4.575 2.75L3 18v-1.175L7.55 14.1q-.5-.575-1.15-1.025T5 12.35v-2.1q2.6.675 4.3 2.813T11 18q0 .5-.05.963t-.175.912m2.45 0q-.125-.45-.175-.913T13 18q0-2.8 1.7-4.937T19 10.25v2.1q-.75.275-1.4.725T16.45 14.1L21 16.825V18l-1.025.55L15.4 15.8q-.2.5-.3 1.063T15 18q0 .225.013.45t.062.45z",
  thread: "m 17.126982,8.0730792 c 0,-0.7297242 -0.593746,-1.32357 -1.323637,-1.32357 -0.729454,0 -1.323199,0.5938458 -1.323199,1.32357 v 1.3234242 l 1.323199,1.458e-4 c 0.729891,0 1.323637,-0.5937006 1.323637,-1.32357 z M 11.999709,0 C 5.3829818,0 0,5.3838955 0,12.001455 0,18.574352 5.3105455,23.927406 11.865164,24 V 12.012075 l -3.9275642,-2.91e-4 c -1.1669814,0 -2.1169453,0.949979 -2.1169453,2.118323 0,1.16718 0.9499639,2.116868 2.1169453,2.116868 v 2.615717 c -2.6093089,0 -4.732218,-2.12327 -4.732218,-4.732585 0,-2.61048 2.1229091,-4.7343308 4.732218,-4.7343308 l 3.9275642,5.82e-4 v -1.323279 c 0,-2.172296 1.766691,-3.9395777 3.938181,-3.9395777 2.171928,0 3.9392,1.7672817 3.9392,3.9395777 0,2.1721498 -1.767272,3.9395768 -3.9392,3.9395768 l -1.323199,-1.45e-4 V 23.744102 C 19.911127,22.597726 24,17.768833 24,12.001455 24,5.3838955 18.616727,0 11.999709,0 Z",
  wled: "M15.332 3.667v3.334H22V3.667Zm0 3.334h-3.331v3.332H8.667v6.668h3.332v-3.334h3.332Zm-6.665 10H2v3.332h6.667Z",
  tasmota: "M12 0L0 12l1.371 1.372L12 2.743l10.629 10.629L24 12 12 0zm0 8.463a7.41 7.41 0 0 0-2.64 14.334v-2.133a5.464 5.464 0 0 1 1.671-10.17V24h1.94V10.494a5.464 5.464 0 0 1 1.669 10.171v2.133A7.41 7.41 0 0 0 12 8.463z",
  esphome: "M11.999.311c-.384 0-.769.146-1.06.437l-9.878 9.88C.478 11.21 0 12.364 0 13.189v9c0 .825.675 1.5 1.5 1.5h5.899V8.755a.6.6 0 0 1 .6-.6h8a.6.6 0 0 1 .6.6v2.4a.6.6 0 0 1-.6.6h-5v1.2h5a.6.6 0 0 1 .6.6v2.4a.6.6 0 0 1-.6.6h-5v1.2h5a.6.6 0 0 1 .6.6v2.4a.6.6 0 0 1-.6.6h-5.6a.6.6 0 1 1 0-1.2h5v-1.2h-5a.6.6 0 0 1-.6-.6v-2.4a.6.6 0 0 1 .6-.6h5v-1.2h-5a.6.6 0 0 1-.6-.6v-2.4a.6.6 0 0 1 .6-.6h5v-1.2H8.6v14.334h13.9c.825 0 1.5-.675 1.5-1.5v-9c0-.825-.478-1.978-1.061-2.561l-9.88-9.88A1.5 1.5 0 0 0 12 .311",
  puzzle: "M20.5,11H19V7C19,5.89 18.1,5 17,5H13V3.5A2.5,2.5 0 0,0 10.5,1A2.5,2.5 0 0,0 8,3.5V5H4A2,2 0 0,0 2,7V10.8H3.5C5,10.8 6.2,12 6.2,13.5C6.2,15 5,16.2 3.5,16.2H2V20A2,2 0 0,0 4,22H7.8V20.5C7.8,19 9,17.8 10.5,17.8C12,17.8 13.2,19 13.2,20.5V22H17A2,2 0 0,0 19,20V16H20.5A2.5,2.5 0 0,0 23,13.5A2.5,2.5 0 0,0 20.5,11Z",
};

// Other integrations add themselves to these tables: refer to learn().
const SOURCES = {
  own: { label: "Group Manager group", where: "" },
  helper: { label: "Home Assistant group", where: "" },
  yaml_group: { label: "YAML group", where: "configuration.yaml" },
};

const PROTOCOLS = { zigbee: "Zigbee", matter: "Matter", group: "Group", unknown: "Unknown", mqtt: "MQTT", esphome: "ESPHome", hue: "Hue", switch_as_x: "Switch as light" };
const AS_LIGHT = "Switch as light"; // a light that Home Assistant makes from a switch

// how a device is connected: the name, and its icon
const CONNECTIONS = {
  zigbee: ["Zigbee", "zigbee"],
  matter: ["Matter", "matter"],
  matter_thread: ["Matter over Thread", "thread"],
  matter_wifi: ["Matter over Wi-Fi", "matter"],
  matter_ethernet: ["Matter over Ethernet", "matter"],
  wled: ["WLED", "wled"],
  esphome: ["ESPHome", "esphome"],
  tasmota: ["Tasmota", "tasmota"],
};

// How a group switches its members. A native group is known to the devices
// themselves; a software group is Home Assistant sending a command to each
// member; a hybrid group is a software group with a native group in it.
const KINDS = {
  native: { label: "Native", text: "The devices know this group. One command switches all members at once." },
  hybrid: { label: "Hybrid", text: "Each native group in this group needs only one command. Every other member gets its own command." },
  software: { label: "Software", text: "Home Assistant sends a command to each member. The members can switch unevenly." },
};

const WARNINGS = {
  no_entity: "This group has no entity in Home Assistant, for example because it has no members yet.",
  other_members: "This group can also control devices or lights that are not listed here.",
};

// what controls a light or group: an automation, or a remote's own binding;
// byDevice: it also works without Home Assistant
// where a light can also be controlled: by hand, on a screen
const SCREENS = { dashboard: "Dashboard", tessera: "Tessera" };
const CONTROLS = {
  automation: { icon: "robot", label: "Automation" },
  script: { icon: "script", label: "Script" },
};
// what a button or automation does, in the order of the backend
const DOES = {
  toggle: "toggle",
  on: "turn on",
  off: "turn off",
  brighter: "brighten",
  darker: "dim",
  dim: "dim up and down",
  white: "change color temperature",
  color: "change color",
  scene: "activate scene",
  next_scene: "next scene",
  previous_scene: "previous scene",
};
// how a button is used
const PRESSES = { turn: "Turn", press: "Press", double: "Double press", triple: "Triple press", hold: "Hold" };
const capital = (text) => text.charAt(0).toUpperCase() + text.slice(1);
const isRemote = (control) => CONTROLS[control.kind]?.icon === "remote";


// the types in each area of the start page; none: the text on a phone when the selected item has none of these
const COLS = [
  { col: "control", title: "Remotes and automations", empty: "No remote or automation found.", none: "No remote or automation found." },
  { col: "group", title: "Groups and scenes", empty: "No groups yet. Create a group to switch several lights or switches together.", none: "No groups or scenes." },
  { col: "light", title: "Lights and switches", empty: "No lights or switches yet. Add one to Home Assistant.", none: "No lights or switches." },
];
const NO_AREA = "No area";
// "No area" is the last one; in an area, what is not available is last
const areaOrder = (a, b) => (a === NO_AREA) - (b === NO_AREA) || a.localeCompare(b);
const byArea = (a, b) => areaOrder(a.section, b.section) || !!a.gone - !!b.gone || a.name.localeCompare(b.name);
// an icon with a line through it; the wide line below makes a gap
const crossedOut = (path) => `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="${path}"></path><path class="gap" d="M3 3L21 21"></path><path class="slash" d="M3 3L21 21"></path></svg>`;
// a bulb with a small plug: a switch that is shown as a light
const plugLight = () => `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="${ICONS.light}" transform="translate(-3 0)"></path><g transform="translate(10.5 9.5) scale(.62)"><path class="gap" d="${ICONS.plug}"></path><path d="${ICONS.plug}"></path></g></svg>`;
const GONE = '<p class="muted">This is not in Home Assistant any more.</p>';

// what a selection does is kept in this browser
const VIEW_KEY = "group-manager-only-connected"; // the first version kept "true" or "false" in it
// what the start page shows for a selection
const VIEWS = {
  all: ["Highlight", "Everything that it is connected to is then highlighted."],
  related: ["Related", "Everything that it is connected to is then highlighted. Items that are not related are hidden."],
  only: ["Only connected", "Group Manager then shows only what is connected to it."],
};
// the types that the user can show or hide
const LEFT_TYPES = { remote: "Remotes", automation: "Automations", dashboard: "Dashboards", tessera: "Screens", scene: "Scenes" };
const LEFT_KEY = "group-manager-left"; // the hidden ones
const leftHidden = (kept) => (Array.isArray(kept) ? kept.filter((x) => Object.hasOwn(LEFT_TYPES, x)) : ["dashboard", "tessera"]);
const leftOf = (n) => (n.scene ? "scene" : n.board ? n.board.kind : n.remote ? "remote" : "automation");
export { leftHidden };
const viewOf = (kept) => (Object.hasOwn(VIEWS, kept) ? kept : String(kept) === "true" ? "only" : "all");

// the places that can use a switch, on the page that shows it as a light
const PLACES = {
  automation: "Automation",
  script: "Script",
  scene: "Scene",
  dashboard: "Dashboard",
  bilresa: "Remote",
  remote: "Remote",
  tessera: "Tessera",
  group: "Group",
  integration: "Integration",
  energy: "Dashboard",
};
const PLACE_ICONS = { energy: "dashboard", automation: "robot", script: "script", scene: "scene", dashboard: "dashboard", bilresa: "remote", group: "group", tessera: "tessera" };
// the page Lights and switches: what it shows, and the pages that change something (replacement.py)
const LAMP_VIEWS = { problem: "Needs attention", unavailable: "Unavailable", all: "All" };
const LAMP_PAGES = ["replace-light", "swap-lights", "remove-lights", "readable"];
// why one is probably in the place of another (health.py)
const MATCHES = { device: "Same device", name: "Same name", id: "Almost the same ID", model: "Same model and area, and newer" };
// why a use stays as it is (replace.py), and what to do
const LEFT = {
  blueprint: "It uses a blueprint. Select the other entity in its settings, if the blueprint accepts it.",
  dynamic: "A template selects the entity. Check the template.",
  action: "An action can need this type of entity. Check the action.",
  mixed: "A trigger or condition also names other entities, or an area. Divide it in two.",
};
// why an automation does not get the group (use_group.py)
const APART = {
  blueprint: "It uses a blueprint. Select the group in its settings, if the blueprint accepts it.",
  yaml: "It is in a YAML file. Change it there.",
  template: "It selects its lights with a template that Group Manager cannot change. Put the group in the template: use its entity ID, because a group has no device ID.",
  apart: "Some of its actions are different, or another action is between them. Check if the group can replace them.",
  card: "A card selects its entity with a template. Check the card.",
  device: "The remote controls it without Home Assistant. Change it where the remote is set up. Select a native group there, not single lights: then you change the remote only one time.",
};
// a remote that talks to the lights or the native group itself: that is the best way, so nothing to change
const DIRECT = (item) => item.left.includes("device");
// what only the user can change, with steps and a check (by_hand.py)
const HAND_APPS = { bilresa: "IKEA BILRESA", tessera: "Tessera" };
const HAND_STATES = { done: "Done", open: "Not changed yet", unknown: "Could not check" };
const ONCE = "Select a group there, not single lights. Then you change it only one time. If you replace a light later, you change only the group.";
// what a BILRESA remote controls, by the way to use it
const TARGETS = { target: "Turn or press", click_target: "Press", hold_target: "Hold", double_press_target: "Double press", triple_press_target: "Triple press" };

// The setting of a light in a scene, in words: "30%, warm white".
const HUES = [[15, "red"], [45, "orange"], [70, "yellow"], [165, "green"], [200, "turquoise"], [255, "blue"], [290, "purple"], [340, "pink"], [361, "red"]];
export function settingWords({ state, brightness, kelvin, rgb, effect }) {
  if (state === "off") return "Off";
  if (state !== "on") return "";
  const words = [];
  if (brightness !== null && brightness !== undefined) words.push(`${brightness}%`);
  if (kelvin) words.push(kelvin < 3300 ? "warm white" : kelvin < 5300 ? "neutral white" : "cool white");
  else if (rgb) {
    const [max, min] = [Math.max(...rgb), Math.min(...rgb)];
    const [r, g, b] = rgb;
    const d = max - min;
    const hue = !d ? 0 : max === r ? (((g - b) / d) * 60 + 360) % 360 : max === g ? ((b - r) / d) * 60 + 120 : ((r - g) / d) * 60 + 240;
    words.push(!max || d / max < 0.12 ? "white" : `${d / max < 0.5 ? "light " : ""}${HUES.find(([to]) => hue < to)[1]}`);
  }
  if (effect) words.push(`effect ${effect}`);
  return words.length ? capital(words.join(", ")) : "On";
}
// what a light cannot do, when it takes the place of another one in a scene (scene_repair.py)
const LOST = { brightness: "the brightness", tone: "the white tone", color: "the color", effect: "the effect" };
const KEEP = "keep"; // in the list of a repair: the scene keeps the entity

// in place of the lights to add: a hybrid group with only this native group in it
const ONLY = "only";

// A configuration as lines of YAML, to read. names: entity ids for the registry ids in it.
function toYaml(value, names = {}, pad = "") {
  const text = (v) => {
    if (typeof v !== "string") return JSON.stringify(v);
    const s = names[v] || v;
    return s === "" || /^[\s>|*&!%@`'"#{[\]},?:-]|: |:$| #|\s$|\n|^(true|false|null|yes|no|on|off|~|[\d.]+)$/i.test(s) ? JSON.stringify(s) : s;
  };
  const empty = (v) => typeof v !== "object" || v === null || !Object.keys(v).length;
  if (empty(value)) return [pad + text(value)];
  if (Array.isArray(value))
    return value.flatMap((v) => {
      const [first, ...rest] = toYaml(v, names, `${pad}  `);
      return [`${pad}- ${first.slice(pad.length + 2)}`, ...rest];
    });
  return Object.entries(value).flatMap(([k, v]) => (empty(v) ? [`${pad}${text(k)}: ${text(v)}`] : [`${pad}${text(k)}:`, ...toYaml(v, names, `${pad}  `)]));
}

// The lines of two texts: ["-", line], ["+", line], [" ", line] near a change, and ["…"] for the rest.
function difference(a, b, near = 3) {
  let start = 0;
  while (start < a.length && start < b.length && a[start] === b[start]) start++;
  let end = 0;
  while (end < a.length - start && end < b.length - start && a[a.length - 1 - end] === b[b.length - 1 - end]) end++;
  const [x, y] = [a.slice(start, a.length - end), b.slice(start, b.length - end)];
  const middle = [];
  if (x.length * y.length > 4e6) middle.push(...x.map((l) => ["-", l]), ...y.map((l) => ["+", l]));
  else {
    // the longest common part, from the end
    const width = y.length + 1;
    const long = new Uint32Array((x.length + 1) * width);
    for (let i = x.length - 1; i >= 0; i--)
      for (let j = y.length - 1; j >= 0; j--) long[i * width + j] = x[i] === y[j] ? long[(i + 1) * width + j + 1] + 1 : Math.max(long[(i + 1) * width + j], long[i * width + j + 1]);
    let [i, j] = [0, 0];
    while (i < x.length || j < y.length) {
      if (i < x.length && j < y.length && x[i] === y[j]) middle.push([" ", x[i++]]) && j++;
      else if (j >= y.length || (i < x.length && long[(i + 1) * width + j] >= long[i * width + j + 1])) middle.push(["-", x[i++]]);
      else middle.push(["+", y[j++]]);
    }
  }
  const all = [...a.slice(0, start).map((l) => [" ", l]), ...middle, ...a.slice(a.length - end).map((l) => [" ", l])];
  const show = new Set();
  all.forEach(([mark], i) => {
    if (mark !== " ") for (let k = i - near; k <= i + near; k++) show.add(k);
  });
  const result = [];
  all.forEach((l, i) => {
    if (show.has(i)) result.push(l);
    else if (result.at(-1)?.[0] !== "…") result.push(["…"]);
  });
  return result;
}
// lines with a mark, as from difference()
const marksHtml = (lines, label) => {
  const line = ([mark, text]) => (mark === "…" ? '<span class="cut">…</span>' : mark === "-" ? `<del>- ${esc(text)}</del>` : mark === "+" ? `<ins>+ ${esc(text)}</ins>` : `<span>  ${esc(text)}</span>`);
  return `<pre class="diff" tabindex="0" role="region" aria-label="${esc(label)}">${lines.map(line).join("")}</pre>`;
};
const rowsHtml = (list) => (list.length ? `<ul class="changes">${list.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>` : "");
const DIFFS = new WeakMap(); // the differences that were shown, by item
// every value the same; the order of keys does not matter
const same = (a, b) => {
  if (a === b) return true;
  if (!a || !b || typeof a !== "object" || typeof b !== "object" || Array.isArray(a) !== Array.isArray(b)) return false;
  const keys = Object.keys(a);
  return keys.length === Object.keys(b).length && keys.every((k) => k in b && same(a[k], b[k]));
};
const reason = (err) => err?.body?.message || err?.message || String(err);

// our part of the state of a browser history entry; Home Assistant keeps its own part
const HISTORY = "groupManager";

// what an error in the data is about, when it is not about the groups of a source
const PARTS = {
  suggestions: "automations",
  show_as: "switches that can be lights",
  controls_automation: "automations and scripts",
  screens_dashboard: "dashboards",
  scenes: "scenes",
  screens_tessera: "Tessera screens",
};

// What the page must know about other integrations comes with the data, by key: each one describes
// itself in its file in sources/ (integration.py has the fields).
let INTEGRATIONS = {};
export function learn(integrations = {}) {
  INTEGRATIONS = integrations;
  for (const [key, i] of Object.entries(integrations)) {
    SOURCES[key] = { label: i.label, where: i.where };
    if (i.remotes) CONTROLS[key] = { icon: "remote", byDevice: i.by_device };
    if (i.reads) PARTS[`controls_${key}`] = i.reads;
  }
}

// the words for a domain: one group of it, its entities
const DOMAINS = { light: { group: "Light group", one: "light", many: "lights" }, switch: { group: "Switch group", one: "switch", many: "switches" } };

// The entity ID that a new group gets, as in id_name() of the backend. Home Assistant adds a
// number if it exists already.
export const groupId = (domain, name) => {
  const slug = name.normalize("NFD").replace(/[\u0300-\u036f']/g, "").replace(/ß/g, "ss").toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_+|_+$/g, "");
  return `${domain}.${slug === "group" || slug.startsWith("group_") ? slug : ["group", slug].filter(Boolean).join("_")}`;
};
const plural = (n, word) => `${n} ${n === 1 ? word : /[^aeiou]y$/.test(word) ? `${word.slice(0, -1)}ies` : word === "switch" ? "switches" : `${word}s`}`;
const UNDO = "You can undo this directly after the change.";
const OWN_WHY = "A Home Assistant light group cannot contain a switch. The entity ID, the name, the area, and everything that uses the group stay the same.";
const goneText = (ids) => `${listed(ids)} ${ids.length === 1 ? "does" : "do"} not exist any more. The change removes ${ids.length === 1 ? "it" : "them"} from the group.`;
const listed = (names) => {
  if (names.length < 3) return names.join(" and ");
  return `${names.slice(0, -1).join(", ")}, and ${names.at(-1)}`;
};
const esc = (s) =>
  String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const icon = (path) => `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="${path}"></path></svg>`;
const alertBox = (type, title, text, action = "") =>
  `<div class="alert ${type}"${type === "error" ? ' role="alert"' : ""}>${icon(ICONS[type])}<div>${title ? `<div class="alert-title">${esc(title)}</div>` : ""}<div>${esc(text)}</div>${action}</div></div>`;

// The order of the areas: the ones with connections between them are near each other. Then the ones
// without a connection to another area, and "No area". links: [area, area], once for each connection.
export function nearOrder(areas, links) {
  const names = areas.filter((a) => a !== NO_AREA).sort((a, b) => a.localeCompare(b));
  const weights = new Map(names.map((a) => [a, new Map()]));
  for (const [a, b] of links) {
    if (a === b || !weights.has(a) || !weights.has(b)) continue;
    weights.get(a).set(b, (weights.get(a).get(b) || 0) + 1);
    weights.get(b).set(a, (weights.get(b).get(a) || 0) + 1);
  }
  // how long all connections are together, in blocks
  const length = (order) => order.reduce((sum, a, i) => sum + order.slice(i + 1).reduce((s, b, n) => s + (weights.get(a).get(b) || 0) * (n + 1), 0), 0);
  // move one area at a time, while this makes the connections shorter
  const improve = (order) => {
    let best = order;
    for (let better = true; better; ) {
      better = false;
      for (const a of order) {
        const rest = best.filter((x) => x !== a);
        for (let i = 0; i <= rest.length; i++) {
          const next = [...rest.slice(0, i), a, ...rest.slice(i)];
          if (length(next) < length(best)) [best, better] = [next, true];
        }
      }
    }
    return best;
  };
  const parts = []; // areas that reach each other, also through other areas
  const seen = new Set();
  for (const name of names) {
    if (seen.has(name)) continue;
    const part = new Set([name]);
    for (const a of part) for (const b of weights.get(a).keys()) part.add(b);
    for (const a of part) seen.add(a);
    const start = names.filter((a) => part.has(a));
    // from more than one start, because a single one can end in an order that is only nearly the best
    const best = start.map((a) => improve([a, ...start.filter((x) => x !== a)])).reduce((p, q) => (length(q) < length(p) ? q : p));
    // both directions are equal: the one that is nearer to the alphabet
    parts.push(best[0].localeCompare(best[best.length - 1]) > 0 ? best.reverse() : best);
  }
  parts.sort((a, b) => b.length - a.length || a[0].localeCompare(b[0]));
  return [...parts.flat(), ...areas.filter((a) => a === NO_AREA)];
}

// The line for each connection. boxes: where the cards are, {col, x, y, w, h} by key. A suggested
// group also has takes(link): this connection goes through the card, as it will through the group.
export function linePaths(links, boxes) {
  const mid = (b) => b.y + b.h / 2;
  const curve = (x1, y1, x2, y2) => ` C${(x1 + x2) / 2} ${y1} ${(x1 + x2) / 2} ${y2} ${x2} ${y2}`;
  const ideas = [...boxes].filter(([, g]) => g.takes);
  const parts = new Map(); // one line to a suggested group, and one from it to each member
  const strong = ["dim", "", "lit"];
  for (const l of links.filter((x) => boxes.has(x.a) && boxes.has(x.b))) {
    const [idea] = ideas.find(([, g]) => g.takes(l)) || [];
    for (const part of idea ? [{ ...l, b: idea }, { ...l, a: idea }] : [l]) {
      const key = JSON.stringify([part.a, part.b]);
      const same = parts.get(key);
      parts.set(key, same ? { ...part, dev: same.dev && part.dev, state: strong[Math.max(strong.indexOf(same.state), strong.indexOf(part.state))] } : part);
    }
  }
  const seen = [...parts.values()];
  const from = new Map(); // the lines of one card start below each other
  for (const l of seen) from.set(l.a, [...(from.get(l.a) || []), l]);
  for (const list of from.values()) list.sort((p, q) => mid(boxes.get(p.b)) - mid(boxes.get(q.b)));
  return seen.map((l) => {
    const [a, b, list] = [boxes.get(l.a), boxes.get(l.b), from.get(l.a)];
    const x = a.x + a.w;
    const y = mid(a) + (list.indexOf(l) - (list.length - 1) / 2) * Math.min(6, (a.h - 16) / list.length);
    let d = `M${x} ${y}`;
    const groups = [...boxes.values()].filter((g) => g.col === 1 && (g.area === a.area || g.area === b.area));
    if (a.col === b.col) d += ` C${x + 56} ${y} ${x + 56} ${mid(b)} ${x} ${mid(b)}`; // a group in a group
    else if (b.col - a.col === 2 && groups.length) {
      // past the groups of these areas: between two cards, not behind them
      const want = (y + mid(b)) / 2;
      const way = groups.flatMap((g) => [g.y - 4, g.y + g.h + 4]).reduce((p, q) => (Math.abs(q - want) < Math.abs(p - want) ? q : p));
      const { x: left, w } = groups[0];
      d += `${curve(x, y, left, way)} H${left + w}${curve(left + w, way, b.x, mid(b))}`;
    } else d += curve(x, y, b.x, mid(b));
    return { d, cls: ["e", l.dev && "dev", l.direct && "direct", l.link && "link", l.state].filter(Boolean).join(" ") };
  });
}

class GroupManagerPanel extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._data = null; // {groups, suggestions, controls, networks, errors}
    this._error = null;
    this._unsub = null;
    this._subscribing = false;
    this._search = "";
    this._sel = null; // the key of the selected item on the start page
    this._viewed = "all"; // what a selection shows, a key of VIEWS
    try {
      this._viewed = viewOf(localStorage.getItem(VIEW_KEY));
    } catch {} // no storage: highlight only
    this._hiddenLeft = leftHidden(null); // the types of the first list that do not show, keys of LEFT_TYPES
    try {
      this._hiddenLeft = leftHidden(JSON.parse(localStorage.getItem(LEFT_KEY)));
    } catch {} // no storage: remotes and automations
    this._listScroll = 0; // where the lists were before the selection
    this._page = null; // the open page, {kind: "group", "light", "control" or "suggestion", id}; none: the start page
    this._entry = null; // the browser history entry that shows: _view(), and steps, index and top (refer to _go)
    this._startTop = null; // where to scroll when the data is there, after a return from another page
    this._form = null; // how the open form was opened, {id} of a group or {start}
    this._onPop = (e) => this._popped(e.state?.[HISTORY]);
    this._oldToo = false; // also show the remotes that are gone
    this._offToo = false; // also show the automations that are off
    this._othersToo = []; // the areas that also show the lights and switches with no group and no control
    this._zha = { device: "", reading: false, result: null }; // the remote to ask for its bindings
    this._dismissedToo = false; // also show the dismissed suggestions
    this._change = null; // the open page that shows a switch as a light, or back (refer to _loadChange)
    this._noLightsToo = false; // also show the switches that the user does not want as lights
    this._created = null; // the id of the last group that was created here
    this._pending = null; // the id of a group just created, until it is in the data
    this._busy = false; // a swap is on its way
    this._lamps = null; // the page Lights and switches (refer to _newLamps)
    this._areas = null; // what is selected on the page that sets many areas (refer to _newAreas)
    this._draft = null; // the open form: {mode, entryId, ownEntity, domain, name, entities, hide_members, all, search, order, saved, errName, errMembers, error, saving}
    this._beforeUnload = (e) => {
      if (this._dirty() || this._change?.phase === "saving") e.preventDefault();
    };
  }

  set hass(hass) {
    this._hass = hass;
    if (!this._unsub && !this._subscribing) this._subscribe();
    this._renderLive();
  }

  set narrow(narrow) {
    if (this._narrow === narrow) return;
    this._narrow = narrow;
    this._render();
  }

  set panel(panel) {
    this._panel = panel;
  }

  connectedCallback() {
    window.addEventListener("beforeunload", this._beforeUnload);
    window.addEventListener("popstate", this._onPop);
    this._enter();
    if (this._hass && !this._unsub && !this._subscribing) this._subscribe();
    this._render();
    this._watchBoard();
  }

  disconnectedCallback() {
    this._sizes?.disconnect();
    this._sizes = null;
    window.removeEventListener("beforeunload", this._beforeUnload);
    window.removeEventListener("popstate", this._onPop);
    if (this._unsub) {
      this._unsub.then((unsub) => unsub()).catch(() => {});
      this._unsub = null;
    }
  }

  async _subscribe() {
    this._subscribing = true;
    try {
      // re-subscribes by itself after a reconnect
      this._unsub = this._hass.connection.subscribeMessage(
        (data) => {
          learn(data.integrations);
          this._data = data;
          this._error = null;
          this._busy = false;
          if (this._pending && data.groups.some((g) => g.id === this._pending)) this._pending = null;
          this._render();
          if (this._page?.kind === "lights") this._loadLamps();
          if (this._startTop !== null) window.scrollTo(0, this._startTop);
          this._startTop = null;
        },
        { type: "group_manager/groups" },
      );
      await this._unsub;
    } catch (err) {
      this._unsub = null;
      this._error = err?.message || String(err);
      this._render();
    } finally {
      this._subscribing = false;
    }
  }

  // ---- data helpers (no DOM; the tests call these) ----

  _areaName(areaId) {
    return (areaId && this._hass?.areas?.[areaId]?.name) || "";
  }

  _state(entityId) {
    return entityId ? this._hass?.states?.[entityId] : undefined;
  }

  // Home Assistant does not have it any more, for example a deleted light that is still in a group.
  _isMissing(entityId) {
    return !this._state(entityId) && !this._hass?.entities?.[entityId];
  }

  // The members that a save can contain: Home Assistant refuses the ones that are gone.
  _present(g) {
    return g.members.map((m) => m.entity_id).filter((id) => !this._isMissing(id));
  }

  _gone(g) {
    return g.members.map((m) => m.entity_id).filter((id) => this._isMissing(id));
  }

  _name(entityId) {
    return this._state(entityId)?.attributes?.friendly_name || this._member(entityId)?.name || entityId;
  }

  // the group that an entity is, if it is one on this page
  _groupOf(entityId) {
    this._index();
    return this._groupsByEntity.get(entityId);
  }

  _member(entityId) {
    this._index();
    return this._membersByEntity.get(entityId);
  }

  // the switch that Home Assistant shows as this light
  _switchOf(entityId) {
    this._index();
    return this._switches.get(entityId);
  }

  _index() {
    if (this._indexed === this._data && this._groupsByEntity) return;
    this._indexed = this._data;
    this._groupsByEntity = new Map();
    this._membersByEntity = new Map();
    this._switches = new Map((this._data?.show_as?.lights || []).map((x) => [x.entity_id, x.switch])); // the switch behind a light
    this._parents = new Map(); // the groups that an entity is a member of
    this._controls = new Map(); // what controls an entity, by itself
    this._screens = new Map(); // the dashboards and Tessera screens that an entity is on
    this._inScenes = new Map(); // the scenes that set an entity
    const add = (map, key, value) => map.set(key, [...(map.get(key) || []), value]);
    for (const c of this._data?.controls || []) for (const id of [...Object.keys(c.does), ...Object.keys(c.scenes || {})]) add(this._controls, id, c);
    for (const scene of this._data?.scenes || []) for (const light of scene.lights) add(this._inScenes, light.entity_id, { scene, light });
    for (const screen of this._data?.screens || [])
      for (const id of new Set(screen.places.flatMap((p) => p.entities))) add(this._screens, id, { screen, places: screen.places.filter((p) => p.entities.includes(id)) });
    for (const s of this._data?.suggestions || []) for (const m of s.members) this._membersByEntity.set(m.entity_id, m);
    for (const g of this._data?.groups || []) {
      if (g.entity_id) this._groupsByEntity.set(g.entity_id, g);
      for (const m of g.members) {
        this._membersByEntity.set(m.entity_id, m);
        add(this._parents, m.entity_id, g);
      }
    }
    // A hybrid group that is kept together, or that has only a native group in it, is one group with it for the user.
    this._wholes = new Map(); // by the entity of the native group: the hybrid group
    for (const g of this._data?.groups || []) {
      const native = (this._data?.links?.[g.id]?.enabled || g.members.length === 1) && this._nativePart(g);
      if (native && this._parents.get(native).length === 1) this._wholes.set(native, g);
    }
  }

  // the hybrid group that shows this native group as its part
  _wholeOf(entityId) {
    this._index();
    return this._wholes.get(entityId) || null;
  }

  // the native group that a hybrid group shows as its part
  _partOf(g) {
    const native = g && this._nativePart(g);
    return native && this._wholeOf(native) === g ? this._groupOf(native) : null;
  }

  // by itself, and through its native part
  _controlsOfGroup(g) {
    const part = this._partOf(g);
    const own = this._controls.get(g.entity_id) || [];
    return part ? [...own, ...(this._controls.get(part.entity_id) || []).filter((c) => !own.includes(c))] : own;
  }

  // What controls an entity by itself, and through the groups it is in, also groups in groups.
  _controlsOf(entityId) {
    this._index();
    const through = [];
    const seen = new Set();
    const visit = (id) => {
      for (const group of this._parents.get(id) || []) {
        if (seen.has(group.id) || group.entity_id === entityId) continue;
        seen.add(group.id);
        const whole = this._wholeOf(group.entity_id);
        // the native part of a group that comes next is not one more group
        if (!whole || whole.entity_id === entityId) through.push({ group, controls: this._controlsOfGroup(group) });
        if (group.entity_id) visit(group.entity_id);
      }
    };
    visit(entityId);
    const direct = this._controls.get(entityId) || [];
    // who controls it now, once each, the remotes first; not the remotes that are gone
    const all = [...direct, ...through.flatMap((t) => t.controls)].filter((c) => this._controlsNow(c));
    const names = [...new Set([...all.filter(isRemote), ...all.filter((c) => !isRemote(c))].map((c) => c.name))];
    return { direct, through, names };
  }

  // An automation that is off controls nothing until the user turns it on.
  _isOff(entityId) {
    return !!entityId?.startsWith("automation.") && this._state(entityId)?.state === "off";
  }

  // Not a remote that is gone, and not an automation that is off.
  _controlsNow(c) {
    return !c.warning && !this._isOff(c.entity_id);
  }

  // A Tessera screen that Home Assistant cannot reach; a dashboard is always there.
  _screenGone(screen) {
    return this._state(screen.entity_id)?.state === "unavailable";
  }

  // The dashboards and Tessera screens that have this entity, with the places on them.
  _screensOf(entityId) {
    this._index();
    return this._screens.get(entityId) || [];
  }

  _light(entityId) {
    const reg = this._hass.entities?.[entityId];
    const area = this._areaName(reg?.area_id || this._hass.devices?.[reg?.device_id]?.area_id);
    return { entity_id: entityId, name: this._name(entityId), area, controls: this._controlsOf(entityId), extra: !!(reg?.entity_category || reg?.hidden) };
  }

  // The lights and switches that are not groups. Settings of a device and hidden entities
  // are left out, unless something controls them.
  _lights() {
    return Object.values(this._hass?.states || {})
      .filter((s) => /^(light|switch)\./.test(s.entity_id) && !this._groupOf(s.entity_id))
      .map((s) => this._light(s.entity_id))
      .filter((l) => !l.extra || l.controls.names.length);
  }

  // a motion sensor or a schedule in deCONZ has no buttons: it is a rule
  _hasButtons(c) {
    const parts = Object.values(c.does).flat();
    return isRemote(c) && !(INTEGRATIONS[c.kind]?.rule && parts.length && !parts.some((p) => p.part));
  }

  // the id of a control's page; an automation can have two controls, one for its templates
  _controlKey(c) {
    return this._hasButtons(c) ? c.id : c.entity_id || c.id;
  }

  // Every remote with its buttons, and what each button does: with lights and groups, and which
  // automations it starts. A trigger knows the name of its remote only.
  _remotes() {
    const all = this._data?.controls || [];
    const remotes = new Map();
    for (const c of all) {
      if (!this._hasButtons(c)) continue;
      const buttons = new Map(c.buttons.map((b) => [b, []]));
      for (const [id, list] of Object.entries(c.does)) {
        for (const part of new Set(list.map((p) => p.part))) {
          buttons.set(part, [...(buttons.get(part) || []), { target: id, parts: list.filter((p) => p.part === part) }]);
        }
      }
      // apart from what it controls directly: a scene is no light
      const scenes = Object.entries(c.scenes || {}).flatMap(([id, list]) => [...new Set(list.map((p) => p.part))].map((part) => ({ id, part, parts: list.filter((p) => p.part === part) })));
      for (const { part } of scenes) if (!buttons.has(part)) buttons.set(part, []);
      remotes.set(c.id, { id: c.id, kind: c.kind, name: c.name, warning: c.warning, edit_url: c.edit_url, device_id: c.device_id, read_at: c.read_at, buttons, scenes });
    }
    for (const c of all) {
      for (const t of c.triggers.filter((x) => x.remote)) {
        const id = this._remoteOf(t, remotes);
        if (!remotes.has(id)) remotes.set(id, { id, kind: "", name: t.name, warning: null, edit_url: null, device_id: t.device_id, buttons: new Map(), scenes: [] });
        const { buttons } = remotes.get(id);
        const uses = buttons.get(t.part) || [];
        if (!uses.some((u) => u.control?.entity_id === c.entity_id && u.press === t.press)) buttons.set(t.part, [...uses, { control: c, press: t.press }]);
      }
    }
    return [...remotes.values()].map((x) => ({ ...x, uses: [...x.buttons.values()].flat() })).sort((a, b) => a.name.localeCompare(b.name));
  }

  // The lights and switches that a remote controls by themselves, not as a group, also through
  // an automation that it starts: {entity id: [remote names]}.
  _directs() {
    const directs = new Map();
    for (const x of this._remotes()) {
      if (x.warning) continue;
      const targets = x.uses.flatMap((u) => (u.target ? [u.target] : !this._hasButtons(u.control) && !this._isOff(u.control.entity_id) ? Object.keys(u.control.does) : []));
      for (const id of new Set(targets)) if (!this._groupOf(id)) directs.set(id, [...(directs.get(id) || []), x.name]);
    }
    return directs;
  }

  // The lights and switches that an automation controls by themselves, not as a group:
  // {entity id: [automation names]}. Not an automation that a remote starts: that is in _directs.
  _automated() {
    const automated = new Map();
    for (const c of this._data?.controls || []) {
      if (c.kind !== "automation" || c.warning || this._hasButtons(c) || c.triggers.some((t) => t.remote)) continue;
      if (["unavailable", "off"].includes(this._state(c.entity_id)?.state)) continue; // it does not run
      for (const id of Object.keys(c.does)) if (!this._groupOf(id)) automated.set(id, [...new Set([...(automated.get(id) || []), c.name])]);
    }
    return automated;
  }

  _remoteOf(trigger, remotes) {
    const same = [...remotes.values()].filter((x) => !x.warning && (trigger.device_id && x.device_id ? x.device_id === trigger.device_id : x.name === trigger.name));
    return same.length === 1 ? same[0].id : `trigger:${trigger.device_id || trigger.name}`;
  }

  // How an entity or a device is connected: a key of CONNECTIONS, or the domain of its integration.
  _connection(entityId) {
    const { protocol } = this._talks(entityId);
    return protocol === "matter" ? this._matter(this._hass?.entities?.[entityId]?.device_id) : protocol;
  }

  _matter(deviceId) {
    const network = this._data?.networks?.[deviceId];
    return network ? `matter_${network}` : "matter";
  }

  // Out of reach: all entities of the device, for example its battery, are unavailable.
  _isUnavailable(deviceId) {
    const entities = this._hass?.entities || {};
    if (this._deviceSource !== entities) {
      this._deviceSource = entities;
      this._deviceEntities = new Map();
      for (const [id, e] of Object.entries(entities)) if (e.device_id) this._deviceEntities.set(e.device_id, [...(this._deviceEntities.get(e.device_id) || []), id]);
    }
    const states = (this._deviceEntities.get(deviceId) || []).map((id) => this._state(id)?.state).filter(Boolean);
    return states.length > 0 && states.every((state) => state === "unavailable");
  }

  _remoteConnection({ kind, device_id: deviceId }) {
    const { protocol } = INTEGRATIONS[kind] || {};
    if (protocol) return protocol === "matter" ? this._matter(deviceId) : protocol;
    const entity = deviceId && Object.entries(this._hass?.entities || {}).find(([, e]) => e.device_id === deviceId);
    return entity ? this._connection(entity[0]) : "";
  }

  // What starts on the first list: remotes, automations, scripts, and other rules of deCONZ.
  _controlNodes() {
    const remotes = this._remotes().map((x) => {
      const connection = this._remoteConnection(x);
      const gone = !x.warning && this._isUnavailable(x.device_id);
      const area = this._areaName(this._hass?.devices?.[x.device_id]?.area_id);
      return {
        col: "control", key: x.id, name: x.name, what: "Remote", icon: "remote", section: area || NO_AREA, old: !!x.warning, gone, connections: connection ? [connection] : [],
        targets: x.uses.filter((u) => u.target).map((u) => u.target), starts: x.uses.filter((u) => u.control && !this._isOff(u.control.entity_id)).map((u) => u.control.entity_id), scenes: [...new Set(x.scenes.map((s) => s.id))], byDevice: CONTROLS[x.kind]?.byDevice, remote: x,
      };
    });
    const others = new Map();
    for (const c of this._data?.controls || []) {
      if (this._hasButtons(c)) continue;
      const key = this._controlKey(c);
      const rule = isRemote(c);
      if (!others.has(key))
        others.set(key, {
          col: "control", key, name: c.name, what: rule ? INTEGRATIONS[c.kind].rule : CONTROLS[c.kind].label, icon: rule ? "robot" : CONTROLS[c.kind].icon, section: this._areaName(this._areaOf(c.entity_id)) || NO_AREA,
          old: !!c.warning, off: this._isOff(c.entity_id), connections: rule ? ["zigbee"] : [], targets: [], starts: [], scenes: [], byDevice: rule, controls: [],
        });
      const node = others.get(key);
      node.controls.push(c);
      node.targets.push(...Object.keys(c.does));
      node.scenes.push(...Object.keys(c.scenes || {}));
    }
    // an area has remotes, automations and scripts; the remotes are first
    return [...remotes, ...others.values()].sort((a, b) => (a.section === b.section && !!b.remote - !!a.remote) || byArea(a, b));
  }

  // The dashboards and screens: a person controls the lights there.
  _boardNodes() {
    // each view of a dashboard is an item: people know the view, for example "Kitchen", and not the dashboard "Overview"
    const boards = (this._data?.screens || []).flatMap((s) => (s.kind === "dashboard" ? s.places.map((view, i) => ({ ...s, id: `${s.id}/${i}`, name: view.name, url: view.url || s.url, places: [view], of: s.name })) : [s]));
    return boards
      .map((s) => ({
        col: "control", key: s.id, name: s.name, what: s.kind === "dashboard" ? "View" : "Tessera screen", words: s.of ? `Dashboard ${s.of}` : "", icon: s.kind, section: this._areaName(this._areaOf(s.entity_id)) || NO_AREA,
        gone: this._screenGone(s), connections: [], targets: [...new Set(s.places.flatMap((p) => p.entities))], starts: [], scenes: [], board: s,
      }))
      .sort((a, b) => a.what.localeCompare(b.what) || byArea(a, b));
  }

  // The pages of a screen with this item; without one: with anything of its card. For a view: the view.
  _placesOn(node, to = null) {
    const ids = to ? [to.key, this._groupById(to.key)?.entity_id, to.part?.entity_id] : node.targets;
    return node.board.places.filter((p) => p.entities.some((id) => ids.includes(id)));
  }

  // ---- scenes ----

  _sceneOf(entityId) {
    return (this._data?.scenes || []).find((s) => s.id === entityId);
  }

  // What a scene does not set any more: [entities that are gone, white tones that are lost, lights that it saved without a setting].
  _brokenIn(s) {
    const all = [...s.lights, ...s.others];
    return [all.filter((l) => l.problem === "missing"), all.filter((l) => l.old_tone && !l.problem), all.filter((l) => l.problem === "no_setting")];
  }

  // The native groups in a scene that are only a part of a hybrid group: [{part, whole, others, dismissed}].
  // Not if the scene sets one of the other lights too: then each has its own look on purpose.
  _partsIn(s) {
    if (!s.key) return [];
    const lights = s.lights.filter((l) => l.problem !== "missing").map((l) => l.entity_id);
    return lights.flatMap((id) => {
      const [part, whole] = [this._groupOf(id), this._wholeOf(id)];
      if (!part || !(whole?.members.length > 1) || lights.includes(whole.entity_id)) return [];
      const inside = new Set(part.members.map((m) => m.entity_id));
      const others = [...this._walk([whole.entity_id]).leaves].filter((x) => !inside.has(x));
      const set = this._walk(lights.filter((x) => x !== id)).leaves;
      if (!others.length || others.some((x) => set.has(x))) return [];
      return [{ part, whole, others, dismissed: (this._data?.dismissed || []).includes(`scene:${s.id}|${id}`) }];
    });
  }

  // The groups in a scene with lamps that the scene also sets in a different way: by themselves, or in
  // a smaller group. Home Assistant sends all of this at the same time, so the result is not certain.
  // [{group, inside: [the others], same: they have the setting of the group}]. A gateway has no such scenes.
  _overlapsIn(s) {
    if (s.source !== "homeassistant") return [];
    const all = s.lights.filter((l) => l.problem !== "missing").map((l) => ({ l, lamps: this._walk([l.entity_id]).leaves }));
    const look = (l) => JSON.stringify(l.state === "on" ? [l.state, l.brightness, l.kelvin, l.rgb, l.effect] : [l.state]);
    return all.flatMap((x, i) => {
      if (!this._groupOf(x.l.entity_id)) return [];
      const inside = all.filter((y, n) => (y.lamps.size < x.lamps.size || (y.lamps.size === x.lamps.size && (n > i || !this._groupOf(y.l.entity_id)))) && y !== x && [...y.lamps].some((id) => x.lamps.has(id)));
      if (!inside.length) return [];
      const same = inside.every((y) => [...y.lamps].every((id) => x.lamps.has(id)) && (y.l.entity_id.startsWith("switch.") ? y.l.state === x.l.state : look(y.l) === look(x.l)));
      return [{ group: x.l, inside: inside.map((y) => y.l), same }];
    });
  }

  _needsRepair(s) {
    return this._brokenIn(s).some((list) => list.length) || this._overlapsIn(s).length > 0;
  }

  // The area of a scene; without one, the one where all its lights are.
  _sceneSection(s) {
    const own = s.area_id || this._areaOf(s.id);
    if (own) return this._areaName(own) || NO_AREA;
    const areas = new Set(s.lights.filter((l) => l.problem !== "missing").map((l) => this._areaName(this._groupOf(l.entity_id)?.area_id || this._areaOf(l.entity_id))));
    return (areas.size === 1 && [...areas][0]) || NO_AREA;
  }

  // It shows in the area of its lights, but Home Assistant does not have it there.
  _noArea(s) {
    const place = this._areaPlace(s.id);
    return !!place && !place.set && !place.behind && this._sceneSection(s) !== NO_AREA;
  }

  // The scenes with lights. They are in the list of the groups.
  _sceneNodes(keyOf) {
    return (this._data?.scenes || [])
      .filter((s) => s.lights.length)
      .map((s) => ({
        col: "group", key: s.id, name: s.name, what: "Scene", icon: "scene", section: this._sceneSection(s), noArea: this._noArea(s), scene: s, hide: this._hiddenLeft.includes("scene"), connections: [], count: 0,
        leaves: [...this._walk(s.lights.map((l) => l.entity_id)).leaves], screens: this._screensOf(s.id), repair: this._needsRepair(s), partly: this._partsIn(s).some((x) => !x.dismissed), words: `${this._sceneSource(s)} ${s.id}`,
        ...this._setBy(s, keyOf),
      }))
      .sort(byArea);
  }

  // What a scene sets. sets: {key: words}. only: {key of a group: {name, lamps}}, if the scene has only
  // the native part of this group: it does not set the other lights, and they do not follow a scene.
  _setBy(s, keyOf) {
    const [sets, only] = [new Map(), new Map()];
    const lights = s.lights.filter((l) => l.problem !== "missing");
    const isPart = (l) => this._wholeOf(l.entity_id)?.members.length > 1;
    for (const l of lights.filter(isPart)) {
      const part = this._groupOf(l.entity_id);
      sets.set(keyOf(l.entity_id), settingWords(l));
      only.set(keyOf(l.entity_id), { name: part.name, lamps: new Set(part.members.map((m) => keyOf(m.entity_id))) });
    }
    for (const l of lights.filter((x) => !isPart(x))) {
      sets.set(keyOf(l.entity_id), settingWords(l));
      only.delete(keyOf(l.entity_id)); // the whole group is in the scene too
    }
    return { sets, only };
  }

  // "deCONZ scene"; only "Scene" for the ones of Home Assistant
  _sceneWhat(s) {
    return s && s.source !== "homeassistant" ? `${this._sceneSource(s)} scene` : "Scene";
  }

  _sceneSource(s) {
    return s.source === "homeassistant" ? "Home Assistant" : SOURCES[s.source]?.label || this._integration(s.source);
  }

  // Everything on the start page, and the connections between them. dev: the devices do it, not Home Assistant.
  _map() {
    // hidden items still count: a group does not lose its remote because the user hides the remotes
    const controls = [...this._controlNodes(), ...this._boardNodes()].map((n) => ({ ...n, hide: this._hiddenLeft.includes(leftOf(n)) }));
    const groups = (this._data?.groups || [])
      .filter((g) => !this._wholeOf(g.entity_id))
      .map((g) => {
        const facts = this._factsOf(g);
        const part = this._partOf(g);
        return {
          col: "group", key: g.id, name: g.name, what: "Group", icon: "group", section: this._areaName(g.area_id || this._areaOf(g.entity_id)) || NO_AREA, kind: facts.kind, faster: !!facts.advice, canBeOwn: this._canBeOwn(g) && !this._ownDismissed(g), wrap: this._wrapFor(g).length > 0 && !this._wrapDismissed(g), stray: this._strayFor(g).length > 0 && !this._strayDismissed(g),
          connections: [...new Set(facts.leaves.filter((id) => !this._isMissing(id)).map((id) => this._connection(id)))].sort(), leaves: facts.leaves, missing: facts.leaves.filter((id) => this._isMissing(id)).length, members: g.members.map((m) => m.entity_id), byDevice: this._isNative(g),
          count: 0, words: [SOURCES[g.source]?.label || g.source, part?.name].filter(Boolean).join(" "), part, screens: [...new Map([...this._screensOf(g.entity_id), ...(part ? this._screensOf(part.entity_id) : [])].map((x) => [x.screen.id, x])).values()],
        };
      })
      .sort(byArea);
    const directs = this._directs();
    const automated = this._automated();
    const asLights = new Set(this._asLights().map((x) => x.entity_id));
    const lights = this._lights()
      .map((l) => ({ ...l, gone: this._state(l.entity_id).state === "unavailable" }))
      .map((l) => ({
        col: "light", key: l.entity_id, name: l.name, what: l.entity_id.startsWith("switch.") ? "Switch" : "Light", icon: l.entity_id.startsWith("switch.") ? "switch" : "light", section: l.area || NO_AREA,
        plug: !!this._switchOf(l.entity_id), connections: [this._connection(l.entity_id)], count: 0, groups: l.controls.through.length, gone: l.gone, screens: this._screensOf(l.entity_id), direct: directs.has(l.entity_id), automated: !directs.has(l.entity_id) && automated.has(l.entity_id), asLight: asLights.has(l.entity_id),
      }))
      .sort(byArea);
    // a view has no area: one card in each area that it has a light of
    const keyOf = (entityId) => (this._wholeOf(entityId) || this._groupOf(entityId))?.id || entityId;
    const scenes = this._sceneNodes(keyOf);
    // what has a line to a scene that shows is not one of the others
    const inScene = new Set(scenes.filter((n) => !n.hide).flatMap((n) => [...n.sets.keys()]));
    for (const n of lights) n.inScene = inScene.has(n.key);
    const sections = new Map([...groups, ...scenes, ...lights].map((n) => [n.key, n.section]));
    for (const n of controls.splice(0)) {
      if (n.board?.kind !== "dashboard") {
        controls.push(n);
        continue;
      }
      const areas = new Map();
      for (const id of n.targets) if (sections.has(keyOf(id))) areas.set(sections.get(keyOf(id)), [...(areas.get(sections.get(keyOf(id))) || []), id]);
      for (const [section, targets] of areas) controls.push({ ...n, key: `${n.key}|${section}`, section, targets });
    }
    // the area of each item, for _path: a dashboard card is only about its own area
    for (const n of controls) sections.set(n.key, n.section);
    this._sections = sections;
    this._dashboards = new Set(controls.filter((n) => n.board?.kind === "dashboard").map((n) => n.key));
    const all = new Map([...controls.filter((n) => !n.off), ...groups, ...scenes, ...lights].map((n) => [n.key, n]));
    const edges = [];
    const known = new Set();
    const connect = (from, to, dev, link, only) => {
      const key = JSON.stringify([from.key, to]);
      if (!all.has(to) || known.has(key)) return;
      known.add(key);
      edges.push({ a: from.key, b: to, dev: !!dev, ...(from.board ? { board: true } : {}), ...(link ? { link } : {}), ...(only ? { only } : {}) });
    };
    for (const n of controls) {
      if (n.old || n.off) continue;
      for (const id of n.targets) connect(n, keyOf(id), n.byDevice);
      for (const id of n.starts) connect(n, id);
      for (const id of n.scenes) connect(n, id, n.byDevice);
    }
    // the gateway has the scene, or Home Assistant sends each setting
    for (const n of scenes) for (const key of n.sets.keys()) connect(n, key, n.scene.source !== "homeassistant", false, n.only.get(key)?.lamps);
    for (const n of groups) {
      for (const m of n.part?.members || []) connect(n, keyOf(m.entity_id), true);
      for (const id of n.members) if (id !== n.part?.entity_id) connect(n, keyOf(id), n.byDevice);
    }
    // what follows a part of a group that a remote controls directly
    for (const n of groups) {
      const link = this._data.links?.[n.key];
      for (const leader of link?.enabled ? link.leaders.filter((id) => id !== n.part?.entity_id) : []) for (const id of n.members) if (id !== leader) connect({ key: keyOf(leader) }, keyOf(id), false, true);
    }
    // each control counts for everything that it reaches, as in the lines
    for (const n of controls.filter((x) => !x.off && !x.board)) {
      for (const key of this._reach(edges, n.key, "a", "b").seen) if (all.get(key).col !== "control") all.get(key).count++;
    }
    // in each area, the groups that nothing controls are last
    groups.sort((a, b) => (a.section === b.section && !a.count - !b.count) || byArea(a, b));
    return { controls, groups: [...groups, ...scenes], lights, all, edges };
  }

  // The items and connections in one direction. A scene with only a part of a group (edge.only)
  // goes through this group to the lamps of the part, and not to the others.
  _reach(edges, key, from, to, skip = () => false) {
    const seen = new Set([key]);
    const lit = new Set();
    const steps = [{ key, edge: null }];
    const known = new Set();
    for (const { key: x, edge } of steps)
      for (const e of edges) {
        if (e[from] !== x || skip(e[to])) continue;
        const [into, out] = from === "a" ? [edge, e] : [e, edge];
        if (into?.only && out && !into.only.has(out.b)) continue;
        seen.add(e[to]);
        lit.add(e);
        // the way to the item only matters where a connection is for some of the lamps
        if (!known.has(e)) known.add(e) && steps.push({ key: e[to], edge: e });
      }
    return { seen, lit };
  }

  // The items and connections that lead to one item, or come from it.
  _path(edges, key) {
    const near = new Set();
    const lit = new Set();
    for (const [from, to] of [["a", "b"], ["b", "a"]]) {
      const away = (x) => this._sections?.get(x) !== this._sections?.get(key);
      // not from a dashboard card to another area, and not from an item to the card of another area
      const skip = (x) => (this._dashboards?.has(key) || this._dashboards?.has(x)) && away(x);
      const found = this._reach(edges, key, from, to, skip);
      for (const x of found.seen) near.add(x);
      for (const e of found.lit) lit.add(e);
    }
    near.delete(key);
    return { near, lit };
  }

  // The selected item and what it is connected to, and also what each of these is connected to:
  // for a remote, for example, the other remotes and the groups of its lights.
  _related(edges, key) {
    const { near } = this._path(edges, key);
    const found = new Set([key, ...near]);
    // a dashboard often has all lights: it does not make them related
    for (const x of near) if (!edges.some((e) => e.a === x && e.board)) for (const y of this._path(edges, x).near) found.add(y);
    return found;
  }

  // on a phone: how an item is connected to the selected one
  _how({ all, edges }, { lit }, key, n) {
    const lines = [];
    // only what is between the two: not the lights of a group that the selected remote controls
    const after = new Set([key]);
    for (const x of after) for (const e of edges) if (e.a === x && lit.has(e)) after.add(e.b);
    for (const e of edges.filter((x) => lit.has(x) && (after.has(n.key) ? x.b : x.a) === n.key)) {
      const other = all.get(e.a === n.key ? e.b : e.a);
      const [from, to] = [all.get(e.a), all.get(e.b)];
      if (other.key !== key) lines.push(`Through ${other.name}`);
      else if (e.link) lines.push(from === n ? "Leads it" : `Follows ${other.name}`);
      else if (from.scene) lines.push([from === n ? "Sets it" : from.only.has(to.key) ? `Only ${from.only.get(to.key).name}` : "", from.sets.get(to.key)].filter(Boolean).join(": ") || "Sets it");
      else if (from.col === "group") lines.push(from === n ? `Contains ${other.name}` : "Member");
      else if (to.col === "control") lines.push(from === n ? "Starts this automation" : `Started by ${other.name}`);
      else if (from.board) lines.push(from.board.of || listed(this._placesOn(from, to).map((p) => p.name)));
      else {
        const target = this._groupById(to.key)?.entity_id || to.key;
        lines.push(...this._data.controls.filter((c) => this._controlKey(c) === from.key).flatMap((c) => this._does(c.does[target] || c.scenes?.[target] || c.does[to.part?.entity_id] || [])));
      }
    }
    return [...new Set(lines)];
  }

  _isNative(g) {
    return g?.mechanism === "native_multicast";
  }

  // What an entity talks over, and the Zigbee network it is on. Only members of
  // one network can be one native group.
  _talks(entityId) {
    // the light of a switch talks as the switch does, but no native group can contain it
    const behind = this._switchOf(entityId);
    if (behind) return { protocol: this._talks(behind).protocol, app: null, network: null };
    const reg = this._hass?.entities?.[entityId];
    const platform = reg?.platform;
    const device = reg?.device_id ? this._hass?.devices?.[reg.device_id] : undefined;
    const entry = device?.primary_config_entry || device?.config_entries?.[0] || "";
    for (const [app, i] of Object.entries(INTEGRATIONS)) {
      if (!i.platform || i.platform !== platform) continue;
      const prefix = i.device_prefix;
      if (prefix && !(device?.identifiers || []).some(([d, id]) => d === platform && String(id).startsWith(prefix))) continue;
      // with a prefix, all devices share one config entry, and the network is their bridge device
      return { protocol: i.protocol, app, network: i.native_groups ? `${app}:${prefix ? device.via_device_id || "" : entry}` : null };
    }
    return { protocol: platform || this._member(entityId)?.protocol || "unknown", app: null, network: null };
  }

  // The commands these members need, the entities they end in, and whether a
  // native group is among them, through groups in groups.
  _walk(entityIds, seen = new Set()) {
    const result = { commands: 0, leaves: new Set(), native: false };
    for (const id of entityIds) {
      const g = this._groupOf(id);
      if (!g) {
        result.commands += 1;
        result.leaves.add(id);
      } else if (this._isNative(g)) {
        result.commands += 1;
        result.native = true;
        for (const m of g.members) result.leaves.add(m.entity_id);
      } else if (!seen.has(id)) {
        const inner = this._walk(
          g.members.map((m) => m.entity_id),
          new Set([...seen, id]),
        );
        result.commands += inner.commands;
        result.native ||= inner.native;
        for (const leaf of inner.leaves) result.leaves.add(leaf);
      }
    }
    return result;
  }

  // Everything the page says about a set of members, for a group or for the form.
  _facts(entityIds, domain, native = false) {
    const walk = this._walk(entityIds);
    const kind = native ? "native" : walk.native ? "hybrid" : "software";
    const commands = native ? 1 : walk.commands;
    const protocols = [...new Set([...walk.leaves].map((id) => this._talks(id).protocol))]
      .map((p) => this._protocolLabel(p))
      .sort((a, b) => a.localeCompare(b));
    const advice = native ? null : this._advise(entityIds, domain, commands);
    return {
      kind,
      commands,
      protocols,
      leaves: [...walk.leaves],
      advice,
      label: KINDS[kind].label + (entityIds.length ? ` · ${plural(commands, "command")}` : ""),
      text: KINDS[kind].text + (native || advice ? "" : this._limit([...walk.leaves], domain)),
    };
  }

  // An integration can have native groups for lights only.
  _canGroup(app, domain) {
    return !!INTEGRATIONS[app]?.group_domains.includes(domain);
  }

  // Why a software group cannot need fewer commands, when there is a known reason.
  _limit(leaves, domain) {
    const talks = leaves.map((id) => this._talks(id));
    if (talks.length > 1 && talks.every((t) => t.protocol === "matter")) return " Home Assistant has no native Matter groups yet.";
    if (talks.length > 1 && talks[0].network && talks.every((t) => t.app === talks[0].app) && !this._canGroup(talks[0].app, domain)) return ` ${SOURCES[talks[0].app].label} has no native groups for ${DOMAINS[domain].many}.`;
    return "";
  }

  // Fewer commands for these members: a native group that already has some of
  // them, else members on one Zigbee network that can become a native group.
  _advise(entityIds, domain, commands) {
    const chosen = new Set(entityIds);
    const ready = (this._data?.groups || [])
      .filter(
        (g) =>
          this._isNative(g) &&
          g.entity_id &&
          g.domain === domain &&
          !chosen.has(g.entity_id) &&
          g.members.length > 1 &&
          !(g.warnings || []).length &&
          g.members.every((m) => chosen.has(m.entity_id)),
      )
      .sort((a, b) => b.members.length - a.members.length)[0];
    let replaced;
    let where = "";
    if (ready) replaced = ready.members.map((m) => m.entity_id);
    else {
      const networks = new Map();
      for (const id of chosen) {
        const { app, network } = this._talks(id);
        // a group entity on the network is not a device
        if (!network || this._groupOf(id) || !id.startsWith(`${domain}.`) || !this._canGroup(app, domain)) continue;
        if (!networks.has(network)) networks.set(network, { app, ids: [] });
        networks.get(network).ids.push(id);
      }
      const best = [...networks.values()].sort((a, b) => b.ids.length - a.ids.length)[0];
      if (!best || best.ids.length < 2) return null;
      replaced = best.ids;
      where = SOURCES[best.app].where;
    }
    const whole = replaced.length === chosen.size;
    const names = listed(replaced.map((id) => this._name(id)));
    return {
      ready: ready || null,
      whole,
      replaced,
      title: `Can be ${whole ? "native" : "hybrid"}: ${plural(commands - replaced.length + 1, "command")}`,
      text: ready
        ? whole
          ? `The native group ${ready.name} has the same members. Use it in place of this group.`
          : `The native group ${ready.name} already contains ${names}.`
        : `Create a native group in ${where} with ${names}. Then use it ${whole ? "in place of this group" : "here in place of these members"}.`,
    };
  }

  _factsOf(g) {
    return this._facts(
      g.members.map((m) => m.entity_id),
      g.domain,
      this._isNative(g),
    );
  }

  _suggestions() {
    return this._data?.suggestions || [];
  }

  _suggestion(id) {
    const own = (s) => s.id === id;
    return this._suggestions().find(own) || this._directIdeas().find(own) || null;
  }

  // All suggested groups: what automations switch together, then what is controlled without a group.
  _ideas() {
    return [...this._suggestions(), ...this._directIdeas()];
  }

  // A group for each light or switch that a remote or an automation controls without one, if no
  // other suggestion has it. Together only if the same buttons of the same remotes do the same.
  _directIdeas() {
    this._index();
    const directs = this._directs();
    const automated = this._automated();
    const covered = new Set(this._suggestions().filter((s) => !s.screens).flatMap((s) => s.members.map((m) => m.entity_id)));
    const dismissed = new Set(this._data?.dismissed || []);
    const shown = new Set(this._lights().map((l) => l.entity_id)); // not the hidden ones
    const sets = new Map();
    for (const id of [...new Set([...directs.keys(), ...automated.keys()])].sort()) {
      if (covered.has(id) || !shown.has(id) || this._state(id).state === "unavailable") continue;
      const controls = (this._controls.get(id) || []).filter((c) => this._controlsNow(c));
      const same = controls.length && controls.every((c) => this._hasButtons(c));
      const key = same ? JSON.stringify([id.split(".")[0], this._areaOf(id), controls.map((c) => [c.id, c.does[id]])]) : id;
      sets.set(key, [...(sets.get(key) || []), id]);
    }
    return [...sets.values()].map((ids) => {
      const id = `direct:${ids.join(",")}`;
      const group = (this._data.groups || []).find((g) => this._canUse(g) && g.members.length === ids.length && g.members.every((m) => ids.includes(m.entity_id)));
      return {
        id, domain: ids[0].split(".")[0], name: "", uses: [], existing: group?.id || null, dismissed: dismissed.has(id), remote: directs.has(ids[0]), by: directs.get(ids[0]) || automated.get(ids[0]),
        members: ids.map((e) => this._membersByEntity.get(e) || { entity_id: e, name: this._name(e), protocol: this._talks(e).protocol }),
      };
    });
  }

  // why a group is better than direct control
  _directAdvice({ remote, by, domain, members }) {
    const { one, many } = DOMAINS[domain];
    this._index();
    const selects = [...new Set((this._controls.get(members[0].entity_id || members[0]) || []).filter((c) => this._controlsNow(c) && !c.certain).map((c) => c.name))];
    const yourself = selects.length ? ` ${listed(selects)} ${selects.length === 1 ? "selects" : "select"} the ${one} with a template. The preview shows if Group Manager can change ${selects.length === 1 ? "this template" : "these templates"}.` : "";
    return [
      `${listed(by)} ${by.length === 1 ? "controls" : "control"} ${members.length === 1 ? `this ${one}` : `these ${many}`} without a group`,
      remote
        ? `We recommend a group between a remote and its ${many}, also for one ${one}. To replace, add, or remove a ${one} later, you change only the group. The remote and the automations stay the same.${yourself}`
        : `A group can make later changes easier. To replace, add, or remove a ${one}, you change only the group, not each automation.${yourself}`,
    ];
  }

  _suggestionName(s) {
    if (s.follow) return `${this._counted(s.members.map((m) => m.entity_id))} ${s.members.length === 1 ? "follows" : "follow"} ${s.follow.name}`;
    return s.name || listed(s.members.map((m) => this._name(m.entity_id)));
  }

  // the group that already has these members, if there is one
  _existing(s) {
    return (s.existing && this._groupById(s.existing)) || null;
  }

  _groupById(id) {
    return (this._data?.groups || []).find((g) => g.id === id) || null;
  }

  // the name of an integration, as Home Assistant shows it: room_climate is "Room climate" if it has no title
  _integration(key) {
    return this._hass?.localize?.(`component.${key}.title`) || (key?.includes("_") ? capital(key.replace(/_/g, " ")) : key);
  }

  _protocolLabel(protocol) {
    return PROTOCOLS[protocol] || CONNECTIONS[protocol]?.[0] || this._integration(protocol);
  }

  // The entities a group of this domain can have: the ones in `first`, then native groups, then the rest.
  // A light group can also have switches: they become lights when the form is saved.
  _pickerEntities(domain, search, first) {
    const q = (search || "").trim().toLowerCase();
    const top = new Set(first);
    const own = this._draft?.ownEntity;
    this._index();
    const shown = new Set(this._switches.values());
    const canBeLight = (id) => {
      const reg = this._hass?.entities?.[id];
      return domain === "light" && id.startsWith("switch.") && !this._groupOf(id) && !shown.has(id) && !reg?.entity_category && !reg?.hidden;
    };
    return Object.values(this._hass?.states || {})
      .filter((s) => (s.entity_id.startsWith(`${domain}.`) || canBeLight(s.entity_id)) && s.entity_id !== own)
      .map((s) => {
        const reg = this._hass?.entities?.[s.entity_id];
        const device = reg?.device_id ? this._hass?.devices?.[reg.device_id] : undefined;
        const group = this._groupOf(s.entity_id);
        const native = this._isNative(group);
        return {
          entity_id: s.entity_id,
          name: s.attributes.friendly_name || s.entity_id,
          type: native ? "Native group" : group ? "Group" : [!s.entity_id.startsWith(`${domain}.`) && "Switch", this._protocolLabel(this._talks(s.entity_id).protocol)].filter(Boolean).join(" · "),
          area: this._areaName(reg?.area_id || device?.area_id),
          rank: top.has(s.entity_id) ? 0 : native ? 1 : s.entity_id.startsWith(`${domain}.`) ? 2 : 3,
        };
      })
      .filter((e) => !q || `${e.name} ${e.entity_id} ${e.area}`.toLowerCase().includes(q))
      .sort((a, b) => a.rank - b.rank || a.name.localeCompare(b.name));
  }

  // ---- rendering ----

  _render() {
    const root = this.shadowRoot;
    if (!root) return;
    if (!root.querySelector(".content")) {
      root.innerHTML = `<style>${STYLE}</style>
        <div class="toolbar"></div>
        <div class="content">
          <div class="notice-slot"></div>
          <main class="start">
            <div class="find-row"><input class="search" type="search" placeholder="Search remotes, groups, scenes, lights, switches" data-filter="search" aria-label="Search remotes, automations, groups, lights, switches, and areas"><div class="areas-slot"></div></div>
            <div class="left-slot"></div>
            <div class="top"><div class="bar-slot" role="status"></div>
            <div class="view-row"><div class="view-slot"></div></div></div>
            <div class="errors-slot"></div>
            <div class="board"><svg class="lines" aria-hidden="true"></svg><div class="cols"></div></div>
            <div class="legend muted" hidden><span><svg class="line"><path class="e lit" d="M0 4H32"></path></svg>Home Assistant sends the commands</span><span><svg class="line"><path class="e dev lit" d="M0 4H32"></path></svg>The devices do it, also without Home Assistant</span><span class="for-direct"><svg class="line"><path class="e direct lit" d="M0 4H32"></path></svg>Direct, without a group</span><span class="for-link"><svg class="line"><path class="e link lit" d="M0 4H32"></path></svg>Follows, through Group Manager</span></div>
          </main>
          <main class="page" hidden><div class="detail"></div><div class="editor"></div></main>
          <div class="footer muted"></div>
        </div>
        <div class="dialog-slot"></div>`;
      root.addEventListener("click", (e) => this._onClick(e));
      root.addEventListener("input", (e) => this._onInput(e));
      root.addEventListener("change", (e) => this._onInput(e));
      this._watchBoard();
    }
    const version = this._panel?.config?.version;
    this._put(
      ".notice-slot",
      version && LOADED_VERSION && version !== LOADED_VERSION
        ? alertBox(
            "info",
            "",
            `Group Manager was updated to ${versionOf(version)}. This page still runs ${versionOf(LOADED_VERSION)}.`,
            '<button class="btn plain" data-action="reload">Reload page</button>',
          )
        : "",
    );
    root.querySelector(".footer").textContent = `Group Manager${version ? ` ${versionOf(version)}` : ""}`;
    this._renderLive();
  }

  // the parts that follow the states; the form stays as it is
  _renderLive() {
    const root = this.shadowRoot;
    if (!root?.querySelector(".content")) return;
    const inside = !!this._page || !!this._draft;
    root.querySelector(".content").classList.toggle("narrow", !!this._narrow);
    root.querySelector(".start").hidden = inside;
    root.querySelector(".page").hidden = !inside;
    if (inside) {
      this._put(".detail", this._draft ? "" : this._pageHtml());
      this._renderToolbar();
      return;
    }
    const map = this._data ? this._map() : null;
    if (map && this._sel && !map.all.has(this._sel)) this._sel = null; // it is gone
    this._renderToolbar();
    const notLoaded = this._notLoaded();
    const focused = !!this._narrow && !!this._sel; // a phone shows only what is connected
    root.querySelector(".search").hidden = !!notLoaded || focused;
    this._put(".bar-slot", notLoaded || (this._narrow && !focused) ? "" : this._barHtml(map));
    this._put(".errors-slot", notLoaded || this._errorsHtml());
    this._put(".left-slot", notLoaded || focused ? "" : this._leftHtml());
    this._put(".view-slot", notLoaded || !this._sel || this._narrow ? "" : this._viewHtml());
    this._put(".areas-slot", notLoaded || focused ? "" : this._areasSlot());
    const changed = this._put(".cols", notLoaded ? "" : this._colsHtml(map));
    this._links = map ? this._shownEdges(map) : [];
    const key = JSON.stringify([this._links, !!this._narrow]);
    if (changed || key !== this._drawn) this._drawLines();
    this._drawn = key;
  }

  _renderToolbar() {
    const back = this._page || this._draft || (this._narrow && this._sel);
    const lead = back
      ? `<button class="icon-btn" data-action="back" aria-label="Back">${icon(ICONS.back)}</button>`
      : this._narrow
        ? `<button class="icon-btn" data-action="menu" aria-label="Menu">${icon(ICONS.menu)}</button>`
        : "";
    const create = this._page || this._draft ? "" : `<button class="tb-btn" data-action="new">${icon(ICONS.plus)}Create group</button>`;
    this._put(".toolbar", `${lead}<h1 class="title" tabindex="-1">${this._title().map(esc).join(" › ")}</h1>${create}`);
  }

  // the page as a path: "Group › Kitchen › Edit"
  _title() {
    if (this._draft?.mode === "create") return ["Group", "New"];
    const { kind, id } = this._page || {};
    if (kind === "group") return ["Group", this._groupById(id)?.name, this._draft && "Edit"].filter(Boolean);
    if (kind === "light") return [id.startsWith("switch.") ? "Switch" : "Light", this._name(id)];
    if (kind === "control") {
      const node = this._controlNodes().find((n) => n.key === id);
      return node ? [node.what, node.name] : ["Remote"];
    }
    if (kind === "areas") return ["Set areas"];
    if (kind === "lights") return ["Lights and switches"];
    if (LAMP_PAGES.includes(kind)) return this._lampTitle(kind, id);
    if (kind === "scene") return ["Scene", this._sceneOf(id)?.name].filter(Boolean);
    if (kind === "repair-scene") return ["Scene", this._sceneOf(id.split("|")[0])?.name, this._repairTitle(id)].filter(Boolean);
    if (kind === "as-light" || kind === "as-switch") return [kind === "as-light" ? "Show as light" : "Show as switch", this._changeName()].filter(Boolean);
    if (kind === "use-group") return ["Group", this._groupById(id)?.name, "Where it is used"].filter(Boolean);
    if (kind === "delete-group") return ["Group", this._groupById(id)?.name, "Delete"].filter(Boolean);
    if (kind === "own-group") return ["Group", this._groupById(id)?.name, "Change the type"].filter(Boolean);
    if (kind === "add-to") return ["Group", id.split("|")[0] && this._name(id.split("|")[0]), id.endsWith(`|${ONLY}`) ? "Create hybrid group" : id.split("|")[0] ? "Add lights" : "Add to a group"].filter(Boolean);
    if (kind === "suggestion") {
      const s = this._suggestion(id);
      return [s?.follow ? "Suggestion" : "Suggested group", ...(s ? [this._suggestionName(s)] : [])];
    }
    return ["Group Manager"];
  }

  // Replace a part when it changed, and keep the keyboard focus in it. True if it changed.
  _put(selector, html) {
    const el = this.shadowRoot.querySelector(selector);
    if (!el || el._html === html) return false;
    const active = this.shadowRoot.activeElement;
    const key = active && el.contains(active) ? { ...active.dataset } : null;
    el._html = html;
    el.innerHTML = html;
    if (key?.action)
      [...el.querySelectorAll("[data-action]")].find((n) => Object.keys(key).every((k) => n.dataset[k] === key[k]))?.focus({ preventScroll: true });
    return true;
  }

  // What the page shows while there is no data, and the sources that failed.
  _notLoaded() {
    if (this._error) return alertBox("error", "Could not load the groups", this._error);
    return this._data ? "" : '<p class="muted" role="status">Loading groups…</p>';
  }

  _errorsHtml() {
    const what = (source) => PARTS[source] || `${SOURCES[source]?.label || source} groups`;
    return (this._data.errors || []).map((e) => alertBox("warning", "", `Could not read the ${what(e.source)}: ${e.error}`)).join("");
  }

  // ---- the start page ----

  // The items that the selection keeps; null: all of them. A phone shows only what is connected.
  _kept(edges) {
    if (!this._fewer()) return null;
    return this._narrow || this._viewed === "only" ? this._path(edges, this._sel).near : this._related(edges, this._sel);
  }

  // The selection hides other items: on a phone always, or as the user selected.
  _fewer() {
    return !!this._sel && (!!this._narrow || this._viewed !== "all");
  }

  // one list as it shows now: the search, and only what is connected if that is selected
  _shown(map, col) {
    const q = this._search.trim().toLowerCase();
    const near = this._kept(map.edges);
    const others = col === "light" ? new Set(this._others(map)) : null;
    return map[`${col}s`].filter((n) => {
      // the selected item always shows, but only once: not here if the others of its area are open
      if (n.key === this._sel && !this._narrow) return !(others?.has(n) && this._othersToo.includes(n.section));
      if (n.old || n.off || n.hide || (near && !near.has(n.key)) || others?.has(n)) return false;
      if (!q || (near && this._narrow)) return true;
      const words = [n.name, n.key, n.section, n.what, KINDS[n.kind]?.label, n.words, n.faster && "can be faster", n.missing && "member not found", n.noArea && "no area set", n.repair && "needs repair", n.partly && "hybrid group recommended", n.direct && "direct remote", n.automated && "direct automation", n.asLight && "can be a light", n.plug && AS_LIGHT, ...n.connections.map((c) => this._connectionOf(c).label), ...(n.screens || []).map((s) => `${SCREENS[s.screen.kind]} ${s.screen.name}`)];
      return words.filter(Boolean).join(" ").toLowerCase().includes(q);
    });
  }

  // The lights and switches with no group and no control: most are settings of a device.
  // They are behind a button, but a search finds them. None if nothing is connected yet.
  _others(map) {
    if (this._search.trim() || this._fewer()) return [];
    // a light on a dashboard or screen that shows has a line; one that is not available stays with the others
    const others = map.lights.filter((n) => !n.groups && !n.count && !n.inScene && (n.gone || n.screens.every((s) => this._hiddenLeft.includes(s.screen.kind))));
    return others.length < map.lights.length ? others : [];
  }

  _othersHtml(area, others, path) {
    if (!others.length) return "";
    const open = this._othersToo.includes(area);
    return `<button class="btn plain" data-action="others-too" data-id="${esc(area)}" aria-expanded="${open}" title="Not in a group, and no control found">${open ? "Hide" : "Show"} ${plural(others.length, "other")}</button>${
      open ? `<p class="muted none">Not in a group, and no control found.</p>${this._sorted(others).map(([title, nodes]) => `<h4 class="section">${title} (${nodes.length})</h4><div class="items">${nodes.map((n) => this._cardHtml(n, path, null)).join("")}</div>`).join("")}` : ""
    }`;
  }

  // The others by type: [title, nodes]. A remote can have switches and lights of its own,
  // for example for its indicators; they control no lamp.
  _sorted(others) {
    const remotes = new Set(this._remotes().map((x) => x.device_id).filter(Boolean));
    const type = (n) => (n.gone ? "Unavailable" : remotes.has(this._hass?.entities?.[n.key]?.device_id) ? "From remotes" : n.key.startsWith("light.") ? "Lights" : "Switches");
    return ["Lights", "Switches", "From remotes", "Unavailable"].map((title) => [title, others.filter((n) => type(n) === title)]).filter(([, nodes]) => nodes.length);
  }

  // The suggested group can replace this connection. If automations switch the members
  // together, only these automations can use the group.
  _takes(s, { a, b }) {
    // a scene sets each light by itself: a group does not replace it
    return !this._sceneOf(a) && s.members.some((m) => m.entity_id === b) && (!!s.by || s.uses.some((u) => u.entity_id === a));
  }

  _shownEdges(map) {
    const ideas = this._ideas();
    // red, but not if the user wants no group there
    const direct = (e) => {
      if (e.board || map.all.get(e.a).col !== "control" || map.all.get(e.b).col !== "light") return false;
      const own = ideas.filter((s) => this._takes(s, e));
      return !own.length || own.some((s) => !s.dismissed);
    };
    const shown = new Set(["control", "group", "light"].flatMap((c) => this._shown(map, c)).map((n) => n.key));
    const { lit } = this._sel ? this._path(map.edges, this._sel) : { lit: null };
    return map.edges
      // from a light to a light in the same list: only on the page of the group
      .filter((e) => shown.has(e.a) && shown.has(e.b) && !(e.link && map.all.get(e.a).col === "light"))
      .map((e) => ({ a: e.a, b: e.b, dev: e.dev, ...(e.link ? { link: true } : {}), direct: direct(e), state: !lit ? "" : lit.has(e) ? "lit" : "dim" }))
      .sort((p, q) => (p.state === "lit") - (q.state === "lit"));
  }

  _barHtml(map) {
    const n = map.all.get(this._sel);
    if (!n) return '<div class="bar"><div><strong>See what is connected</strong><div>Select a remote, a group, a scene, a light, or a switch. ' + VIEWS[this._viewed][1] + "</div></div></div>";
    const near = [...this._path(map.edges, n.key).near].map((key) => map.all.get(key));
    const place = this._placeOf(n);
    const count = (col) => near.filter((x) => x.col === col).length;
    const parts = [
      ...[
        ["control", (x) => !x.board],
        ["view", (x) => x.board?.kind === "dashboard"],
        ["screen", (x) => x.board?.kind === "tessera"],
      ].map(([word, is]) => {
        const n = near.filter((x) => x.col === "control" && is(x)).length;
        return n && plural(n, word);
      }),
      ...[["group", (x) => !x.scene], ["scene", (x) => x.scene]].map(([word, is]) => {
        const n = near.filter((x) => x.col === "group" && is(x)).length;
        return n && plural(n, word);
      }),
      count("light") && this._counted(near.filter((x) => x.col === "light").map((x) => x.key)),
    ].filter(Boolean);
    const meta = n.scene ? this._sceneMeta(n.scene) : n.col === "group" ? this._groupMeta(this._groupById(n.key)) : n.col === "light" ? this._lightMeta(n.key) : this._controlMeta(n);
    return `<div class="bar on"><div><strong>${esc(n.name)}</strong>${this._metaHtml(meta)}<div>${parts.length ? `Connected to ${esc(listed(parts.flatMap((p) => p.split(" and "))))}.` : "Not connected to anything."}</div></div>
      ${place ? `<button class="btn outlined" data-action="area" data-id="${esc(place.key)}" data-entity="${n.col === "light" ? esc(n.key) : ""}">${place.set || place.behind ? "Change area" : "Set area"}</button>` : ""}
      ${n.col === "light" ? `<button class="btn outlined" ${this._openAdd({ ids: [n.key] })}>Add to group</button>` : ""}
      ${n.board && !n.board.url ? "" : n.board ? `<a class="btn accent" href="${esc(n.board.url)}" data-action="navigate">Open ${n.board.kind === "dashboard" ? "view" : "screen editor"}</a>` : `<button class="btn accent" data-action="open" data-kind="${n.scene ? "scene" : n.col}" data-id="${esc(n.key)}">Open details</button>`}</div>`;
  }

  _leftHtml() {
    const chips = Object.entries(LEFT_TYPES).map(([key, text]) => {
      const on = !this._hiddenLeft.includes(key);
      return `<button class="chip${on ? " on" : ""}" data-action="left" data-value="${key}" aria-pressed="${on}">${on ? icon(ICONS.check) : ""}${icon(ICONS[key === "automation" ? "robot" : key])}${text}</button>`;
    });
    return `<div class="chips" role="group" aria-label="Show">
      <span class="muted">Show</span>${chips.join("")}</div>`;
  }

  // What the start page shows for a selection. The bar above has what the user can do with the item.
  _viewHtml() {
    const choices = Object.entries(VIEWS).map(([key, [text]]) => `<button class="${this._viewed === key ? "on" : ""}" data-action="view" data-value="${key}" aria-pressed="${this._viewed === key}">${text}</button>`);
    return `<div class="seg" role="group" aria-label="When you select an item">${choices.join("")}</div><button class="btn plain" data-action="clear">Clear selection</button>`;
  }

  // "3 lights", "2 switches", "3 lights and 2 switches"
  _counted(entityIds) {
    const count = (domain) => entityIds.filter((id) => id.startsWith(`${domain}.`)).length;
    const parts = Object.keys(DOMAINS).filter(count).map((d) => plural(count(d), d));
    const others = entityIds.length - count("light") - count("switch");
    return [...parts, others && plural(others, "other")].filter(Boolean).join(" and ") || "No members";
  }

  // The suggested groups that show: not if the user hides all the remotes and automations that they are for.
  _ideasNow(map) {
    const ideas = this._ideas().filter((s) => !s.dismissed);
    if (!map.controls.some((n) => n.hide && !n.board)) return ideas;
    const shown = map.controls.filter((n) => !n.hide && !n.board && !n.old && !n.off);
    return ideas.filter((s) => s.screens || shown.some((n) => s.uses.some((u) => u.entity_id === n.key) || s.members.some((m) => n.targets.includes(m.entity_id))));
  }

  // The items that show now, by area; a suggested group is in the area of its members.
  _areaBlocks(map) {
    const blocks = new Map();
    const at = (name) => blocks.get(name) || blocks.set(name, { control: [], group: [], light: [], ideas: [], others: [] }).get(name);
    for (const { col } of COLS) for (const n of this._shown(map, col)) at(n.section)[col].push(n);
    for (const n of this._others(map)) at(n.section).others.push(n);
    if (!this._fewer())
      for (const s of this._ideasNow(map)) {
        const areas = new Set(s.members.map((m) => this._areaName(this._areaOf(m.entity_id))));
        at((areas.size === 1 && [...areas][0]) || NO_AREA).ideas.push(s);
      }
    // from all connections, so a selection or a search does not move the areas
    const areaOf = (key) => map.all.get(key).section;
    const links = map.edges.filter((e) => !e.board).map((e) => [areaOf(e.a), areaOf(e.b)]);
    const names = [...new Set([...links.flat(), ...blocks.keys()])];
    // the page is drawn for each new state, so sort only after a change of the connections
    const key = JSON.stringify([names, links]);
    if (this._near?.key !== key) this._near = { key, order: nearOrder(names, links) };
    return this._near.order.filter((name) => blocks.has(name)).map((name) => [name, blocks.get(name)]);
  }

  // One block for each area, with all types; below them what belongs to no block.
  _colsHtml(map) {
    const focused = this._narrow && this._sel;
    const own = map.all.get(this._sel)?.col;
    const path = this._sel ? this._path(map.edges, this._sel) : null;
    // the groups and the scenes have one column, but a scene is connected to a group
    const mixed = own === "group" && [this._sel, ...path.near].some((key) => map.all.get(key).scene);
    const cols = COLS.map((c, n) => ({ ...c, n })).filter((c) => !focused || c.col !== own || mixed);
    const blocks = this._areaBlocks(map);
    if (path) path.only = map.all.get(this._sel).only;
    const card = (n) => this._cardHtml(n, path, focused ? this._how(map, path, this._sel, n) : null);
    const html = blocks.map(([name, b]) => {
      const lists = cols.map(({ col, title, n }) => {
        const part = (text, nodes, more = "") => (nodes.length || more ? `<h3 class="section">${text}</h3><div class="items">${nodes.map(card).join("")}${more}</div>` : "");
        if (col === "group") {
          const ideas = b.ideas.map((s) => this._ideaHtml(s)).join("");
          return `<div data-col="${n}">${part("Groups", b.group.filter((x) => !x.scene), ideas)}${part("Scenes", b.group.filter((x) => x.scene))}</div>`;
        }
        if (col === "control") {
          return `<div data-col="${n}">${part(title, b.control.filter((x) => !x.board))}${part("Dashboards and screens", b.control.filter((x) => x.board))}</div>`;
        }
        const cards = b[col].map(card).join("");
        const others = this._othersHtml(name, b.others, path);
        return `<div data-col="${n}">${cards || others ? `<h3 class="section">${title}</h3>` : ""}${cards ? `<div class="items">${cards}</div>` : ""}${others}</div>`;
      });
      // a phone leaves out the type of the selected item
      if (!lists.some((l) => l.includes("<h3"))) return "";
      return `<section class="area-block" aria-label="${esc(name)}"><div class="area-head"><h2>${esc(name)}</h2><span class="muted">${esc(this._blockFacts(b))}</span></div><div class="area-cols">${lists.join("")}</div></section>`;
    });
    const only = this._fewer();
    const more = cols.map(({ col, title, empty, none }) => {
      const hides = col === "control" && this._hiddenLeft.some((x) => x !== "scene");
      const text = hides || blocks.some(([, b]) => b[col].length || (col === "group" && b.ideas.length)) ? "" : only && !this._search.trim() ? (focused ? none : "") : this._search.trim() ? "No results found. Try changing the search." : empty;
      const extra = only ? "" : col === "control" ? this._offHtml(map) + this._oldHtml(map) + this._zhaHtml() : col === "group" ? this._dismissedHtml() : this._notLightsHtml();
      return `<div>${text ? `<h3 class="section">${title}</h3><p class="muted none">${text}</p>` : ""}${extra}</div>`;
    });
    return `${html.join("")}<div class="area-more"><div class="area-cols">${more.join("")}</div></div>`;
  }

  // "2 remotes · 1 automation · 3 groups · 4 lights"
  _blockFacts({ control, group, light }) {
    const remotes = control.filter((n) => n.remote).length;
    const kinds = [...new Set(control.filter((n) => !n.remote).map((n) => n.what))].map((what) => plural(control.filter((n) => n.what === what).length, /^(deCONZ|Tessera)/.test(what) ? what : what.toLowerCase()));
    return [remotes && plural(remotes, "remote"), ...kinds, group.some((n) => !n.scene) && plural(group.filter((n) => !n.scene).length, "group"), group.some((n) => n.scene) && plural(group.filter((n) => n.scene).length, "scene"), light.length && this._counted(light.map((n) => n.key)).replace(" and ", " · ")].filter(Boolean).join(" · ");
  }

  _connectionOf(key) {
    const known = CONNECTIONS[key];
    if (known) return { label: known[0], shape: known[1] };
    return { label: this._hass?.localize?.(`component.${key}.title`) || PROTOCOLS[key] || this._integration(key), shape: "puzzle" };
  }

  _connectionHtml(key) {
    const { label, shape } = this._connectionOf(key);
    return `<span class="conn" role="img" aria-label="${esc(label)}" title="${esc(label)}">${icon(ICONS[shape])}</span>`;
  }

  // On a card: one icon for all dashboards, one for all Tessera screens. The page of the item names them too.
  _screensHtml(screens = []) {
    const marks = Object.keys(SCREENS).map((kind) => {
      const on = screens.filter((s) => s.screen.kind === kind);
      if (!on.length) return "";
      const names = on.map(({ screen, places }) => screen.name + (kind === "dashboard" ? ` (${places.map((p) => p.name).join(", ")})` : this._screenGone(screen) ? " (unavailable)" : ""));
      const label = `${SCREENS[kind]}: ${names.join(", ")}`;
      const shape = on.every((s) => this._screenGone(s.screen)) ? crossedOut(ICONS[kind]) : icon(ICONS[kind]);
      return `<span class="conn" role="img" aria-label="${esc(label)}" title="${esc(label)}">${shape}</span>`;
    });
    return marks.some(Boolean) ? `<span class="conns screens">${marks.join("")}</span>` : "";
  }

  // On the page of a group, light or switch: each dashboard and screen that has it, or a group that it is in.
  _alsoOnHtml(entityId, groups = []) {
    const rows = new Map();
    for (const [id, group] of [[entityId, ""], ...groups.map((g) => [g.entity_id, g.name])])
      for (const { screen, places } of this._screensOf(id)) {
        const row = rows.get(screen.id) || { screen, url: places[0].url || screen.url, lines: [] };
        row.lines.push((group ? `Group ${group}: ` : "") + listed(places.map((p) => p.name)));
        rows.set(screen.id, row);
      }
    if (!rows.size) return "";
    const order = Object.keys(SCREENS);
    const html = [...rows.values()]
      .sort((a, b) => order.indexOf(a.screen.kind) - order.indexOf(b.screen.kind) || this._screenGone(a.screen) - this._screenGone(b.screen) || a.screen.name.localeCompare(b.screen.name))
      .map(({ screen, url, lines }) => {
        const shape = this._screenGone(screen) ? crossedOut(ICONS[screen.kind]) : icon(ICONS[screen.kind]);
        const body = `${shape}<span class="m-name">${this._which(SCREENS[screen.kind], screen.name)}${this._screenGone(screen) ? '<span class="line sub">Unavailable</span>' : ""}</span><span class="m-state">${lines.map((l) => `<span class="sub">${esc(l)}</span>`).join("")}</span>`;
        return url ? `<a class="member" href="${esc(url)}" data-action="navigate">${body}${icon(ICONS.next)}</a>` : `<div class="member">${body}</div>`;
      });
    return `<div><h3>Also on</h3>${html.join("")}</div>`;
  }

  _cardHtml(n, path, how) {
    const mark = !path ? "" : n.key === this._sel ? " sel" : path.near.has(n.key) ? " near" : " dim";
    const type = n.plug ? AS_LIGHT : n.what;
    const what = n.gone ? `${type}, unavailable` : type;
    const sub = (text, kind = "") => `<span class="sub">${kind}<span>${esc(text)}</span></span>`;
    const tip = (shape, text, quiet = "") => `<span class="tip${quiet && " unused"}">${shape}<span>${text}</span></span>`;
    const name = `<span class="name" title="${esc(n.name)}">${esc(n.name)}</span>`;
    const conns = `<span class="conns">${n.connections.map((c) => this._connectionHtml(c)).join("")}</span>`;
    const lines = how ? how.map((text) => sub(text)).join("") : "";
    let body;
    let small = "";
    if (n.col === "light") {
      // two lines, or only the first one: the name and the screens; the hints
      const direct = (shape, label, quiet = "") => `<span class="tip${quiet}" role="img" aria-label="${label}, without a group" title="${label}, without a group">${icon(shape)}<span>Direct</span></span>`;
      const hints = how
        ? ""
        : [n.gone && sub("Unavailable"), n.direct && direct(ICONS.remote, "Direct remote"), n.automated && direct(ICONS.robot, "Direct automation", " unused"), n.asLight && `<span class="tip">${icon(ICONS.light)}<span>Can be a light</span></span>`].filter(Boolean).join("");
      const screens = this._screensHtml(n.screens);
      body = `<span class="text"><span class="row">${name}${screens}</span>${lines}${hints ? `<span class="row"><span class="hints">${hints}</span></span>` : ""}</span>`;
      small = ` light${hints || lines ? "" : " one"}`;
    } else {
      let line = lines;
      // a scene of another system says so, because only that system can change it
      if (!how && n.scene) line = sub(this._counted(n.leaves) + (n.count ? ` · ${plural(n.count, "control")}` : ""), n.scene.source === "homeassistant" ? "" : `<span class="kind from">${esc(this._sceneSource(n.scene))}</span>`);
      else if (!how && n.col === "group") line = sub(this._counted(n.leaves) + (n.count ? ` · ${plural(n.count, "control")}` : ""), n.kind ? `<span class="kind ${n.kind}">${KINDS[n.kind].label}</span>` : "");
      else if (!how) {
        // the lines and the page of the item show what it controls
        const words = [n.board?.of, n.gone && "Unavailable", !n.targets.length && !n.starts.length && !n.scenes.length && "No use found"].filter(Boolean).join(" · ");
        line = words && sub(words);
        if (!line) small = " one";
      }
      const some = !how && path?.only?.get(n.key);
      if (some) line += sub(`Only ${some.name}`);
      const hints = how ? "" : n.scene ? (n.repair ? `<span class="tip warn">${icon(ICONS.warning)}<span>Needs repair</span></span>` : "") + (n.partly ? tip(icon(ICONS.info), "Hybrid group recommended") : "") + (n.noArea ? tip(icon(ICONS.area), "No area set") : "") : (n.missing ? tip(icon(ICONS.info), `${plural(n.missing, "member")} not found`) : "") + (n.part ? tip(this._connectionHtml(this._connection(n.part.entity_id)), `With ${n.part.name}`) : "") + (n.faster ? tip(icon(ICONS.info), "Can be faster") : "") + (n.wrap ? tip(icon(ICONS.info), "Hybrid group recommended") : "") + (n.stray ? tip(icon(ICONS.info), "Native group still used") : "") + (n.canBeOwn ? tip(icon(ICONS.info), "Can be a Group Manager group") : "") + (n.col === "group" && !n.count ? tip(crossedOut(ICONS.remote), "No remote or automation", true) : "");
      body = `<span class="text">${name}${line}${hints}</span><span class="side">${this._screensHtml(n.screens)}</span>`;
    }
    const shape = `<span class="what${n.gone ? " gone" : ""}" role="img" aria-label="${esc(what)}" title="${esc(what)}">${n.gone ? crossedOut(ICONS[n.icon]) : n.plug ? plugLight() : icon(ICONS[n.icon])}</span>`;
    // groups and remotes: the connection is the icon; the others have it small beside their icon
    const many = n.connections.length > 1;
    const mainIcon = !n.connections.length
      ? shape
      : !n.gone && ((n.col === "group" && !n.scene) || n.remote)
        ? `<span class="types${many ? " many" : ""}" role="group" aria-label="${esc(what)}">${conns}</span>`
        : `<span class="kinds">${shape}${conns}</span>`;
    return `<div class="item${mark}${small}" data-key="${esc(n.key)}"><button data-action="pick" data-id="${esc(n.key)}" aria-pressed="${n.key === this._sel}">
      ${mainIcon}
      ${body}</button></div>`;
  }

  _usedFor(n) {
    const starts = (n.remote?.uses || []).filter((u) => u.control).map((u) => u.control.name);
    const names = [...new Set([...n.targets.map((id) => this._name(id)), ...n.scenes.map((id) => this._name(id)), ...starts])];
    return names.length ? this._short(names) : "No use found";
  }

  _short(names) {
    return listed(names.length > 3 ? [...names.slice(0, 2), `${names.length - 2} more`] : names);
  }

  _offButton(count) {
    return `<button class="btn plain" data-action="off-too" aria-expanded="${!!this._offToo}">${this._offToo ? "Hide" : "Show"} ${plural(count, "automation")} that ${count === 1 ? "is" : "are"} off</button>`;
  }

  // the automations that are off, on request
  _offHtml(map) {
    const off = map.controls.filter((n) => n.off);
    if (!off.length) return "";
    const card = (n) => `<div class="item"><button data-action="open" data-kind="control" data-id="${esc(n.key)}"><span class="what">${icon(ICONS.robot)}</span><span class="text"><span class="name">${esc(n.name)}</span><span class="sub">Off</span></span></button></div>`;
    return `<div>${this._offButton(off.length)}${this._offToo ? `<div class="items">${off.map(card).join("")}</div>` : ""}</div>`;
  }

  // the remotes that are gone, on request
  _oldHtml(map) {
    const old = map.controls.filter((n) => n.old);
    if (!old.length) return "";
    return `<button class="btn plain" data-action="old-too" aria-expanded="${!!this._oldToo}">${this._oldToo ? "Hide" : "Show"} ${plural(old.length, "old remote")}</button>${
      this._oldToo
        ? `<div class="items">${old
            .map((n) => `<div class="item"><button data-action="open" data-kind="control" data-id="${esc(n.key)}"><span class="what">${icon(ICONS.remote)}</span><span class="text"><span class="name">${esc(n.name)}</span><span class="sub">${esc(this._usedFor(n))}</span></span></button></div>`)
            .join("")}</div>`
        : ""
    }`;
  }

  _ideaHtml(s) {
    const existing = this._existing(s);
    const fit = existing || s.dismissed ? null : this._fits(s);
    const how = s.follow ? `Through ${this._usedBy(s)}` : s.by ? `${s.dismissed ? "Direct" : "Suggested group · direct"} control by ${listed(s.by)}` : s.screens ? `${s.dismissed ? "Separate" : "Suggested group · separate"} tiles on ${this._usedBy(s)}` : `${s.dismissed ? "Switched" : "Suggested group · switched"} together by ${this._usedBy(s)}`;
    const name = this._suggestionName(s);
    return `<div class="item idea" data-idea="${esc(s.id)}"><span class="name">${esc(name)}</span>
      <span class="sub">${esc(existing ? `${existing.name} has the same members` : how)}</span>${
        s.dismissed ? "" : `<button class="icon-btn" data-action="dismiss" data-id="${esc(s.id)}" aria-label="${esc(`Dismiss the suggestion for ${name}`)}" title="Dismiss">${icon(ICONS.close)}</button>`
      }
      <div class="actions">${
        fit
          ? `<button class="btn outlined" ${this._openAdd(fit)}>Add to ${esc(this._fitName(fit))}</button>${s.follow ? "" : `<button class="btn plain" data-action="create-suggested" data-id="${esc(s.id)}">Create new group</button>`}`
          : ""
      }<button class="btn plain" data-action="open" data-kind="suggestion" data-id="${esc(s.id)}">Open details</button>${
        fit
          ? ""
          : existing || s.dismissed
            ? ""
            : `<button class="btn outlined" data-action="create-suggested" data-id="${esc(s.id)}">Create group</button>`
      }</div></div>`;
  }

  _dismissedHtml() {
    const dismissed = this._ideas().filter((s) => s.dismissed);
    if (!dismissed.length) return "";
    return `<button class="btn plain" data-action="dismissed-too" aria-expanded="${this._dismissedToo}">${this._dismissedToo ? "Hide" : "Show"} dismissed suggestions (${dismissed.length})</button>${
      this._dismissedToo ? `<div class="items">${dismissed.map((s) => this._ideaHtml(s)).join("")}</div>` : ""
    }`;
  }

  // The lines are drawn after the cards, because the cards have different heights.
  _watchBoard() {
    if (this._sizes || typeof ResizeObserver === "undefined") return;
    const board = this.shadowRoot?.querySelector(".board");
    if (!board) return;
    this._sizes = new ResizeObserver(() => this._drawLines());
    this._sizes.observe(board);
  }

  _drawLines() {
    const board = this.shadowRoot?.querySelector(".board");
    if (!board) return;
    const boxes = new Map();
    let lines = [];
    const links = this._links || [];
    if (!this._narrow && links.length) {
      const blocks = [...board.querySelectorAll(".area-block")];
      const cols = blocks.length ? [...blocks[0].querySelectorAll("[data-col]")] : [];
      const gap = cols.length === 3 ? cols[1].offsetLeft - cols[0].offsetLeft - cols[0].offsetWidth : 0;
      // lists that are below each other, or too near, have no lines
      if (gap >= 60 && cols[2].offsetLeft > cols[1].offsetLeft) {
        const ideas = new Map(this._ideas().map((s) => [s.id, s]));
        blocks.forEach((block, area) => {
          for (const list of block.querySelectorAll("[data-col]"))
            for (const n of list.querySelectorAll("[data-key]")) boxes.set(n.dataset.key, { area, col: Number(list.dataset.col), x: n.offsetLeft, y: n.offsetTop, w: n.offsetWidth, h: n.offsetHeight });
          for (const n of block.querySelectorAll("[data-idea]")) {
            const s = ideas.get(n.dataset.idea);
            if (s && !s.dismissed) boxes.set(`idea:${s.id}`, { area, col: 1, takes: (l) => this._takes(s, l), x: n.offsetLeft, y: n.offsetTop, w: n.offsetWidth, h: n.offsetHeight });
          }
        });
        lines = linePaths(links, boxes);
      }
    }
    const html = lines.map((l) => `<path class="${l.cls}" d="${l.d}"></path>`).join("");
    const svg = board.querySelector(".lines");
    if (svg._html !== html) {
      svg._html = html;
      svg.innerHTML = html;
    }
    this.shadowRoot.querySelector(".legend").hidden = !lines.length;
    this.shadowRoot.querySelector(".for-direct").hidden = !links.some((l) => l.direct);
    this.shadowRoot.querySelector(".for-link").hidden = !links.some((l) => l.link);
  }

  // ---- the pages of one item ----

  _pageHtml() {
    if (!this._data || this._error) return this._notLoaded();
    const { kind, id } = this._page;
    if (kind === "group") return this._detailHtml(id);
    if (kind === "light") return this._state(id) ? this._lightHtml(id) : GONE;
    if (kind === "suggestion") return this._suggestionHtml(id);
    if (kind === "as-light" || kind === "as-switch") return this._changeHtml(kind, id);
    if (kind === "use-group") return this._useGroupHtml(id);
    if (kind === "delete-group") return this._deleteHtml(id);
    if (kind === "own-group") return this._ownHtml(id);
    if (kind === "add-to") return this._addHtml(id);
    if (kind === "areas") return this._areasHtml();
    if (kind === "lights") return this._lampsHtml();
    if (LAMP_PAGES.includes(kind)) return this._lampHtml(kind, id);
    if (kind === "scene") return this._sceneHtml(id);
    if (kind === "repair-scene") return this._repairHtml(id);
    const node = this._controlNodes().find((n) => n.key === id);
    if (!node) return GONE;
    return node.remote ? this._remoteHtml(node) : this._automationHtml(node);
  }

  // The first line of an item, on its page and in the bar of the start page: the entity ID and the
  // area as links, the type, the connection, and the groups in a group. For the three below:
  // [texts, entity ID, area link, groups].
  _groupMeta(g) {
    const place = g.entity_id ? this._areaPlace(g.entity_id) : null;
    return [[(SOURCES[g.source] || { label: g.source }).label, !place && (this._areaName(g.area_id) || NO_AREA), this._factsOf(g).protocols.join(" + ")], g.entity_id, this._areaLink(place), g.members.map((m) => this._groupOf(m.entity_id)).filter(Boolean)];
  }

  _lightMeta(entityId) {
    const place = this._areaPlace(entityId);
    return [[!place && NO_AREA, this._connectionOf(this._connection(entityId)).label, this._switchOf(entityId) && AS_LIGHT], entityId, this._areaLink(place, entityId)];
  }

  _controlMeta(node) {
    if (node.board) return [[node.what, ...(node.board.of ? [node.words, node.section] : [listed(this._placesOn(node).map((p) => p.name))])], node.board.entity_id, this._areaLink(this._placeOf(node))];
    const x = node.remote;
    const area = this._areaLink(this._placeOf(node));
    if (!x) return [[node.what], node.controls[0].entity_id, area];
    const day = x.read_at ? new Date(x.read_at).toLocaleDateString(this._hass?.locale?.language || undefined, { dateStyle: "medium" }) : "";
    return [["Remote", INTEGRATIONS[x.kind]?.label, ...node.connections.map((c) => this._connectionOf(c).label), day && `Read on ${day}`], "", area];
  }

  _metaHtml([texts, entityId, area, groups = []]) {
    const id = entityId ? `<button class="link" data-action="more-info" data-entity="${esc(entityId)}">${esc(entityId)}</button> · ` : "";
    const inside = groups.map((g) => `<button class="link" ${this._open("group", g.id)}>${esc(g.name)}</button>`);
    return `<div class="muted meta">${id}${area ? `${area} · ` : ""}${esc(texts.filter(Boolean).join(" · "))}${inside.length ? ` · Contains ${inside.join(", ")}` : ""}</div>`;
  }

  _head(name, meta, toggle = "") {
    return `<div class="d-head"><div class="d-title"><h2>${esc(name)}</h2>${this._metaHtml(meta)}</div>${toggle}</div>`;
  }

  // "Group › Kitchen": what it is, and which one
  _which(what, name) {
    return `<span class="which"><span class="sub">${esc(what)}</span> › <span class="name">${esc(name)}</span></span>`;
  }

  // A row that opens an item: what happens on the left, which item on the right.
  _useRow(lines, what, name, open) {
    const body = `<span class="m-name">${lines.map((l) => (typeof l === "string" ? `<span class="line">${esc(l)}</span>` : `<span class="line press"><span class="muted">${esc(l.press)}</span><span>${esc(l.text)}</span></span>`)).join("")}</span>${this._which(what, name)}`;
    return open ? `<button class="member" ${open}>${body}${icon(ICONS.next)}</button>` : `<div class="member">${body}</div>`;
  }

  _open(kind, id) {
    return `data-action="open" data-kind="${kind}" data-id="${esc(id)}"`;
  }

  // a light, switch, or group that something controls
  _targetRow(entityId, lines) {
    const group = this._groupOf(entityId);
    if (group) return this._useRow(lines, "Group", group.name, this._open("group", group.id));
    const what = capital(DOMAINS[entityId.split(".")[0]]?.one || "entity");
    return this._useRow(lines, what, this._name(entityId), this._state(entityId) ? this._open("light", entityId) : `data-action="more-info" data-entity="${esc(entityId)}"`);
  }

  _reaches(targets) {
    const leaves = [...this._walk([...new Set(targets)]).leaves];
    if (!leaves.length) return "";
    const names = leaves.map((id) => this._name(id)).sort((a, b) => a.localeCompare(b));
    return `<div><h3>Reaches ${esc(this._counted(leaves))}</h3><p class="muted">${esc(listed(names))}.</p></div>`;
  }

  // One remote: each button, and below it what the button does.
  _remoteHtml(node) {
    const x = node.remote;
    const row = (u) => {
      if (!u.control) return this._targetRow(u.target, this._presses(u.parts));
      const what = CONTROLS[u.control.kind].label;
      const text = `starts this ${what.toLowerCase()}`;
      return this._useRow([PRESSES[u.press] ? { press: PRESSES[u.press], text } : capital(text)], what, u.control.name, this._open("control", this._controlKey(u.control)));
    };
    const starts = [...new Set(x.uses.filter((u) => u.control).map((u) => u.control.name))];
    const alone = node.byDevice && node.targets.length + node.scenes.length > 0;
    const box = !x.uses.length && !x.scenes.length || x.warning
      ? ""
      : alone
        ? `<div class="kind-box native"><strong>Works without Home Assistant</strong><div>${esc(INTEGRATIONS[x.kind].sender)} sends its commands directly to the lights.${starts.length ? ` Only ${esc(listed(starts))} ${starts.length === 1 ? "needs" : "need"} Home Assistant.` : ""}</div></div>`
        : '<div class="kind-box software"><strong>Needs Home Assistant</strong><div>Home Assistant receives each press and sends the commands.</div></div>';
    const where = INTEGRATIONS[x.kind]?.where;
    const place = this._areaPlace("", x.device_id);
    return `${this._head(x.name, this._controlMeta(node))}
      ${x.warning ? "" : this._areaBox(place)}
      ${x.warning ? alertBox("warning", "", "This remote is gone, but its settings are still there. You can delete them.") : box}
      ${node.gone ? alertBox("warning", "This remote is unavailable", "Home Assistant cannot reach it. Press a button on the remote. If it stays unavailable, replace the battery.") : ""}
      ${x.buttons.size ? "" : '<p class="muted">Group Manager found nothing that this remote controls.</p>'}
      <div class="two">${[...x.buttons]
        .map(([button, uses]) => `<div><h3>${esc(button || (x.buttons.size > 1 ? "Other" : "Controls"))}</h3>${uses.map(row).join("") + this._activates(x.scenes.filter((s) => s.part === button)) || '<p class="muted">No use found.</p>'}</div>`)
        .join("")}${this._reaches(this._alsoScenes(node))}</div>
      <div class="actions">${x.edit_url ? `<a class="btn outlined" href="${esc(x.edit_url)}" data-action="navigate">Edit in ${esc(where || "Home Assistant")}</a>` : where ? `<span class="muted">Change the buttons in ${esc(where)}.</span>` : ""}</div>`;
  }

  // An automation, a script, or a rule in deCONZ that no button starts.
  _automationHtml(node) {
    const [c] = node.controls;
    const remotes = new Map(this._remotes().map((x) => [x.id, x]));
    const started = c.triggers.map((t) => {
      const how = [t.part, PRESSES[t.press]?.toLowerCase()].filter(Boolean).join(", ");
      return this._useRow([how ? capital(how) : ""].filter(Boolean), t.remote ? "Remote" : "Device", t.name, t.remote ? this._open("control", this._remoteOf(t, remotes)) : "");
    });
    const does = node.controls.flatMap((x) => Object.entries(x.does).map(([id, parts]) => this._targetRow(id, this._does(parts))).concat(this._activates(Object.entries(x.scenes || {}).map(([id, parts]) => ({ id, parts })))));
    const edit = c.edit_url
      ? `<a class="btn outlined" href="${esc(c.edit_url)}" data-action="navigate">Edit ${esc(node.what.toLowerCase())}</a>`
      : c.entity_id
        ? `<button class="btn outlined" data-action="more-info" data-entity="${esc(c.entity_id)}">Show ${esc(node.what.toLowerCase())}</button>`
        : `<span class="muted">Change this rule in ${esc(INTEGRATIONS[c.kind]?.where)}.</span>`;
    const place = this._placeOf(node);
    return `${this._head(c.name, this._controlMeta(node))}
      ${this._areaBox(place)}
      ${node.off ? alertBox("info", "This automation is off", "It controls nothing until you turn it on.") : ""}
      ${node.controls.some((x) => !x.certain) ? alertBox("info", "", "Can also control other lights. The targets are selected when it runs.") : ""}
      <div class="two">${started.length ? `<div><h3>Started by</h3>${started.join("")}</div>` : ""}
      <div><h3>What it does</h3>${does.join("")}</div>${this._reaches(this._alsoScenes(node))}</div>
      <div class="actions">${edit}</div>`;
  }

  // the scenes that a button or an automation activates
  _activates(scenes) {
    return scenes.map(({ id, parts }) => this._useRow(this._presses(parts), this._sceneWhat(this._sceneOf(id)), this._name(id), this._sceneOf(id) ? this._open("scene", id) : `data-action="more-info" data-entity="${esc(id)}"`)).join("");
  }

  // the targets, and the lights of the scenes
  _alsoScenes(node) {
    return [...node.targets, ...node.scenes.flatMap((id) => (this._sceneOf(id)?.lights || []).filter((l) => l.problem !== "missing").map((l) => l.entity_id))];
  }

  _sceneMeta(s) {
    const place = this._areaPlace(s.id);
    return [[`${this._sceneSource(s)} scene`, !place && (this._areaName(s.area_id) || NO_AREA)], s.id, this._areaLink(place)];
  }

  // The setting in words, with a sample of the color
  _settingHtml(l) {
    const words = settingWords(l);
    return `<span class="m-state setting">${l.state === "on" && l.rgb ? `<span class="swatch" style="background:rgb(${l.rgb.map(Number).join(",")})"></span>` : ""}<span>${esc(words)}</span></span>`;
  }

  // One scene: how each light looks, and what activates it.
  _sceneHtml(id) {
    const s = this._sceneOf(id);
    if (!s) return GONE;
    const place = this._areaPlace(id);
    const [missing, tones, unset] = this._brokenIn(s);
    const own = s.source === "homeassistant";
    const where = INTEGRATIONS[s.source]?.where || this._sceneSource(s);
    const row = (l) => {
      const group = this._groupOf(l.entity_id);
      const gone = l.problem === "missing";
      const what = group ? "Group" : capital(DOMAINS[l.entity_id.split(".")[0]]?.one || l.entity_id.split(".")[0].replaceAll("_", " "));
      const lines = [
        gone && `${l.entity_id} does not exist any more`,
        l.problem === "no_setting" && "Not set: it was not available when the scene was saved",
        l.old_tone && !gone && "The white tone is not set, because the scene is old",
        group && s.known && !gone && `All lamps of ${group.name} get this setting`,
      ].filter(Boolean);
      const text = `<span class="m-name">${this._which(what, l.name)}${lines.map((x) => `<span class="line sub">${esc(x)}</span>`).join("")}</span>${DOMAINS[l.entity_id.split(".")[0]] ? this._settingHtml(l) : `<span class="m-state">${esc(capital(String(l.state)))}</span>`}`;
      if (gone) return `<div class="member">${text}</div>`;
      const open = group ? this._open("group", group.id) : DOMAINS[l.entity_id.split(".")[0]] && this._state(l.entity_id) ? this._open("light", l.entity_id) : `data-action="more-info" data-entity="${esc(l.entity_id)}"`;
      return `<button class="member" ${open}>${text}${icon(ICONS.next)}</button>`;
    };
    let broken = "";
    const overlaps = this._overlapsIn(s);
    if (missing.length + tones.length + unset.length + overlaps.length) {
      const text = [
        missing.length && `${listed(missing.map((l) => l.name))} ${missing.length === 1 ? "does" : "do"} not exist any more.`,
        tones.length && `The white tone of ${listed(tones.map((l) => l.name))} is saved in an old form, and Home Assistant does not set it.`,
        unset.length && `${listed(unset.map((l) => l.name))} ${unset.length === 1 ? "has" : "have"} no setting.`,
        ...overlaps.map((o) => `${o.group.name} contains ${listed(o.inside.map((l) => l.name))}, and the scene sets both at the same time. The result can be different each time.`),
        !s.key && "This scene is not in the editor of Home Assistant. Change it where it was made.",
      ].filter(Boolean).join(" ");
      broken = alertBox("warning", "This scene needs repair", text, s.key ? `<button class="btn outlined" ${this._open("repair-scene", s.id)}>Repair scene</button>` : "");
    }
    const groups = s.key ? s.lights.filter((l) => !l.problem && this._groupOf(l.entity_id)) : [];
    const parts = this._partsIn(s);
    const wholePage = (x) => this._open("repair-scene", `${s.id}|${x.part.entity_id}|${x.whole.entity_id}`);
    const advice = parts.filter((x) => !x.dismissed).map((x) => alertBox(
      "info",
      `Use ${x.whole.name} in this scene?`,
      `The scene sets only ${x.part.name}, which is a part of ${x.whole.name}. It does not change ${listed(x.others.map((e) => this._name(e)))}. You see a preview first.`,
      `<div class="alert-actions"><button class="btn outlined" ${wholePage(x)}>Show preview</button><button class="btn plain" data-action="dismiss-part" data-id="${esc(`${s.id}|${x.part.entity_id}`)}">Dismiss</button></div>`,
    )).join("");
    const controls = (this._controlsOf(id).direct || []).filter((c) => this._controlsNow(c));
    const byRow = (c) => this._useRow(this._does(c.scenes[id]), this._hasButtons(c) ? "Remote" : isRemote(c) ? INTEGRATIONS[c.kind].rule : CONTROLS[c.kind].label, c.name, this._open("control", this._controlKey(c)));
    const group = s.group && this._groupOf(s.group);
    return `${this._head(s.name, this._sceneMeta(s), `<button class="btn outlined" data-action="activate" data-entity="${esc(id)}">Activate</button>`)}
      ${this._areaBox(place)}${broken}${advice}
      <div class="two"><div class="stack">
      <div><h3>${s.known ? "What it sets" : "Lights"}</h3>${s.known ? "" : `<p class="muted">The settings are in ${esc(where)}. Group Manager cannot show how each light looks.</p>`}${s.lights.map(row).join("") || '<p class="muted">No lights found.</p>'}${groups.map((l) => `<button class="btn plain" ${this._open("repair-scene", `${s.id}|${l.entity_id}`)}>Set each lamp of ${esc(l.name)} separately</button>`).join("")}${parts.filter((x) => x.dismissed).map((x) => `<button class="btn plain" ${wholePage(x)}>Use ${esc(x.whole.name)}</button>`).join("")}</div>
      ${s.others.length ? `<div><h3>Also sets</h3>${s.others.map(row).join("")}</div>` : ""}</div>
      <div class="stack"><div><h3>Activated by</h3>${controls.map(byRow).join("") || '<p class="muted">No remote or automation found.</p>'}<p class="muted">To use it on a button, select the scene in the settings of the remote, or in an automation.</p></div>
      ${this._alsoOnHtml(id)}${group ? `<div><h3>Belongs to</h3>${this._useRow([], "Group", group.name, this._open("group", group.id))}</div>` : ""}</div></div>
      <div class="actions">${s.undo ? `<button class="btn plain" data-action="undo-repair" data-id="${esc(id)}">Undo the last change</button>` : ""}${s.edit_url ? `<a class="btn outlined" href="${esc(s.edit_url)}" data-action="navigate">Edit in Home Assistant</a>` : `<span class="muted">${own ? "This scene is in a YAML file, or an automation makes it." : `Change this scene in ${esc(where)}.`}</span>`}</div>`;
  }

  // On the page of a light, switch or group: the scenes that set it, also through a group.
  _inScenesHtml(entityId, groups = []) {
    this._index();
    const rows = [[entityId, ""], ...groups.map((g) => [g.entity_id, g.name])].flatMap(([id, through]) => (this._inScenes.get(id) || []).map(({ scene, light }) => ({ scene, light, through })));
    if (!rows.length) return "";
    rows.sort((a, b) => a.scene.name.localeCompare(b.scene.name));
    return `<div><h3>In scenes</h3>${rows
      .map(({ scene, light, through }) => `<button class="member" ${this._open("scene", scene.id)}><span class="m-name">${this._which(this._sceneWhat(scene), scene.name)}${through ? `<span class="line sub">Through the group ${esc(through)}</span>` : ""}</span>${this._settingHtml(light)}${icon(ICONS.next)}</button>`)
      .join("")}</div>`;
  }

  // ---- repair a scene ----

  // id: the scene; "|" with a group whose lamps get a setting of their own; and "|" with the hybrid
  // group that takes the place of this group
  _repairTitle(id) {
    return ["Repair", "Set each lamp", "Use the hybrid group"][id.split("|").length - 1];
  }

  _sceneSend(step, message) {
    return this._hass.connection.sendMessagePromise({ type: "group_manager/scene", step, ...message });
  }

  // what the user selected; an entity without a choice stays as it is
  _repairAsk(c) {
    const over = Object.entries(c.over);
    const removed = over.filter(([, how]) => how === "group").flatMap(([group]) => c.overlaps.find((o) => o.group.entity_id === group).inside.map((l) => [l.entity_id, ""]));
    const split = new Set([...c.split, ...over.filter(([, how]) => how === "split").map(([group]) => group)]);
    return { scene: c.scene, choices: { ...Object.fromEntries(removed), ...Object.fromEntries(Object.entries(c.choices).filter(([, v]) => v !== KEEP)), ...Object.fromEntries(c.wholes) }, split: [...split] };
  }

  async _loadRepair(id) {
    const [scene, group, whole] = id.split("|");
    const c = { kind: "repair-scene", id, scene, phase: "loading", review: null, choices: {}, wholes: new Map(whole ? [[group, whole]] : []), split: new Set(group && !whole ? [group] : []), overlaps: this._overlapsIn(this._sceneOf(scene)), over: {}, open: new Set(), error: "", notice: "", asked: 0 };
    this._change = c;
    for (const o of c.overlaps) {
      c.over[o.group.entity_id] = o.same && !c.split.has(o.group.entity_id) ? "group" : "split";
      c.split.delete(o.group.entity_id);
    }
    try {
      c.review = await this._sceneSend("preview", this._repairAsk(c));
      c.choices = Object.fromEntries(c.review.problems.map((p) => [p.entity_id, p.proposal || KEEP]));
      if (c.review.problems.some((p) => p.proposal)) c.review = await this._sceneSend("preview", this._repairAsk(c));
    } catch (err) {
      c.error = reason(err);
    }
    c.phase = "review";
    if (this._change === c) this._renderLive();
  }

  // The preview after a choice. The answer to an older question does not count.
  async _pickRepair(change) {
    const c = this._change;
    if (c?.kind !== "repair-scene" || c.phase !== "review") return;
    change(c);
    const asked = ++c.asked;
    c.waiting = true;
    this._renderLive();
    let result;
    try {
      result = { review: await this._sceneSend("preview", this._repairAsk(c)), error: "" };
    } catch (err) {
      result = { error: reason(err) };
    }
    if (asked !== c.asked) return;
    Object.assign(c, result, { waiting: false });
    if (this._change === c) this._renderLive();
  }

  // The lights and switches that can take the place of one that is gone, by area.
  _repairOptions(c, p) {
    const now = c.choices[p.entity_id];
    const used = new Set([...Object.entries(c.choices).filter(([id]) => id !== p.entity_id).map(([, v]) => v), ...(this._sceneOf(c.scene)?.lights || []).map((l) => l.entity_id)]);
    const option = (value, text) => `<option value="${esc(value)}" ${value === now ? "selected" : ""}>${esc(text)}</option>`;
    let lights = "";
    if (p.light) {
      const areas = new Map();
      for (const l of this._lights()) if (!used.has(l.entity_id) && l.entity_id !== p.proposal) areas.set(l.area || NO_AREA, [...(areas.get(l.area || NO_AREA) || []), l]);
      lights = `${p.proposal ? `<optgroup label="Same name">${option(p.proposal, `${this._name(p.proposal)} (${p.proposal})`)}</optgroup>` : ""}${[...areas]
        .sort(([a], [b]) => areaOrder(a, b))
        .map(([area, list]) => `<optgroup label="${esc(area)}">${list.sort((a, b) => a.name.localeCompare(b.name)).map((l) => option(l.entity_id, l.name)).join("")}</optgroup>`)
        .join("")}`;
    }
    return `${option(KEEP, p.light ? "Select a light" : "Leave it in the scene")}${option("", "Remove from the scene")}${lights}`;
  }

  _repairHtml(id) {
    const s = this._sceneOf(id.split("|")[0]);
    if (!s) return GONE;
    if (this._change?.kind !== "repair-scene" || this._change.id !== id) this._loadRepair(id);
    const c = this._change;
    const title = `<div class="d-head"><div class="d-title"><h2>${id.includes("|") ? this._repairTitle(id) : "Repair scene"}: ${esc(s.name)}</h2></div></div>`;
    if (!c.review) return title + (c.error ? alertBox("error", "Could not read the scene", c.error, '<button class="btn plain" data-action="reload-repair">Try again</button>') : '<p class="muted" role="status">Reading the scene…</p>');
    const { problems, groups, tones, lost, item, empty } = c.review;
    const busy = c.phase !== "review";
    const saved = new Map([...s.lights, ...s.others].map((l) => [l.entity_id, l]));
    const open = problems.filter((p) => c.choices[p.entity_id] === KEEP);
    const why = (p) => {
      if (p.problem === "no_setting") return "It was not available when the scene was saved, so the scene does not set it.";
      if (!p.light) return `${p.entity_id} does not exist any more.`;
      return `${p.entity_id} does not exist any more.${p.proposal && c.choices[p.entity_id] === p.proposal ? " A light with the same name exists. Check that it is the correct one." : ""}`;
    };
    const fix = (p) => {
      const to = c.choices[p.entity_id];
      const less = lost[to];
      const l = saved.get(p.entity_id);
      return `<div class="fix"><div class="h-row"><strong>${esc(p.name)}</strong>${p.light && l ? this._settingHtml(l) : ""}</div><p class="muted">${esc(why(p))}</p>
        <label class="field">${p.light ? "Replace with" : "What to do"}<select data-action="repair-pick" data-repair="${esc(p.entity_id)}" ${busy ? "disabled" : ""}>${this._repairOptions(c, p)}</select></label>
        ${to && to !== KEEP && less ? `<p class="sub">${esc(`The scene leaves out ${listed(less.map((x) => LOST[x] || x))}, because this light does not support it.`)}</p>` : ""}</div>`;
    };
    const choice = (g) => {
      const on = c.split.has(g.entity_id);
      return `<label class="check"><input type="checkbox" data-action="repair-split" data-id="${esc(g.entity_id)}" ${on ? "checked" : ""} ${busy ? "disabled" : ""}><span>Set each lamp of ${esc(g.name)} separately<span class="line sub">${esc(`${listed(g.lamps.map((x) => this._name(x)))} get the setting that the group has now. Then you can change each lamp in the scene editor.`)}</span></span></label>`;
    };
    const twice = (o) => {
      const names = listed(o.inside.map((l) => l.name));
      const id = o.group.entity_id;
      const option = (value, text) => `<option value="${value}" ${c.over[id] === value ? "selected" : ""}>${esc(text)}</option>`;
      return `<div class="fix"><strong>${esc(o.group.name)} and ${esc(names)}</strong><p class="muted">${esc(`${o.group.name} contains ${names}. ${o.same ? "Both have the same setting." : "The scene sets both at the same time, and the result can be different each time."}`)}</p>
        ${[o.group, ...o.inside].map((l) => `<div class="h-row"><span>${esc(l.name)}</span>${this._settingHtml(l)}</div>`).join("")}
        <label class="field">What to do<select data-action="repair-pick" data-over="${esc(id)}" ${busy ? "disabled" : ""}>${option("split", `Keep the setting of ${names}`)}${option("group", `Use the setting of ${o.group.name}`)}${option(KEEP, "Leave it as it is")}</select></label></div>`;
    };
    const parts = this._partsIn(s);
    const wholeChoice = (x) => `<label class="check"><input type="checkbox" data-action="repair-whole" data-id="${esc(x.part.entity_id)}" data-entity="${esc(x.whole.entity_id)}" ${c.wholes.has(x.part.entity_id) ? "checked" : ""} ${busy ? "disabled" : ""}><span>Use ${esc(x.whole.name)} in place of ${esc(x.part.name)}<span class="line sub">${esc(`The scene then also sets ${listed(x.others.map((e) => this._name(e)))}, as far as they support it.`)}</span></span></label>`;
    const single = groups.filter((g) => !(g.entity_id in c.over));
    // a lamp of a divided group that cannot do it all
    const short = Object.entries(lost).filter(([e]) => !Object.values(c.choices).includes(e));
    const results = [
      ...problems.filter((p) => c.choices[p.entity_id] !== KEEP).map((p) => (c.choices[p.entity_id] ? `${p.name} is replaced with ${this._name(c.choices[p.entity_id]) === p.name ? c.choices[p.entity_id] : this._name(c.choices[p.entity_id])}.` : `${p.name} is removed.`)),
      ...parts.filter((x) => c.wholes.has(x.part.entity_id)).map((x) => `${x.part.name} is replaced with ${x.whole.name}. The scene then also sets ${listed(x.others.map((e) => this._name(e)))}.`),
      ...c.overlaps.filter((o) => c.over[o.group.entity_id] !== KEEP).map((o) => (c.over[o.group.entity_id] === "group" ? `${listed(o.inside.map((l) => l.name))} ${o.inside.length === 1 ? "gets" : "get"} the setting of ${o.group.name}, and no setting of ${o.inside.length === 1 ? "its" : "their"} own.` : `${listed(o.inside.map((l) => l.name))} ${o.inside.length === 1 ? "keeps its" : "keep their"} own setting. The other lamps of ${o.group.name} each get the setting that the group has now.`)),
      tones.length && `${listed(tones.map((x) => this._name(x)))} ${tones.length === 1 ? "gets its" : "get their"} saved white tone again.`,
      ...groups.filter((g) => c.split.has(g.entity_id)).map((g) => `${plural(g.lamps.length, "lamp")} of ${g.name} ${g.lamps.length === 1 ? "has" : "have"} a setting of ${g.lamps.length === 1 ? "its" : "their"} own. The scene looks the same.`),
      ...short.map(([e, list]) => `${this._name(e)} does not get ${listed(list.map((x) => LOST[x] || x))}: it does not support this.`),
      item.change && open.length && `${listed(open.map((p) => p.name))} ${open.length === 1 ? "stays" : "stay"} as now.`,
    ].filter(Boolean);
    const none = item.change && !Object.keys(item.after.entities || {}).length;
    const head = (c.notice ? alertBox("warning", "", c.notice) : "") + (c.error ? alertBox("error", "The scene did not change", c.error) : "") + (empty ? alertBox("warning", "No entity of this scene exists any more", "Select other lights, or delete the scene in Home Assistant.", s.edit_url ? `<a class="btn plain" href="${esc(s.edit_url)}" data-action="navigate">Open in Home Assistant</a>` : "") : "");
    const sum = none ? "A scene without an entity is not possible." : item.change ? `1 scene will change. ${UNDO}` : "Nothing is selected.";
    return `${title}<div aria-live="polite">${head}</div>
      <div class="two"><div class="stack">${problems.length + c.overlaps.length ? `<div><h3>What to repair</h3>${problems.map(fix).join("")}${c.overlaps.map(twice).join("")}${open.length > 1 ? '<button class="btn plain" data-action="repair-rest">Remove all that have no replacement</button>' : ""}</div>` : ""}
      ${single.length ? `<div><h3>${single.length === 1 ? "Group" : "Groups"} in this scene</h3>${single.map((g) => parts.filter((x) => x.part.entity_id === g.entity_id).map(wholeChoice).join("") + choice(g)).join("")}</div>` : ""}</div>
      <div class="stack"><div><h3>What changes</h3>${results.length && item.change ? rowsHtml(results) : '<p class="muted">Nothing yet.</p>'}${item.change ? this._diffHtml(item, {}, "repair") : ""}</div></div></div>
      ${this._foot(sum, `<button class="btn plain" data-action="back">Cancel</button><button class="btn accent" data-action="run-repair" ${busy || c.waiting || !item.change || none ? "disabled" : ""}>${c.phase === "saving" ? "Saving…" : "Change scene"}</button>`)}`;
  }

  async _runRepair(c) {
    if (this._change !== c || c.kind !== "repair-scene" || c.phase !== "review" || c.waiting) return;
    Object.assign(c, { phase: "saving", error: "", notice: "" });
    this._renderLive();
    try {
      const review = await this._sceneSend("preview", this._repairAsk(c));
      if (!same(review, c.review)) {
        Object.assign(c, { review, phase: "review", notice: "Something changed since you opened this page. Check it again." });
        this._renderLive();
        return;
      }
      await this._saveItem(await this._sceneSend("start", this._repairAsk(c)));
    } catch (err) {
      Object.assign(c, { phase: "review", error: reason(err) });
      if (this._change === c) this._renderLive();
      else this._toast(`Could not change the scene: ${reason(err)}`);
      return;
    }
    c.phase = "done";
    if (this._change === c) this._change = null; // with Forward, look again
    const { name } = c.review.item;
    if (this._page?.kind === "repair-scene" && this._page.id === c.id) this._toScene(c.scene);
    this._toast(`${name} changed`, () => this._revertScene(c.scene), () => this._sceneBack(c.review.item));
  }

  // From the change to the page of the scene, and not to the change again with Back
  _toScene(id) {
    const page = { kind: "scene", id };
    if (this._entry.steps && this._entry.prev === this._place({ page })) return this._back();
    this._go(() => {
      this._page = page;
      this._moved(0);
    }, true);
  }

  _sceneBack(item) {
    return [this._placesLine([{ ...item, before: item.after, after: item.before }], `${item.name} is again as it was`)];
  }

  // Undo, later on the page of the scene: first show what it does
  async _askRevert(id) {
    try {
      const item = await this._sceneSend("revert", { scene: id });
      this._askUndo(() => [this._placesLine([item], `${item.name} is again as it was`)], () => this._revertScene(id));
    } catch (err) {
      this._toast(`Could not undo the change: ${reason(err)}`);
    }
  }

  async _revertScene(id) {
    try {
      await this._saveItem(await this._sceneSend("revert", { scene: id }));
      this._toast("Change undone");
    } catch (err) {
      this._toast(`Could not undo the change: ${reason(err)}`);
    }
  }

  _lightHtml(entityId) {
    const l = this._light(entityId);
    const { one } = DOMAINS[entityId.split(".")[0]];
    const groups = l.controls.through.map((t) => t.group);
    const remotes = this._directs().get(entityId);
    const by = remotes || this._automated().get(entityId);
    const idea = by && this._directIdeas().find((s) => s.members.some((m) => m.entity_id === entityId));
    const advice = by && !idea?.dismissed
      ? alertBox(
          "info",
          ...this._directAdvice({ remote: !!remotes, by, domain: entityId.split(".")[0], members: [entityId] }),
          `<div class="alert-actions"><button class="btn plain" data-action="create-for" data-id="${esc(entityId)}">Create group</button>${idea ? `<button class="btn plain" data-action="dismiss" data-id="${esc(idea.id)}">Dismiss</button>` : ""}</div>`,
        )
      : "";
    const row = (g) => `<button class="member" ${this._open("group", g.id)}><span class="m-name">${this._which("Group", g.name)}</span><span class="m-state sub">${KINDS[this._factsOf(g).kind].label}</span>${icon(ICONS.next)}</button>`;
    const place = this._areaPlace(entityId);
    return `${this._head(l.name, this._lightMeta(entityId), this._toggle(l))}
      ${this._areaBox(place, entityId)}${this._asLightHtml(entityId)}${advice}
      <div class="two"><div class="stack">${this._controlsHtml(entityId, one, l.controls)}${this._inScenesHtml(entityId, groups)}${this._alsoOnHtml(entityId, groups)}</div>
      <div class="stack"><div><h3>In ${plural(groups.length, "group")}</h3>${groups.length ? groups.map(row).join("") : `<p class="muted">This ${one} is not in a group.</p>`}<button class="btn plain" ${this._openAdd({ ids: [entityId] })}>Add to group</button></div></div></div>
      <div class="actions"><button class="btn outlined" data-action="more-info" data-entity="${esc(entityId)}">Open ${one} settings</button><button class="btn outlined" ${this._open("replace-light", `${entityId}|`)}>Replace</button><button class="btn outlined" ${this._open("swap-lights", `${entityId}|`)}>Swap IDs</button></div>`;
  }

  // What controls a light or a group: by itself, then through each group it is in.
  _controlsHtml(entityId, what, { direct, through } = this._controlsOf(entityId)) {
    const now = (controls) => controls.filter((c) => this._controlsNow(c));
    const rows = (controls, id) => controls.map((c) => this._controlRow(c, id)).join("");
    const outer = through.filter((t) => now(t.controls).length);
    const only = (which) =>
      [{ id: entityId, controls: direct }, ...through.map((t) => ({ id: t.group.entity_id, controls: t.controls }))]
        .map((t) => ({ ...t, controls: t.controls.filter(which) }))
        .filter((t) => t.controls.length);
    const number = (list) => new Set(list.flatMap((t) => t.controls.map((c) => c.id))).size;
    const old = only((c) => c.warning);
    const count = number(old);
    const off = only((c) => !c.warning && this._isOff(c.entity_id));
    return `<div><h3>Controlled by</h3>
      ${now(direct).length ? rows(now(direct), entityId) : `<p class="muted">${outer.length ? `Nothing controls only this ${what}.` : `No remote or automation found for this ${what}.`}</p>`}
      ${off.length ? `<div>${this._offButton(number(off))}${this._offToo ? `<p class="muted">These automations control nothing until you turn them on.</p>${off.map((t) => rows(t.controls, t.id)).join("")}` : ""}</div>` : ""}
      ${
        count
          ? `<button class="btn plain" data-action="old-too" aria-expanded="${!!this._oldToo}">${this._oldToo ? "Hide" : "Show"} ${plural(count, "old remote")}</button>${
              this._oldToo
                ? `<p class="muted">These remotes are gone, but their settings are still there. You can delete them.</p>${old.map((t) => rows(t.controls, t.id)).join("")}`
                : ""
            }`
          : ""
      }</div>
      ${outer
        .map(
          ({ group, controls }) => `<div><h3>Together with <button class="link" ${this._open("group", group.id)}>${esc(group.name)}</button></h3>
        ${rows(now(controls), group.entity_id)}</div>`,
        )
        .join("")}`;
  }

  // what is done, in words: "turn on and off, dim up and down"
  _words(does) {
    return does
      .filter((w) => w !== "off" || !does.includes("on"))
      .map((w) => (w === "on" && does.includes("off") ? "turn on and off" : DOES[w] || w))
      .join(", ");
  }

  // One line for each press of one button
  _presses(parts) {
    return parts
      .map(({ press, does }) => ({ press: PRESSES[press], text: this._words(does) }))
      .filter((l) => l.text)
      .map((l) => (l.press ? l : capital(l.text)));
  }

  // One line for each button: "Button 1 · Press: turn on · Hold: brighten"
  _does(parts) {
    const lines = new Map();
    for (const { part, press, does } of parts) {
      const text = this._words(does);
      const line = lines.get(part) || [];
      if (text) line.push(PRESSES[press] ? `${PRESSES[press]}: ${text}` : capital(text));
      lines.set(part, line);
    }
    return [...lines].map(([part, line]) => [part, ...line].filter(Boolean).join(" · ")).filter(Boolean);
  }

  _controlRow(c, entityId) {
    // a remote that controls the native part of the group
    const part = !c.does[entityId] && this._partOf(this._groupOf(entityId));
    const what = this._hasButtons(c) ? "Remote" : isRemote(c) ? INTEGRATIONS[c.kind].rule : CONTROLS[c.kind].label;
    return this._useRow([...this._does(c.does[entityId] || c.does[part?.entity_id] || []), ...(part ? [`Through ${part.name}.${this._groupOf(entityId).members.length > 1 ? " The other lights follow." : ""}`] : []), ...(c.certain ? [] : ["Can also control other lights"])], what, c.name, this._open("control", this._controlKey(c)));
  }

  // ZHA does not know the bindings of its remotes: ask one, while it is awake.
  _zhaHtml() {
    // a device can keep its ZHA identifier after ZHA is removed
    if (!this._hass?.config?.components?.includes("zha")) return "";
    const devices = Object.values(this._hass?.devices || {})
      .filter((d) => (d.identifiers || []).some(([domain]) => domain === "zha"))
      .map((d) => ({ id: d.id, name: d.name_by_user || d.name || d.id }))
      .sort((a, b) => a.name.localeCompare(b.name));
    if (!devices.length) return "";
    const { device, reading, result } = this._zha;
    return `<h3 class="section">ZHA remotes</h3><div class="item zha">
      <p>To see what a remote controls directly, select it and read its bindings.</p>
      <label class="field">Remote<select data-zha="device" ${reading ? "disabled" : ""}><option value="">Select a remote</option>${devices
        .map((d) => `<option value="${esc(d.id)}" ${d.id === device ? "selected" : ""}>${esc(d.name)}</option>`)
        .join("")}</select></label>
      <div aria-live="polite">${reading ? "<p>Press a button on the remote now to wake it.</p>" : result ? alertBox(result.type, "", result.text) : ""}</div>
      <div class="actions"><button class="btn outlined" data-action="read-bindings" ${reading || !device ? "disabled" : ""}>${reading ? "Reading…" : "Read bindings"}</button></div></div>`;
  }

  async _readBindings() {
    const { device } = this._zha;
    if (!device || this._zha.reading) return;
    this._zha = { device, reading: true, result: null };
    this._renderLive();
    let result;
    try {
      const { targets } = await this._hass.connection.sendMessagePromise({ type: "group_manager/zha/read_bindings", device_id: device });
      result = {
        type: "info",
        text: targets ? `The remote controls ${targets === 1 ? "1 entity" : `${targets} entities`} without Home Assistant.` : "The remote controls no light, switch, or group directly.",
      };
    } catch (err) {
      result = { type: "error", text: `Could not read the bindings. ${err?.message || err}` };
    }
    this._zha = { device, reading: false, result };
    this._renderLive();
  }

  // "2 automations", "1 automation and 1 script"
  _usedBy(s) {
    if (s.screens) return listed([...new Set(s.screens.map((x) => x.name))]);
    const scripts = s.uses.filter((u) => u.entity_id.startsWith("script.")).length;
    const automations = s.uses.length - scripts;
    return listed([automations && plural(automations, "automation"), scripts && plural(scripts, "script")].filter(Boolean));
  }

  // What the same automations also control, but a group of this domain cannot contain.
  _alsoControls(s) {
    const [other] = Object.keys(DOMAINS).filter((d) => d !== s.domain);
    const of = s.uses.map((u) => new Set((this._data.controls || []).filter((c) => c.entity_id === u.entity_id && c.certain).flatMap((c) => Object.keys(c.does))));
    const ids = [...(of[0] || [])].filter((id) => id.startsWith(`${other}.`) && of.every((set) => set.has(id)));
    if (!ids.length) return "";
    const what = ["automation", "script"].filter((d) => s.uses.some((u) => u.entity_id.startsWith(`${d}.`)));
    const who = s.uses.length === 1 ? `This ${what[0]}` : `These ${what.map((d) => `${d}s`).join(" and ")}`;
    const names = listed(ids.map((id) => this._name(id)));
    const all = [...ids, ...s.members.map((m) => m.entity_id)];
    return alertBox(
      "info",
      `${who} also ${s.uses.length === 1 ? "controls" : "control"} ${plural(ids.length, DOMAINS[other].one)}`,
      `${names}. You can have all of them in one light group.`,
      `<button class="btn plain" data-action="create-for" data-id="${esc(all.join(","))}">Create one group</button>`,
    );
  }

  // ---- show a switch as a light ----

  // The switches that something controls and that can be lights, the ones used with lights first.
  _asLights(dismissed = false) {
    return (this._data?.show_as?.switches || []).filter((x) => x.dismissed === dismissed && this._state(x.entity_id));
  }

  // The switches that the user does not want as lights. The others have a mark on their card.
  _notLightsHtml() {
    const no = this._asLights(true);
    if (!no.length) return "";
    const open = this._noLightsToo;
    const card = (x) => `<div class="item idea"><span class="name">${esc(this._name(x.entity_id))}</span><div class="actions"><button class="btn plain" ${this._open("light", x.entity_id)}>Open details</button></div></div>`;
    return `<button class="btn plain" data-action="no-lights-too" aria-expanded="${open}">${open ? "Hide" : "Show"} dismissed switches (${no.length})</button>${open ? `<div class="items">${no.map(card).join("")}</div>` : ""}`;
  }

  // On the page of a light or switch: what it can be, or what it is shown as.
  _asLightHtml(entityId) {
    const can = (this._data?.show_as?.switches || []).find((x) => x.entity_id === entityId);
    const dismiss = (text) => `<button class="btn plain" data-action="dismiss-light" data-id="${esc(entityId)}">${text}</button>`;
    if (can?.dismissed) return `<div class="alert-actions">${dismiss("Suggest as a light again")}</div>`;
    if (can)
      return alertBox(
        "info",
        "Is a lamp connected to this switch?",
        "Show it as a light. Then dashboards and voice assistants use it as a light. Group Manager shows you where the switch is used, and can use the light there. For a light group this is not necessary: it can also contain a switch.",
        `<div class="alert-actions"><button class="btn outlined" ${this._open("as-light", entityId)}>Show as light</button>${dismiss("Dismiss")}</div>`,
      );
    const shown = (this._data?.show_as?.lights || []).find((x) => x.entity_id === entityId || x.switch === entityId);
    if (!shown) return "";
    if (shown.switch === entityId)
      return alertBox("info", "This switch is shown as a light", `${this._name(shown.entity_id)} switches it.`, `<button class="btn plain" ${this._open("light", shown.entity_id)}>Show ${esc(this._name(shown.entity_id))}</button>`);
    return alertBox(
      "info",
      "This light is a switch",
      shown.record ? `It replaced ${shown.switch}.` : `Home Assistant shows ${shown.switch} as this light. To stop this, change “Show as” in its settings.`,
      shown.record
        ? `<button class="btn plain" ${this._open("as-switch", shown.record)}>Show as switch</button>`
        : `<button class="btn plain" ${this._open("as-light", shown.switch)}>Find uses of the switch</button>`,
    );
  }

  _changeName() {
    const names = (this._change?.review?.switches || []).map((x) => x.name);
    return names.length ? this._short(names) : "";
  }

  _send(step, message = {}) {
    return this._hass.connection.sendMessagePromise({ type: `group_manager/show_as/${step}`, ...message });
  }

  // What the page is about: the switches and the selected groups, or a record for the way back.
  _subject(c) {
    return c.back ? { record: c.id } : { switches: c.id.split(","), groups: c.groups };
  }

  // phase: loading, review, saving or done. progress: what happened with each item, by its key.
  async _loadChange(kind, id) {
    const c = { kind, id, back: kind === "as-switch", groups: [], phase: "loading", review: null, open: new Set(), progress: {}, result: null, error: "", notice: "" };
    this._change = c;
    try {
      c.review = await this._send("preview", this._subject(c));
      const whole = c.back ? [] : c.review.groups.filter((g) => !g.nested).map((g) => g.entry_id);
      if (whole.length) {
        const review = await this._send("preview", { switches: id.split(","), groups: whole });
        Object.assign(c, { review, groups: whole });
      }
    } catch (err) {
      c.error = reason(err);
    }
    c.phase = "review";
    if (this._change === c) this._renderLive();
  }

  async _selectGroup(entryId, selected) {
    const c = this._change;
    const groups = selected ? [...c.groups, entryId] : c.groups.filter((g) => g !== entryId);
    c.phase = "loading";
    this._renderLive();
    try {
      c.review = await this._send("preview", { switches: c.id.split(","), groups });
      Object.assign(c, { groups, error: "" });
    } catch (err) {
      c.error = reason(err);
    }
    c.phase = "review";
    if (this._change === c) this._renderLive();
  }

  // in a few words, beside the button of the page
  _changeSum(c) {
    const count = c.review.items.filter((i) => i.change).length;
    const one = c.review.switches.length === 1;
    return `${count ? `${plural(count, "place")} will change.` : "No other place will change."} ${c.back ? `The ${one ? "light is" : "lights are"} removed when nothing uses ${one ? "it" : "them"}.` : "You can go back later."}`;
  }

  // check: the user saw the review, so stop if something is different now
  async _runChange(check) {
    const c = this._change;
    if (!c || c.phase === "saving") return;
    Object.assign(c, { phase: "saving", progress: {}, error: "", notice: "", result: null });
    this._renderLive();
    try {
      if (check) {
        const review = await this._send("preview", this._subject(c));
        if (!same(review, c.review)) {
          Object.assign(c, { review, phase: "review", notice: "Something changed since you opened this page. Check the list again." });
          this._renderLive();
          return;
        }
      }
      const { record, items } = await this._send("start", this._subject(c));
      c.items = items;
      c.record = record;
      for (const item of items.filter((i) => i.change)) {
        const key = `${item.kind}:${item.key}`;
        c.progress[key] = { state: "saving" };
        this._renderLive();
        try {
          await this._saveItem(item);
          c.progress[key] = { state: "saved" };
        } catch (err) {
          c.progress[key] = { state: "failed", text: reason(err) };
        }
      }
      c.result = await this._send("finish", c.back ? { record, back: true } : { record });
    } catch (err) {
      c.error = reason(err);
    }
    c.phase = "done";
    this._renderLive();
    const names = this._short(c.review.switches.map((x) => x.name));
    if (c.error || this._failed(c).length || (c.back && c.result.left.length)) {
      // the page says what, if it is still open
      if (this._page?.id !== c.id) this._toast(`Could not change every use of ${names}. Open its page and try again.`);
    } else {
      const one = c.review.switches.length === 1;
      if (c.back) this._toast(`${names} ${one ? "is a switch" : "are switches"} again`);
      else this._toast(`${names} ${one ? "is now a light" : "are now lights"}`, () => this._undoChange(c), () => this._backLines(c));
    }
  }

  async _undoChange(done) {
    if (this._change?.phase === "saving") return;
    const c = { ...done, kind: "as-switch", id: done.record, back: true, phase: "review", review: { ...done.review, items: [] }, progress: {}, result: null };
    this._change = c;
    if (this._page?.kind === "as-light") this._go(() => (this._page = { kind: "as-switch", id: done.record }), true);
    await this._runChange(false);
  }

  _failed(c) {
    return Object.values(c.progress).filter((p) => p.state === "failed");
  }

  // Save through the editor of Home Assistant, only if it is still what the backend read.
  async _saveItem(item) {
    const unchanged = (now) => {
      if (!same(now, item.before)) throw new Error("It changed a moment ago. Try again.");
    };
    if (item.kind === "dashboard") {
      const url_path = item.key || null;
      unchanged(await this._hass.connection.sendMessagePromise({ type: "lovelace/config", url_path, force: false }));
      return this._hass.connection.sendMessagePromise({ type: "lovelace/config/save", url_path, config: item.after });
    }
    const path = `config/${item.kind}/config/${encodeURIComponent(item.key)}`;
    unchanged(await this._hass.callApi("GET", path));
    return this._hass.callApi("POST", path, item.after);
  }

  _whyLeft(item, back) {
    const why = Object.keys(LEFT).filter((n) => item.notes.includes(n)).map((n) => LEFT[n]);
    if (why.length) return why;
    if (item.kind === "group") return [back ? "Remove the light from this group." : "The switch stays in this group and continues to work there."];
    if (item.kind === "integration") return ["Change its settings."];
    if (item.kind === "energy") return ["Select the new entity in the energy settings."];
    return ["It is in a YAML file. Change it there."];
  }

  // An automation in a list, by its id in the editor or its entity ID: is it off?
  _offItem(item) {
    if (item.kind !== "automation") return false;
    const states = this._hass?.states || {};
    if (this._offIds?.states !== states) {
      const off = Object.entries(states).filter(([id]) => this._isOff(id));
      this._offIds = { states, ids: new Set(off.flatMap(([id, s]) => [id, String(s.attributes?.id ?? id)])) };
    }
    return this._offIds.ids.has(String(item.key));
  }

  _itemRow(item, lines, state = "") {
    const note = this._offItem(item) ? "This automation is off." : item.gone ? "This remote does not exist any more. Open IKEA BILRESA, and delete its settings." : "";
    const all = note ? [note, ...lines] : lines;
    const body = `<span class="m-name">${this._which(PLACES[item.kind], item.name)}${all.map((l) => `<span class="line sub">${esc(l)}</span>`).join("")}</span>${state}`;
    return item.url ? `<a class="member" href="${esc(item.url)}" data-action="navigate">${body}${icon(ICONS.next)}</a>` : `<div class="member">${body}</div>`;
  }

  // ---- what only the user can change: remotes of IKEA BILRESA, and Tessera screens ----

  // The places with steps, as they are for this page now.
  _hand(c) {
    const items = (c.kind === "add-to" ? c.use?.items : c.items || c.review?.items) || [];
    // the new group can have a different ID than in the preview
    const made = c.kind === "add-to" && c.made && this._groupById(c.made)?.entity_id;
    return items.filter((i) => i.steps?.length).map((i) => (made ? { ...i, steps: i.steps.map((x) => ({ ...x, new: made })) } : i));
  }

  // once: a light that is new here needs a group, so that this is the last change.
  _stepText(item, step, once = false) {
    const group = once && /^(light|switch)\./.test(step.new) && !this._groupOf(step.new) && !/^(light|switch)\.group_/.test(step.new);
    const which = (id) => (this._name(id) === id ? id : `${this._name(id)} (${id})`);
    return `${(item.kind === "bilresa" && TARGETS[step.place]) || step.place}: change ${which(step.old)} to ${group ? "a group with " : ""}${which(step.new)}`;
  }

  async _askHand(items) {
    const places = items.map(({ kind, key, steps }) => ({ kind, key, steps }));
    return this._hass.connection.sendMessagePromise({ type: "group_manager/by_hand/check", places });
  }

  async _checkHand(c) {
    const items = this._hand(c);
    c.checking = true;
    this._renderLive();
    try {
      const states = await this._askHand(items);
      c.checked = Object.fromEntries(items.map((i, n) => [`${i.kind}:${i.key}`, states[n]]));
      c.checkError = "";
    } catch (err) {
      c.checkError = reason(err);
    }
    c.checking = false;
    if (this._change === c) this._renderLive();
  }

  // The places to change, each with the steps and a link. They open in a new tab, so this page stays.
  _leftRows(list, c, lines, once = true) {
    const hand = new Map(this._hand(c).map((i) => [`${i.kind}:${i.key}`, i]));
    return list
      .map((item) => {
        const key = `${item.kind}:${item.key}`;
        const i = hand.get(key);
        if (!i) return this._itemRow(item, lines(item));
        const app = HAND_APPS[i.kind];
        const step = (x, n) => {
          const state = c.checked?.[key]?.[n];
          return `<div class="hand-step"><span>${esc(this._stepText(i, x, once))}</span>${state ? `<span class="m-state${state === "done" ? "" : " bad"}">${HAND_STATES[state]}</span>` : ""}</div>`;
        };
        return `<div class="place hand"><div class="member"><span class="m-name">${this._which(PLACES[i.kind], i.name)}</span>${i.url ? `<a class="btn outlined" href="${esc(i.url)}" target="_blank" rel="noopener" aria-label="${esc(`Open ${app}: ${i.name}`)}">Open ${app}</a>` : `<span class="m-state sub">Open the ${app} app</span>`}</div>${i.steps.map(step).join("")}</div>`;
      })
      .join("");
  }

  // Below the places: why to select a group, and the check.
  _handFoot(c, once = true) {
    const hand = this._hand(c);
    if (!hand.length) return "";
    const states = Object.values(c.checked || {}).flat();
    const count = (x) => states.filter((y) => y === x).length;
    const open = count("open");
    const result = c.checkError
      ? alertBox("error", "Could not verify the changes", c.checkError)
      : !states.length || c.checking
        ? ""
        : open
          ? alertBox("warning", `${plural(open, "change")} not done yet`, "Make the change, save it, and select Verify again.")
          : count("unknown")
            ? alertBox("warning", "Could not check everything", "Make sure that the remote or the screen still exists and that its integration or app runs.")
            : alertBox("info", "All of these changes are done", "");
    // the light that is new here can be in a group already
    const news = [...new Set(hand.flatMap((i) => i.steps.map((x) => x.new)))].filter((id) => /^(light|switch)\./.test(id) && !this._groupOf(id));
    const one = once && c.kind !== "add-to" && news.length === 1 ? news[0] : "";
    const groups = one ? (this._data?.groups || []).filter((g) => g.entity_id && g.members.some((m) => m.entity_id === one)) : [];
    const more = groups.some((g) => g.members.length > 1) ? " A group also controls its other members." : "";
    const hint = groups.length ? `<p>${esc(`${this._name(one)} is in ${listed(groups.map((g) => g.name))}.${more}`)}</p>` : "";
    const create = one && c.phase === "done" && !groups.some((g) => g.members.length === 1) ? `<button class="btn plain" data-action="create-for" data-id="${esc(one)}">Create group</button>` : "";
    return `<div class="hand-foot">${once ? `<p>${ONCE}</p>${hint}` : ""}<div aria-live="polite">${result}</div><div class="alert-actions">${create}<button class="btn outlined" data-action="check-hand" ${c.checking ? "disabled" : ""}>${c.checking ? "Verifying…" : "Verify"}</button></div></div>`;
  }

  _changeHtml(kind, id) {
    if (this._change?.kind !== kind || this._change.id !== id) this._loadChange(kind, id);
    const c = this._change;
    if (!c.review) return c.error ? alertBox("error", "Could not check where the switch is used", c.error, '<button class="btn plain" data-action="reload-change">Try again</button>') : '<p class="muted" role="status">Looking for each use…</p>';
    const { switches, groups } = c.review;
    const items = c.phase === "done" || c.phase === "saving" ? c.items || c.review.items : c.review.items;
    const one = switches.length === 1;
    const [from, to] = c.back ? ["light", "switch"] : ["switch", "light"];
    const change = items.filter((i) => i.change);
    const left = items.filter((i) => i.manual || i.notes.some((n) => LEFT[n]));
    const having = (note) => c.review.items.filter((i) => i.notes.includes(note));
    const states = { saving: "Saving…", saved: "Changed", failed: "Not changed" };
    const row = (item) => {
      const p = c.progress[`${item.kind}:${item.key}`];
      const lines = [item.notes.includes("template") && "Check this: it has a template.", p?.text].filter(Boolean);
      return `<div class="place">${this._itemRow(item, lines, p ? `<span class="m-state${p.state === "failed" ? " bad" : ""}">${states[p.state]}</span>` : "")}${this._diffHtml(item, c.review.names)}</div>`;
    };
    const part = (title, text, list, html) => (list.length ? `<div><h3>${title}</h3><p class="muted">${text}</p>${list.map(html).join("")}</div>` : "");
    const it = one ? "it" : "them";
    const uses = plural(switches.length, to).replace(/^\d+ /, "");
    const failed = this._failed(c);
    let head = "";
    let actions = "";
    if (c.phase === "done") {
      const kept = c.result?.kept_groups || [];
      if (c.error) head = alertBox("error", "The change stopped", `${c.error} What is not changed continues to work.`);
      else if (failed.length) head = alertBox("warning", `${plural(failed.length, "place")} did not change`, `${c.back ? "The light stays until nothing uses it." : `${failed.length === 1 ? "It still uses" : "They still use"} the switch, which continues to work.`} Try again, or change ${failed.length === 1 ? "it" : "them"} yourself.`);
      else if (c.back && c.result.left.length) head = alertBox("warning", `The ${one ? "light is" : "lights are"} still in use`, "Change the places below. Then try again.");
      else head = alertBox("info", `${this._changeName()} ${one ? `is ${c.back ? "a switch again" : "now a light"}` : `are ${c.back ? "switches again" : "now lights"}`}`, c.back ? "" : `You can now add ${it} to light groups.`);
      if (kept.length) head += alertBox("info", "", `${listed(kept)} ${kept.length === 1 ? "stays" : "stay"}, because something still uses ${kept.length === 1 ? "it" : "them"}.`);
      const lights = this._data?.show_as?.lights?.filter((x) => switches.some((w) => w.entity_id === x.switch)).map((x) => x.entity_id) || [];
      const again = c.error || failed.length || (c.back && c.result?.left.length);
      actions = `${!c.back && lights.length ? `<button class="btn plain" data-action="group-lights" data-id="${esc(lights.join(","))}">Create light group</button>` : ""}
        <button class="btn plain" data-action="back">Close</button>${again ? '<button class="btn accent" data-action="retry-change">Try again</button>' : ""}`;
    } else {
      const busy = c.phase !== "review";
      head = `${c.notice ? alertBox("warning", "", c.notice) : ""}${c.error ? alertBox("error", "", c.error) : ""}`;
      actions = `<button class="btn plain" data-action="back">Cancel</button><button class="btn accent" data-action="run-change" ${busy ? "disabled" : ""}>${c.phase === "saving" ? "Changing…" : `Show as ${to}`}</button>`;
    }
    const intro = c.back
      ? `<p>Group Manager uses the ${one ? "switch" : "switches"} again in the places below. Then it removes the ${one ? "light" : "lights"}.</p>`
      : `<p>Home Assistant makes a light for ${esc(listed(switches.map((x) => x.name)))} and hides the ${one ? "switch" : "switches"}. Group Manager then uses the ${one ? "light" : "lights"} in the places below.</p>`;
    const choice = (g) => `<label class="check"><input type="checkbox" data-as-group="${esc(g.entry_id)}" ${c.groups.includes(g.entry_id) ? "checked" : ""} ${g.nested || c.phase !== "review" ? "disabled" : ""}>
      <span>Convert the group ${esc(g.name)}<span class="line sub">${esc(g.nested ? "Not possible: it contains another group." : `A light group replaces it. All its switches become lights: ${listed(g.members)}.`)}</span></span></label>`;
    return `<div class="d-head"><div class="d-title"><h2>${c.back ? "Show as switch" : "Show as light"}: ${esc(this._changeName())}</h2></div></div>
      <div aria-live="polite">${head}</div>
      ${c.phase === "done" ? "" : intro}
      ${!c.back && groups.length && c.phase !== "done" ? `<div class="stack"><h3>In ${plural(groups.length, "switch group")}</h3><p class="muted">A switch group cannot contain lights.</p>${groups.map(choice).join("")}</div>` : ""}
      <div class="two"><div class="stack">
      ${change.length ? part(c.phase === "done" ? "Changes" : `Will use the ${uses}`, c.phase === "done" ? "" : "Group Manager changes these.", change, row) : `<div><h3>Will use the ${uses}</h3><p class="muted">No use of the ${from} found that Group Manager can change.</p></div>`}</div>
      <div class="stack">
      ${part("Change these yourself", c.back ? `Do this first. The ${one ? "light stays" : "lights stay"} while something uses ${it}.` : `They still use the ${from}, which is hidden but continues to work.`, left.length ? [left] : [], (list) => this._leftRows(list, c, (i) => this._whyLeft(i, c.back), !c.back) + this._handFoot(c, !c.back))}
      ${part(`Will not control ${it} any more`, `An action for ${to === "light" ? "switches" : "lights"} in an area, floor, label, or device does not include ${it} after the change.`, having("indirect"), (i) => this._itemRow(i, []))}
      ${part(`Will also control ${it}`, `An action for ${to === "light" ? "lights" : "switches"} in an area, floor, label, or device includes ${it} after the change.`, having("reached"), (i) => this._itemRow(i, []))}
      </div></div>
      ${this._foot(c.phase === "done" ? "" : this._changeSum(c), actions)}`;
  }

  // ---- the page Lights and switches ----

  // shows: a key of LAMP_VIEWS; picked: the dead ones to remove or to keep
  _newLamps() {
    return { shows: "problem", search: "", settings: false, picked: new Set(), data: null, error: "", loading: false, again: false };
  }

  _lampSend(step, message = {}) {
    return this._hass.connection.sendMessagePromise({ type: "group_manager/lights/change", step, ...message });
  }

  // Read the list, and once more if something changed in the meantime.
  async _loadLamps() {
    const s = (this._lamps ||= this._newLamps());
    if (s.loading) {
      s.again = true;
      return;
    }
    s.loading = true;
    do {
      s.again = false;
      try {
        s.data = await this._hass.connection.sendMessagePromise({ type: "group_manager/lights" });
        s.error = "";
      } catch (err) {
        s.error = reason(err);
      }
    } while (s.again);
    s.loading = false;
    this._keepPicked(s);
    if (this._page?.kind === "lights") this._renderLive();
  }

  _keepPicked(s) {
    const dead = new Set((s.data?.lights || []).filter((x) => x.state !== "ok").map((x) => x.entity_id));
    s.picked = new Set([...s.picked].filter((id) => dead.has(id)));
  }

  // "for 12 days", "since today"
  _sinceText(x) {
    if (!x.since) return "";
    const days = Math.floor((Date.now() - new Date(x.since)) / 864e5);
    if (days < 1) return "since today";
    return `for ${x.before ? "more than " : ""}${plural(days, "day")}`;
  }

  _usedText(uses) {
    const count = new Map();
    for (const u of uses) count.set(u.kind === "bilresa" ? "remote" : u.kind, (count.get(u.kind === "bilresa" ? "remote" : u.kind) || 0) + 1);
    return count.size ? `Used in ${listed([...count].map(([kind, n]) => plural(n, { tessera: "Tessera screen", energy: "energy dashboard" }[kind] || kind)))}` : "No use found";
  }

  _lampRow(x) {
    const s = this._lamps;
    const dead = x.state !== "ok";
    const state = { gone: "", orphan: "Its integration does not provide it any more", disabled: "Disabled in Home Assistant", unavailable: `Unavailable ${this._sinceText(x)}`, ok: "" }[x.state];
    const facts = [x.protocol && this._protocolLabel(x.protocol), this._areaName(x.area_id), state].filter(Boolean).join(" · ");
    const best = x.proposals[0];
    const button = (action, text, more = "", label = "") => `<button class="btn plain" data-action="${action}" data-id="${esc(x.entity_id)}" ${more} aria-label="${esc(`${label || text}: ${x.name}`)}">${text}</button>`;
    const open = (kind, id, text, label) => `<button class="btn plain" ${this._open(kind, id)} aria-label="${esc(`${label || text}: ${x.name}`)}">${text}</button>`;
    const uses = x.uses.length && s.open?.has(x.entity_id) ? `<div class="lamp-uses">${x.uses.map((u) => this._itemRow(u, [])).join("")}</div>` : "";
    const keep = x.state === "disabled" ? "" : x.keep ? button("lamp-keep", "Ask again", 'data-keep="no"') : dead && x.problem ? button("lamp-keep", x.state === "unavailable" ? "Still here" : "Ignore", 'data-keep="yes"') : "";
    const body = `<span class="m-name"><span class="name">${esc(x.name)}</span>${x.name === x.entity_id ? "" : `<span class="line sub">${esc(x.entity_id)}</span>`}<span class="line sub">${esc(facts)}</span></span>`;
    return `<div class="lamp${dead && x.state !== "disabled" ? " boxed" : ""}"><div class="area-row">${
      dead && x.state !== "disabled"
        ? `<label class="check"><input type="checkbox" data-action="lamp-pick" data-id="${esc(x.entity_id)}" aria-label="${esc(x.name)}" ${s.picked.has(x.entity_id) ? "checked" : ""}>${body}</label>`
        : `<button class="member" ${this._open("light", x.entity_id)}>${body}</button>`
    }<div class="lamp-buttons">${keep}${open("replace-light", `${x.entity_id}|`, "Replace")}${dead && x.state !== "disabled" ? open("remove-lights", x.entity_id, "Remove") : ""}</div></div>
      ${x.longer && x.problem && x.state === "unavailable" ? '<p class="lamp-ask">Is it still here?</p>' : ""}
      ${dead && best ? `<div class="lamp-best"><span>Probably now: <strong>${esc(this._name(best.entity_id))}</strong> <span class="sub">${esc(`${best.entity_id} · ${MATCHES[best.reason]}`)}</span></span>${open("replace-light", `${x.entity_id}|${best.entity_id}`, "Use this", "Replace with this")}</div>` : ""}
      ${x.uses.length ? `<button class="btn plain lamp-used" data-action="lamp-uses" data-id="${esc(x.entity_id)}" aria-expanded="${!!uses}">${esc(this._usedText(x.uses))}</button>` : `<p class="sub lamp-used">${dead || x.state === "ok" ? "No use found" : ""}</p>`}${uses}</div>`;
  }

  _lampsHtml() {
    const s = (this._lamps ||= this._newLamps());
    if (!s.data && !s.loading && !s.error) this._loadLamps();
    const title = "<h2>Lights and switches</h2>";
    if (!s.data) return title + (s.error ? alertBox("error", "Could not read the lights and switches", s.error, '<button class="btn plain" data-action="reload-lamps">Try again</button>') : '<p class="muted" role="status">Looking for each use…</p>');
    const rows = s.data.lights.filter((x) => s.settings || !x.setting || x.uses.length);
    const views = { problem: (x) => x.problem, unavailable: (x) => x.state !== "ok", all: () => true };
    const q = s.search.trim().toLowerCase();
    const shown = rows.filter(views[s.shows]).filter((x) => !q || `${x.name} ${x.entity_id} ${this._areaName(x.area_id)} ${x.device || ""}`.toLowerCase().includes(q));
    const chips = Object.entries(LAMP_VIEWS).map(([key, text]) => `<button class="chip${s.shows === key ? " on" : ""}" data-action="lamp-view" data-value="${key}" aria-pressed="${s.shows === key}">${s.shows === key ? icon(ICONS.check) : ""}${text} (${rows.filter(views[key]).length})</button>`).join("");
    const parts = [
      ["Gone, but still used", "They do not exist any more. What uses them has no effect.", (x) => x.state === "gone" && !x.keep],
      ["Not provided any more", "Home Assistant still has them, but their integration does not.", (x) => x.state === "orphan" && !x.keep],
      ["Disabled, but still used", "Enable them in Home Assistant, or replace them.", (x) => x.state === "disabled"],
      ["Unavailable for a longer time", "Group Manager asks after 7 days.", (x) => x.state === "unavailable" && x.longer],
      ["Unavailable", "", (x) => x.state === "unavailable" && !x.longer && !x.keep],
      ["Still here, or ignored", "Group Manager does not ask about these.", (x) => x.keep && x.state !== "ok"],
      ["Available", "", (x) => x.state === "ok"],
    ].map(([name, text, test]) => {
      const list = shown.filter(test);
      return list.length ? `<section><h3>${name} (${list.length})</h3>${text ? `<p class="muted">${text}</p>` : ""}${list.map((x) => this._lampRow(x)).join("")}</section>` : "";
    });
    const empty = q ? "No results found. Try changing the search." : s.shows === "all" ? "No lights or switches yet." : "No problems found. All lights and switches that something uses are there.";
    const n = s.picked.size;
    const internal = s.data.internal ? alertBox("info", `${plural(s.data.internal, "place")} ${s.data.internal === 1 ? "uses" : "use"} internal IDs`, "An internal ID belongs to one device. When you replace the device, the place stops working. Group Manager can write the entity ID instead, for example light.shelf.", `<div class="alert-actions"><button class="btn plain" ${this._open("readable", "")}>Show changes</button></div>`) : "";
    const undo = s.data.undo.slice(0, 5);
    const rest = s.shows === "problem" && !q ? this._restHtml(s.data.rest) : "";
    return `${title}<p class="muted">Find the ones that are gone, and put others in their place.</p>
      ${s.error ? alertBox("error", "Could not read the lights and switches again", s.error) : ""}${internal}
      <div class="chips" role="group" aria-label="Show">${chips}</div>
      <input type="search" data-lamps="search" value="${esc(s.search)}" placeholder="Search by name, ID, or area" aria-label="Search">
      <label class="check"><input type="checkbox" data-action="lamp-settings" ${s.settings ? "checked" : ""}><span>Also show settings of devices<span class="line sub">For example the display or the child lock of an air purifier.</span></span></label>
      ${rest}${parts.join("") || (rest ? "" : `<p>${empty}</p>`)}
      ${undo.length ? `<section><h3>Last changes</h3>${undo.map((u) => `<div class="area-row"><span class="m-name">${esc(this._undoName(u))}</span><button class="btn plain" data-action="lamp-undo" data-id="${esc(u.record)}" aria-label="${esc(`Undo: ${this._undoName(u)}`)}">Undo</button></div>`).join("")}</section>` : ""}
      ${n ? `<div class="bar on area-bar"><div><strong>${n} selected</strong></div><button class="btn plain" data-action="lamp-keep" data-id="" data-keep="yes">Still here</button><button class="btn accent" ${this._open("remove-lights", [...s.picked].join(","))}>Remove</button></div>` : ""}`;
  }

  _undoName(u) {
    return { replace: `${u.title} replaced another one`, swap: `${u.title}: IDs swapped`, remove: `${u.title} removed`, readable: "Readable IDs" }[u.kind];
  }

  async _keepLamps(ids, keep) {
    try {
      const data = await this._hass.connection.sendMessagePromise({ type: "group_manager/lights/keep", entities: ids, keep });
      const s = this._lamps;
      for (const id of ids) s.picked.delete(id);
      s.data = data;
      this._renderLive();
      if (keep) this._toast(ids.length === 1 ? "Group Manager does not ask about it any more" : `Group Manager does not ask about ${ids.length} any more`, () => this._keepLamps(ids, false));
    } catch (err) {
      this._toast(`Could not save this: ${reason(err)}`);
    }
  }

  // ---- replace, swap and remove lights and switches, and readable IDs ----

  _lampAsk(c) {
    const entities = c.ids;
    if (c.kind === "swap-lights") return { kind: "swap", entities };
    if (c.kind === "remove-lights") return { kind: "remove", entities };
    if (c.kind === "readable") return { kind: "readable" };
    return { kind: "replace", entities, ...(c.how && { how: c.how }), ...(c.take && { take: [...c.take] }), ...(c.parts && { parts: c.parts }) };
  }

  // id: the entities, "|" between the old one and the new one, or the ones to remove
  async _loadLampChange(kind, id) {
    const ids = id.split(kind === "remove-lights" ? "," : "|").filter(Boolean);
    const c = { kind, id, ids, phase: "loading", review: null, how: null, take: null, skip: new Set(), open: new Set(), progress: {}, error: "", notice: "", search: "" };
    this._change = c;
    if (kind !== "remove-lights" && kind !== "readable" && ids.length < 2) {
      c.phase = "pick";
      // the reasons for the best ones are in the list
      if (!this._lamps?.data) this._loadLamps().then(() => this._change === c && this._renderLive());
      return;
    }
    await this._askLamp(c);
  }

  async _askLamp(c) {
    c.phase = "loading";
    try {
      c.review = await this._lampSend("preview", this._lampAsk(c));
      c.how = c.review.how || null;
      c.take ||= c.review.take ? new Set(c.review.take) : null;
      c.error = "";
    } catch (err) {
      c.error = reason(err);
    }
    c.phase = "review";
    if (this._change === c) this._renderLive();
  }

  _lampTitle(kind, id) {
    const first = id && this._lampName(id.split(/[|,]/)[0]);
    const more = id.split(",").length - 1;
    return { "replace-light": ["Replace", first], "swap-lights": ["Swap", first], "remove-lights": ["Remove", more ? `${more + 1} lights and switches` : first], readable: ["Readable IDs"] }[kind];
  }

  _lampName(id) {
    const row = this._lamps?.data?.lights.find((x) => x.entity_id === id);
    const shown = [this._change?.review?.old, ...(this._change?.review?.entities || [])].find((x) => x?.entity_id === id);
    return this._state(id) ? this._name(id) : shown?.name || row?.name || id;
  }

  // Which light takes the place, or which two change places.
  _lampPickHtml(c) {
    const [old] = c.ids;
    const swap = c.kind === "swap-lights";
    const name = this._lampName(old);
    const row = this._lamps?.data?.lights.find((x) => x.entity_id === old);
    const why = new Map(swap ? [] : (row?.proposals || []).map((p) => [p.entity_id, MATCHES[p.reason]]));
    const domain = old.split(".")[0];
    const area = row?.area_id || this._areaOf(old);
    const q = c.search.trim().toLowerCase();
    const groups = swap ? [] : (this._data?.groups || []).filter((g) => g.entity_id && g.entity_id !== old).map((g) => ({ entity_id: g.entity_id, name: g.name, group: true }));
    const order = [...why.keys()];
    const list = [...this._lights().filter((l) => !l.extra && l.entity_id !== old), ...groups]
      .map((l) => ({ ...l, area: this._areaOf(l.entity_id), first: why.has(l.entity_id) ? order.indexOf(l.entity_id) : 99 }))
      .filter((l) => (swap ? l.entity_id.startsWith(`${domain}.`) : (this._state(l.entity_id)?.state || "unavailable") !== "unavailable") && (!q || `${l.name} ${l.entity_id} ${this._areaName(l.area)}`.toLowerCase().includes(q)))
      .sort((a, b) => a.first - b.first || b.entity_id.startsWith(domain) - a.entity_id.startsWith(domain) || (b.area === area) - (a.area === area) || a.name.localeCompare(b.name));
    const item = (l) => `<button class="member" data-action="lamp-other" data-id="${esc(l.entity_id)}"><span class="m-name"><span class="name">${esc(l.name)}</span><span class="line sub">${esc([this._areaName(l.area), l.entity_id].filter(Boolean).join(" · "))}</span></span><span class="m-state sub">${esc(why.get(l.entity_id) || (l.group ? "Group" : this._connectionOf(this._connection(l.entity_id)).label))}</span>${icon(ICONS.next)}</button>`;
    const best = list.filter((l) => l.first < 99);
    const rest = list.filter((l) => l.first === 99);
    return `<div class="d-head"><div class="d-title"><h2>${swap ? "Swap" : "Replace"} ${esc(name)}</h2><p class="muted">${esc(old)}</p></div></div>
      <p>${swap ? "Select the other one. You see a preview first." : "Select the light or switch that is in its place now. You see a preview first."}</p>
      <input type="search" data-add="search" value="${esc(c.search)}" placeholder="Search by name, ID, or area" aria-label="Search">
      ${best.length ? `<div><h3>Possible matches</h3>${best.map(item).join("")}</div>` : ""}
      <div>${best.length && rest.length ? "<h3>Others</h3>" : ""}${rest.map(item).join("") || (best.length ? "" : '<p class="muted">No results found. Try changing the search.</p>')}</div>
      <div class="actions"><button class="btn plain" data-action="back">Cancel</button>${!swap && this._hass.entities?.[old] ? `<button class="btn outlined" ${this._open("swap-lights", `${old}|`)}>Swap the IDs of two</button>` : ""}</div>`;
  }

  _lampHtml(kind, id) {
    if (this._change?.kind !== kind || this._change.id !== id) this._loadLampChange(kind, id);
    const c = this._change;
    if (c.phase === "pick") return this._lampPickHtml(c);
    const [old, now] = c.ids.map((x) => this._lampName(x));
    const many = c.ids.length > 1;
    const head = { "replace-light": `Replace ${old}`, "swap-lights": `Swap ${old} and ${now}`, "remove-lights": `Remove ${many ? plural(c.ids.length, "item") : old}`, readable: "Use readable IDs" }[kind];
    const title = `<div class="d-head"><div class="d-title"><h2>${esc(head)}</h2></div></div>`;
    if (!c.review) {
      if (!c.error) return `${title}<p class="muted" role="status">Looking for each use…</p>`;
      const plug = kind === "replace-light" && c.ids[0].startsWith("light.") && c.ids[1].startsWith("switch.");
      return title + (plug ? alertBox("info", `${now} is a switch`, `${old} is a light. Show the switch as a light first. Then replace ${old} with this light.`, `<div class="alert-actions"><button class="btn plain" ${this._open("as-light", c.ids[1])}>Show as light</button></div>`) : alertBox("error", "This is not possible", c.error)) + '<div class="actions"><button class="btn plain" data-action="back">Back</button></div>';
    }
    const r = c.review;
    const busy = c.phase !== "review";
    const done = c.phase === "done";
    const items = c.items || r.items;
    const change = items.filter((i) => i.change);
    const left = items.filter((i) => i.manual || i.notes.some((n) => LEFT[n]));
    const failed = this._failed(c);
    const oldId = kind === "replace-light" && c.how === "id"; // the new one gets the ID of the old one
    const choose = !done && (kind === "readable" || (kind === "replace-light" && c.how === "places"));
    const states = { saving: "Saving…", saved: "Changed", failed: "Not changed" };
    const withBox = (key, name, html) => (choose ? `<div class="use-row"><input type="checkbox" data-action="lamp-skip" data-id="${esc(key)}" aria-label="${esc(`Change ${name}`)}" ${c.skip.has(key) ? "" : "checked"} ${busy ? "disabled" : ""}><div>${html}</div></div>` : html);
    const place = (i) => {
      const key = `${i.kind}:${i.key}`;
      const p = c.progress[key];
      const lines = [i.notes.includes("template") && "Check this: it has a template.", p?.text].filter(Boolean);
      return withBox(key, i.name, `<div class="place">${this._itemRow(i, lines, p ? `<span class="m-state${p.state === "failed" ? " bad" : ""}">${states[p.state]}</span>` : "")}${this._diffHtml(i, r.names)}</div>`);
    };
    const group = (g) => {
      // with equal names, or with an id that changes, only the id says which one
      const plain = c.how === "id" || (many && old === now);
      const gone = g.before.filter((m) => !g.after.includes(m)).map((m) => (plain ? m : this._lampName(m)));
      const added = g.after.filter((m) => !g.before.includes(m)).map((m) => (plain ? m : this._lampName(m)));
      const text = same(g.before, g.after) ? "The members stay the same." : [gone.length && `Without ${listed(gone)}`, added.length && `with ${listed(added)}`].filter(Boolean).join(", ");
      return withBox(g.id, g.name, this._itemRow({ kind: "group", name: g.name }, [capital(text)]));
    };
    const part = (name, text, html) => (html ? `<div><h3>${name}</h3>${text ? `<p class="muted">${text}</p>` : ""}${html}</div>` : "");
    const message =
      (c.notice ? alertBox("warning", "", c.notice) : "") +
      (c.error ? alertBox("error", done ? "The change stopped" : "", c.error) : "") +
      (done && failed.length ? alertBox("warning", `${plural(failed.length, "place")} did not change`, "Try again, or change the place yourself.") : "") +
      (done && !failed.length && !c.error ? alertBox("info", this._lampDone(c), left.length || r.native?.length ? "Some places remain for you. Refer to the list below." : oldId ? "Everything that uses this ID works again." : "") : "");
    const mine = [...(r.native || []).map((g) => this._itemRow({ kind: "group", name: g.name }, [`Change its members in ${SOURCES[g.source]?.label || g.source}.`])), this._leftRows(left, c, (i) => this._whyLeft({ ...i, notes: i.notes || [] }, true).map((x) => (i.kind === "group" ? "Change its members there." : x)))];
    const extra = { "replace-light": () => this._replaceParts(c, busy || done), "swap-lights": () => this._swapParts(c, done), "remove-lights": () => this._removeParts(c), readable: () => "<div><p>An internal ID belongs to one device. When you replace the device, a place with this ID stops working. With entity IDs, everything works as now, and you can read it.</p></div>" }[kind]();
    const users = (r.left || []).map((u) => this._itemRow(u, [u.kind === "group" ? "It has no other member. Delete the group, or add other lights." : u.kind === "scene" ? "It has no other entity. Delete the scene, or add other lights." : "Remove it there, if you do not need it any more."]));
    const n = change.filter((i) => !c.skip.has(`${i.kind}:${i.key}`)).length + r.groups.filter((g) => !c.skip.has(g.id) && !same(g.before, g.after)).length;
    const label = { "replace-light": "Replace", "swap-lights": "Swap", "remove-lights": "Remove", readable: "Use readable IDs" }[kind];
    const nothing = (kind === "readable" && !n) || (kind === "remove-lights" && !n && !r.entities.some((e) => e.deletes)) || (kind === "replace-light" && c.how === "places" && !n && !c.take?.size);
    const sum = `${n ? `${plural(n, "place")} will change.` : oldId ? "Only the ID will change." : "No place will change."} ${kind === "remove-lights" && r.entities.some((e) => e.deletes) ? "You cannot undo a deletion." : n || kind !== "readable" ? "You can undo this later." : ""}`;
    const actions = done
      ? `<button class="btn plain" data-action="back">Close</button>${failed.length ? '<button class="btn accent" data-action="lamp-retry">Try again</button>' : ""}`
      : `<button class="btn plain" data-action="back">Cancel</button><button class="btn ${kind === "remove-lights" ? "danger" : "accent"}" data-action="run-lamp" ${busy || nothing ? "disabled" : ""}>${c.phase === "saving" ? "Changing…" : label}</button>`;
    return `${title}<div aria-live="polite">${message}</div>
      <div class="two"><div class="stack">${extra}</div>
      <div class="stack">${part(done ? "Changes" : "What changes", choose ? "Clear the check box of a place that must stay." : "", r.groups.map(group).join("") + change.map(place).join("")) || `<div><h3>What changes</h3><p class="muted">${kind === "swap-lights" ? "All places continue to work with the same IDs." : oldId ? `${esc(c.names?.[c.ids[1]] || now)} ${done ? "has" : "gets"} the ID ${esc(c.ids[0])}. Everything that uses this ID works again.` : "No place needs a change."}</p></div>`}
      ${part("Change these yourself", "", mine.join("") + this._handFoot(c) + users.join(""))}</div></div>
      ${this._foot(done ? "" : sum, actions)}`;
  }

  _lampDone(c) {
    const [old, now] = c.ids.map((x) => c.names?.[x] || this._lampName(x));
    return { "replace-light": c.how === "id" ? `${now} now has the ID ${c.ids[0]}` : `${now} is in the place of ${old}`, "swap-lights": `${old} and ${now} have each other's ID`, "remove-lights": c.ids.length > 1 ? `${c.ids.length} removed` : `${old} removed`, readable: "The places use readable IDs" }[c.kind];
  }

  _replaceParts(c, off) {
    const r = c.review;
    const both = `<div>${[["Old", r.old], ["New", r.new]].map(([what, x]) => `<div class="member"><span class="m-name">${this._which(what, x.name)}<span class="line sub">${esc([x.entity_id, this._areaName(x.area_id)].filter(Boolean).join(" · "))}</span></span>${what === "New" ? this._toggle(x) : ""}</div>`).join("")}</div>`;
    const hardware = { true: "Both have the same hardware address, so this is the same device.", false: "They have different hardware addresses, so this is a new device.", null: "Group Manager cannot find out if this is the same device. Did you only connect it again? Then give it the old ID." }[r.same];
    const way = (how, name, text, no = "") => `<label class="check"><input type="radio" name="how" data-action="lamp-how" data-id="${how}" ${c.how === how ? "checked" : ""} ${off || no ? "disabled" : ""}><span>${name}<span class="line sub">${esc(no || text)}</span></span></label>`;
    const ways = `<div><h3>How</h3><p class="muted">${hardware}</p>${way("places", "Change each place", `Groups, automations, scenes, and dashboards get ${r.new.entity_id}.`)}${way("id", "Give it the old ID", `${r.new.name} becomes ${r.old.entity_id}. Everything that uses this ID works again, also YAML files.${r.old_moves ? ` The old one becomes ${r.old_moves}.` : ""}`, r.no_id ? `Not possible: ${r.no_id}.` : "")}</div>`;
    const text = { area: (t) => ["Area", this._areaName(t.to)], name: (t) => ["Name", `${t.to}, in place of ${t.from}`], labels: (t) => ["Labels, icon, and aliases", [t.labels.length && plural(t.labels.length, "label"), t.icon && "the icon", t.aliases.length && plural(t.aliases.length, "alias").replace("aliass", "aliases")].filter(Boolean).join(", ")] };
    const takes = r.takes.map((t) => {
      const [name, sub] = text[t.what](t);
      return `<label class="check"><input type="checkbox" data-action="lamp-take" data-id="${t.what}" ${c.take.has(t.what) ? "checked" : ""} ${off ? "disabled" : ""}><span>${name}<span class="line sub">${esc(sub)}</span></span></label>`;
    });
    return `${both}${ways}${this._partsHtml(c, off)}${takes.length ? `<div><h3>Take over from the old one</h3>${takes.join("")}</div>` : ""}`;
  }

  // The sensors and other entities of the old device, which something uses.
  _partsHtml(c, off) {
    const parts = c.review.parts || [];
    if (!parts.length) return "";
    const option = (p, value, text) => `<option value="${esc(value)}" ${p.to === value ? "selected" : ""}>${esc(text)}</option>`;
    const rows = parts.map((p) => {
      const sub = `<span class="line sub">${esc(p.entity_id)}</span><span class="line sub">${esc(this._usedText(p.uses))}</span>`;
      if (!p.options.length) return `<div class="lamp-part"><span class="name">${esc(p.name)}</span>${sub}<p class="muted">The new device has nothing for this.</p></div>`;
      return `<label class="field lamp-part">${esc(p.name)}${sub}<select data-action="lamp-part" data-id="${esc(p.entity_id)}" ${off ? "disabled" : ""}>${p.options.map((o) => option(p, o.entity_id, `${o.name} (${o.entity_id})`)).join("")}${option(p, "", "Leave it as it is")}</select></label>`;
    });
    return `<div><h3>Other entities of the device (${parts.length})</h3><p class="muted">${c.how === "id" ? "Something uses them. Select which ones get the old IDs." : "Something uses them. Select what replaces them."}</p>${rows.join("")}</div>`;
  }

  // Devices whose light or switch is replaced already, but not their sensors.
  _restHtml(rest) {
    if (!rest?.length) return "";
    const rows = rest.map((x) => `<div class="lamp"><div class="area-row"><span class="m-name"><span class="name">${esc(x.name)}</span>${x.parts.map((p) => `<span class="line sub">${esc(p)}</span>`).join("")}</span><div class="lamp-buttons"><button class="btn plain" data-action="lamp-rest-keep" data-id="${esc(x.parts.join(","))}" aria-label="${esc(`Ignore: ${x.name}`)}">Ignore</button><button class="btn plain" ${this._open("replace-light", `${x.old}|${x.new}`)} aria-label="${esc(`Replace the entities of ${x.name}`)}">Replace</button></div></div></div>`);
    return `<section><h3>Replaced, but not complete (${rest.length})</h3><p class="muted">Something still uses sensors or other entities of the old device.</p>${rows.join("")}</section>`;
  }

  _swapParts(c, done) {
    const r = c.review;
    const row = (x) => `<div class="member"><span class="m-name"><span class="name">${esc(x.name)}</span><span class="line sub">${esc([x.entity_id, this._areaName(x.area_id)].filter(Boolean).join(" · "))}</span></span>${this._toggle(x)}</div>`;
    const more = r.pairs.slice(1);
    return `<div><p>${done ? "Turn them on to check the result." : "Turn them on to find out which one is which. Then swap them."}</p>${row(r.old)}${row(r.new)}</div>
      <div><p>The two get each other's entity ID, name, area, labels, and icon. Automations, groups, and dashboards then control the correct one.</p></div>
      ${more.length ? `<div><h3>Also swapped (${more.length})</h3><p class="muted">The other entities of the two devices.</p>${rowsHtml(more.map((p) => `${p.one.entity_id} and ${p.two.entity_id}`))}</div>` : ""}
      ${r.alone.length ? `<div><h3>Not swapped</h3><p class="muted">The other device has nothing that is equal.</p>${rowsHtml(r.alone.map((x) => x.entity_id))}</div>` : ""}`;
  }

  _removeParts(c) {
    const r = c.review;
    const text = (e) => (e.deletes ? "Home Assistant deletes it." : e.state === "gone" ? "It does not exist any more. Only its uses go." : "Its integration still provides it, so only its uses go. To delete it, delete the device in Home Assistant.");
    return `<div>${r.entities.map((e) => `<div class="member"><span class="m-name"><span class="name">${esc(e.name)}</span><span class="line sub">${esc(e.entity_id)}</span><span class="line sub">${esc(text(e))}</span></span></div>`).join("")}</div>`;
  }

  async _runLamp(c, sure = false) {
    if (this._change !== c || c.phase !== "review") return;
    if (c.kind === "remove-lights" && !sure) {
      const deleted = c.review.entities.filter((e) => e.deletes);
      if (deleted.length) return this._ask({ title: deleted.length === 1 ? "Delete this entity?" : `Delete ${deleted.length} entities?`, text: `${listed(deleted.map((e) => e.name))} ${deleted.length === 1 ? "is" : "are"} deleted from Home Assistant. You cannot undo this.`, label: "Delete" }, () => this._runLamp(c, true));
    }
    Object.assign(c, { phase: "saving", error: "", notice: "", progress: {} });
    c.names = Object.fromEntries(c.ids.map((x) => [x, this._lampName(x)]));
    this._renderLive();
    try {
      const review = await this._lampSend("preview", this._lampAsk(c));
      if (!same(review, c.review)) {
        Object.assign(c, { review, phase: "review", notice: "Something changed since you opened this page. Check it again." });
        this._renderLive();
        return;
      }
      const result = await this._lampSend("start", { ...this._lampAsk(c), ...(c.kind === "replace-light" || c.kind === "readable" ? { skip: [...c.skip] } : {}) });
      Object.assign(c, { record: result.record, items: result.items });
      await this._saveLamp(c, result.items);
    } catch (err) {
      c.error = reason(err);
    }
    this._endLamp(c);
  }

  // Save each place; the ones that did not work can be tried again.
  async _saveLamp(c, items) {
    for (const item of items.filter((i) => i.change)) {
      const key = `${item.kind}:${item.key}`;
      c.progress[key] = { state: "saving" };
      if (this._change === c) this._renderLive();
      try {
        await this._saveItem(item);
        c.progress[key] = { state: "saved" };
      } catch (err) {
        c.progress[key] = { state: "failed", text: reason(err) };
      }
    }
  }

  _endLamp(c) {
    c.phase = "done";
    this._loadLamps();
    if (this._change === c) this._renderLive();
    if (c.error || this._failed(c).length) {
      if (this._page?.id !== c.id) this._toast("Some places did not change. Open Lights and switches and check them.");
    } else this._toast(this._lampDone(c), () => this._undoLamp(c.record));
  }

  async _retryLamp(c) {
    const again = c.items.filter((i) => c.progress[`${i.kind}:${i.key}`]?.state === "failed");
    Object.assign(c, { phase: "saving", error: "" });
    await this._saveLamp(c, again);
    this._endLamp(c);
  }

  async _askUndoLamp(record) {
    try {
      const r = await this._lampSend("revert_preview", { record });
      const lines = [...r.groups.map((g) => ({ kind: "group", key: g.id, name: g.name, before: g.before, after: g.after })), ...r.items.filter((i) => !i.steps?.length)];
      const notes = r.deleted.length ? [this._line("trash", `${plural(r.deleted.length, "entity")} ${r.deleted.length === 1 ? "stays" : "stay"} deleted`, listed(r.deleted), "", "warning")] : [];
      for (const i of r.items.filter((x) => x.steps?.length)) notes.push(this._line(PLACE_ICONS[i.kind], `Change ${i.name} back yourself`, `Open ${HAND_APPS[i.kind]}`, rowsHtml(i.steps.map((x) => this._stepText(i, x))), "warning"));
      const what = r.kind === "swap" ? "Both have their IDs from before" : "Everything is again as it was";
      this._askUndo(() => [...notes, lines.length ? this._placesLine(lines, what, r.names) : this._line("light", what, r.title, "")], () => this._undoLamp(record));
    } catch (err) {
      this._toast(`Could not undo the change: ${reason(err)}`);
    }
  }

  async _undoLamp(record) {
    const c = { kind: "undo-lights", record, back: true, progress: {} };
    try {
      const { items } = await this._lampSend("revert", { record });
      await this._saveLamp(c, items);
      const failed = items.filter((i) => c.progress[`${i.kind}:${i.key}`]?.state === "failed");
      if (failed.length) this._toast(`Could not change ${this._short(failed.map((i) => i.name))} back: ${this._failed(c)[0].text}`);
      else {
        await this._lampSend("forget", { record });
        const hand = items.filter((i) => i.steps?.length).map((i) => i.name);
        this._toast(hand.length ? `Change undone. Change ${this._short(hand)} back yourself.` : "Change undone");
      }
    } catch (err) {
      this._toast(`Could not undo the change: ${reason(err)}`);
    }
    if (LAMP_PAGES.includes(this._change?.kind)) this._change = null;
    await this._loadLamps();
    this._renderLive();
  }

  // ---- a group where its members are used now ----

  // The automations and scripts that switch all of these together, but separately; null if there are none.
  _separate(ids, dismissedToo = false) {
    if (ids.length < 2) return null;
    const uses = new Map();
    for (const s of this._suggestions()) {
      const members = new Set(s.members.map((m) => m.entity_id));
      if ((dismissedToo || !s.dismissed) && ids.every((id) => members.has(id))) for (const u of s.uses) uses.set(u.entity_id, u);
    }
    return uses.size ? { uses: [...uses.values()] } : null;
  }

  // Something controls or shows one of these by itself.
  _usedAlone(ids) {
    this._index();
    return ids.some((id) => (this._controls.get(id) || []).some((c) => !c.warning) || this._screensOf(id).length);
  }

  // On the page of a group: the automations that still switch its members one by one.
  _useGroupBox(g) {
    const s = this._canUse(g) && this._separate(g.members.map((m) => m.entity_id));
    if (!s) return "";
    const what = this._usedBy(s);
    return alertBox(
      "info",
      `${capital(what)} ${s.uses.length === 1 ? "controls" : "control"} these ${DOMAINS[g.domain].many} without this group`,
      "Group Manager can use the group there. You see a preview first.",
      `<button class="btn outlined" ${this._open("use-group", g.id)}>Show preview</button>`,
    );
  }

  _canUse(g) {
    return !!g.entity_id && g.members.length > 0 && !(g.warnings || []).length;
  }

  _useSend(step, message) {
    return this._hass.connection.sendMessagePromise({ type: `group_manager/use_group/${step}`, ...message });
  }

  // phase: review, saving or done. selected: the ids of the choices. undone: the last run put everything back
  async _loadUse(id) {
    const c = { kind: "use-group", id, phase: "loading", review: null, selected: new Set(), open: new Set(), progress: {}, error: "", notice: "", undone: false, asked: 0 };
    this._change = c;
    try {
      c.review = await this._useSend("preview", { group: id });
      c.selected = new Set(c.review.items.flatMap((i) => i.choices).filter((x) => x.selected).map((x) => x.id));
    } catch (err) {
      c.error = reason(err);
    }
    c.phase = "review";
    if (this._change === c) this._renderLive();
  }

  // The preview with another selection. The answer to an older question does not count.
  async _pickUse(ids, on) {
    const c = this._change;
    if (c?.kind !== "use-group" || c.phase !== "review") return;
    for (const id of ids) c.selected[on ? "add" : "delete"](id);
    const asked = ++c.asked;
    c.waiting = true;
    this._renderLive();
    try {
      const review = await this._useSend("preview", { group: c.id, selected: [...c.selected] });
      if (asked !== c.asked) return;
      Object.assign(c, { review, error: "" });
    } catch (err) {
      if (asked !== c.asked) return;
      c.error = reason(err);
    }
    c.waiting = false;
    if (this._change === c) this._renderLive();
  }

  _inPlaces(items) {
    const n = (kind) => items.filter((i) => i.kind === kind).length;
    const words = { automation: "automation", script: "script", dashboard: "dashboard" };
    return listed(Object.keys(words).filter(n).map((kind) => plural(n(kind), words[kind])));
  }

  _useSum(c, g) {
    const change = c.review.items.filter((i) => i.change);
    if (!change.length) return "Nothing is selected.";
    const more = change.some((i) => i.choices.some((x) => x.selected && x.extra.length));
    return `${capital(this._inPlaces(change))} will change. ${more ? `Some of them control only a part of the group now. They will then control all ${plural(g.members.length, DOMAINS[g.domain].one)}. ` : ""}You can change each place back later.`;
  }

  async _runUse(c) {
    if (this._change !== c || c.phase !== "review" || c.waiting) return;
    Object.assign(c, { phase: "saving", progress: {}, error: "", notice: "" });
    this._renderLive();
    const message = { group: c.id, selected: [...c.selected] };
    try {
      const review = await this._useSend("preview", message);
      if (!same(review, c.review)) {
        Object.assign(c, { review, phase: "review", notice: "Something changed since you opened this page. Check the list again." });
        this._renderLive();
        return;
      }
      c.review = await this._useSend("start", message);
    } catch (err) {
      Object.assign(c, { error: reason(err), phase: "review" });
      this._renderLive();
      return;
    }
    await this._saveUse(c, c.review.items.filter((i) => i.change));
    const done = this._savedUse(c);
    const name = this._groupById(c.id)?.name;
    if (done.length) this._toast(`${name} is now used in ${this._inPlaces(done)}`, () => this._undoUse(c), () => this._backLines(c));
    else if (this._page?.id !== c.id) this._toast(`Could not use ${name}. Open its page and try again.`);
  }

  async _saveUse(c, items) {
    for (const item of items) {
      const key = `${item.kind}:${item.key}`;
      c.progress[key] = { state: "saving" };
      this._renderLive();
      try {
        await this._saveItem(item);
        c.progress[key] = { state: "saved" };
      } catch (err) {
        c.progress[key] = { state: "failed", text: reason(err) };
      }
    }
    c.phase = "done";
    this._renderLive();
  }

  _savedUse(c) {
    return c.review.items.filter((i) => c.progress[`${i.kind}:${i.key}`]?.state === "saved");
  }

  // Put back what the run saved; what somebody changed since then stays.
  async _undoUse(c) {
    if (c.phase !== "done" || c.undone || this._change?.phase === "saving") return;
    const items = this._savedUse(c).map((i) => ({ ...i, before: i.after, after: i.before }));
    Object.assign(c, { phase: "saving", progress: {}, undone: true });
    if (this._page?.kind === "use-group" && this._page.id === c.id) this._change = c;
    await this._saveUse(c, items);
    const failed = this._failed(c).length;
    this._toast(failed ? `Could not undo ${plural(failed, "change")}` : "Change undone");
  }

  // One place that uses the group goes back to the separate lights.
  _askBack(key) {
    const c = this._change;
    const item = c.review?.back.find((b) => `${b.kind}:${b.key}` === key);
    if (!item?.ready) return;
    const { many } = DOMAINS[this._groupById(c.id)?.domain || "light"];
    const lines = [this._line(PLACE_ICONS[item.kind], `Change ${item.name}`, `Uses the separate ${many} again, as before`, this._diffPre(item, c.review.names))];
    this._ask({ title: `Change ${item.name} back?`, lines, note: "You can use the group here again later.", label: "Change back", tone: "accent" }, async () => {
      try {
        await this._saveItem(item);
        this._toast(`${item.name} uses the separate ${many} again`);
      } catch (err) {
        this._toast(`Could not change ${item.name}: ${reason(err)}`);
      }
      if (this._change === c) this._loadUse(c.id);
    });
  }

  // What a choice does, in words: a label and lines below it.
  _choiceText(x, item, g) {
    const { many, one } = DOMAINS[g.domain];
    const lights = listed(x.lights);
    const follow = x.extra.length ? `Then it also controls ${listed(x.extra)}.` : "";
    if (item.kind === "dashboard") {
      const type = x.card === "badge" ? "Badge" : `${capital(x.card.replace(/^custom:/, "").replace(/[-_]/g, " ")) || "Card"}${x.card ? " card" : ""}`;
      return [
        `${x.view} › ${type}: ${lights}`,
        x.removed ? "This card goes away, because the view already has one for the group." : x.extra.length ? `It then shows and controls all ${plural(g.members.length, one)}.` : "",
        x.title && !x.removed && `It keeps its name, ${x.title}.`,
      ];
    }
    const level = x.brightness ? `${x.brightness} brightness` : "the brightness that only some of the lights have now";
    if (x.mode === "template")
      return [
        `Where its template selects ${lights}`,
        x.notes.includes("ids") ? "The template then selects the group. Its device IDs become entity IDs, because a group has no device ID." : "The template then selects the group.",
        follow,
        x.notes.includes("toggle") && `The group toggles all ${many} to the same state.`,
      ];
    return [
      x.mode === "all" ? `Where it controls all ${many} of the group` : `Where it controls only ${lights}`,
      `${plural(x.places, "action")} for the group ${x.places === 1 ? "replaces" : "replace"} ${plural(x.actions, "action")}.`,
      follow,
      x.notes.includes("brightness") && `The group turns on with ${level}. Lights that cannot dim only turn on.`,
      x.notes.includes("toggle") && `The group toggles all ${many} to the same state.`,
    ];
  }

  _useGroupHtml(id) {
    const g = this._groupById(id);
    if (!g) return this._pending === id ? '<p class="muted" role="status">Loading the group…</p>' : GONE;
    if (this._change?.kind !== "use-group" || this._change.id !== id) this._loadUse(id);
    const c = this._change;
    if (!c.review) return c.error ? alertBox("error", "Could not check where the group can be used", c.error, '<button class="btn plain" data-action="reload-use">Try again</button>') : '<p class="muted" role="status">Looking for each use…</p>';
    const { items, back, names } = c.review;
    const { many } = DOMAINS[g.domain];
    const change = items.filter((i) => i.change);
    const left = items.filter((i) => i.left.length);
    const failed = this._failed(c);
    const saved = this._savedUse(c);
    const states = { saving: "Saving…", saved: c.undone ? "Undone" : "Changed", failed: c.undone ? "Not undone" : "Not changed" };
    const done = c.phase === "done" || c.phase === "saving";
    const choice = (x, i) => {
      const [label, ...lines] = this._choiceText(x, i, g).filter(Boolean);
      return `<label class="check use"><input type="checkbox" data-action="pick-use" data-id="${esc(x.id)}" ${c.selected.has(x.id) ? "checked" : ""}><span>${esc(label)}${lines.map((l) => `<span class="line sub">${esc(l)}</span>`).join("")}</span></label>`;
    };
    const row = (i) => {
      const p = c.progress[`${i.kind}:${i.key}`];
      return `<div class="place">${this._itemRow(i, [p?.text].filter(Boolean), p ? `<span class="m-state${p.state === "failed" ? " bad" : ""}">${states[p.state]}</span>` : "")}${done ? "" : i.choices.map((x) => choice(x, i)).join("")}${i.change ? this._diffHtml(i, names) : ""}</div>`;
    };
    const section = (title, kinds) => {
      const list = (done ? change : items.filter((i) => i.choices.length)).filter((i) => kinds.includes(i.kind));
      if (!list.length) return "";
      const ids = list.flatMap((i) => i.choices.map((x) => x.id));
      const all = ids.every((x) => c.selected.has(x));
      return `<div><div class="h-row"><h3>${title}</h3>${done ? "" : `<button class="btn plain" data-action="pick-all" data-id="${kinds.join(" ")}" aria-label="${all ? "Clear" : "Select"} all: ${title}">${all ? "Clear all" : "Select all"}</button>`}</div>${!done && list.some((i) => i.choices.some((x) => x.view)) ? `<p class="muted">They stay as they are. Select a card to show ${esc(g.name)} there instead.</p>` : ""}${list.map(row).join("")}</div>`;
    };
    const sections = section("Automations and scripts", ["automation", "script"]) + section("Dashboards", ["dashboard"]);
    let head = "";
    let actions;
    if (c.phase === "done") {
      if (failed.length)
        head = alertBox("warning", c.undone ? `Could not undo ${plural(failed.length, "change")}` : `${plural(failed.length, "place")} did not change`, c.undone ? "Check the list below." : `${failed.length === 1 ? "It continues" : "They continue"} to work as before. Check the list again, or change ${failed.length === 1 ? "it" : "them"} yourself.`);
      else head = alertBox("info", c.undone ? "Change undone" : `${g.name} is now used in ${this._inPlaces(saved)}`, c.undone ? "Everything is as before." : `To change these ${many} later, change only the group.`);
      actions = `${saved.length && !c.undone ? '<button class="btn plain" data-action="undo-use">Undo</button>' : ""}<button class="btn plain" data-action="reload-use">Check again</button><button class="btn accent" data-action="back">Close</button>`;
    } else {
      const fresh = this._created === id;
      head = `${fresh ? alertBox("info", `${g.name} is created`, "This is a preview. Nothing else is changed yet.") : ""}${c.notice ? alertBox("warning", "", c.notice) : ""}${c.error ? alertBox("error", "", c.error) : ""}`;
      actions = `<button class="btn plain" data-action="back">${fresh ? "Not now" : "Cancel"}</button><button class="btn accent" data-action="run-use" ${c.phase !== "review" || !change.length ? "disabled" : ""}>${c.phase === "saving" ? "Changing…" : "Use group"}</button>`;
    }
    const part = (title, text, list, html) => (list.length ? `<div><h3>${title}</h3><p class="muted">${text}</p>${list.map(html).join("")}</div>` : "");
    const intro = `<p>Select where ${esc(g.name)} replaces ${esc(listed(g.members.map((m) => this._name(m.entity_id))))}. What you do not select stays as it is.</p>`;
    const backRow = (b) => {
      const key = `${b.kind}:${b.key}`;
      const text = b.ready ? [] : [`Somebody changed it since then, or one of the ${many} is gone. Change it yourself.`];
      return `<div class="place">${this._itemRow(b, text)}${b.ready ? this._diffHtml(b, names, "back", `<button class="btn plain" data-action="use-back" data-id="${esc(key)}">Change back</button>`) : ""}</div>`;
    };
    return `<div class="d-head"><div class="d-title"><h2>Where ${esc(g.name)} is used</h2></div></div>
      <div aria-live="polite">${head}</div>
      ${done ? "" : intro}
      <div class="two"><div class="stack">${sections || `<div><p class="muted">No other use of these ${many} found that Group Manager can change.</p></div>`}</div>
      <div class="stack">${done ? "" : part("Uses the group now", `Group Manager put the group here. You can go back to the separate ${many}.`, back, backRow)}
      ${part("Works without a change", "They control it directly, also without Home Assistant. Keep this connection.", left.filter(DIRECT), (i) => this._itemRow(i, []))}
      ${part("Change these yourself", `They continue to use the separate ${many}.`, left.some((i) => !DIRECT(i)) ? [left.filter((i) => !DIRECT(i))] : [], (list) => this._leftRows(list, c, (i) => Object.keys(APART).filter((n) => i.left.includes(n)).map((n) => APART[n])) + this._handFoot(c))}</div></div>
      ${this._foot(done ? "" : this._useSum(c, g), actions)}`;
  }

  // ---- delete a hybrid group: its native group can take its place again ----

  // the one native group in a group of more members
  _nativePart(g) {
    const native = g.members.map((m) => m.entity_id).filter((id) => this._isNative(this._groupOf(id)));
    return g.editable && native.length === 1 ? native[0] : null;
  }

  // on: the automations to turn on, which did the work before the group
  async _loadDelete(id) {
    const g = this._groupById(id);
    const c = { kind: "delete-group", id, to: this._nativePart(g), phase: "loading", review: null, selected: new Set(), on: new Set(), open: new Set(), progress: {}, error: "", notice: "", asked: 0 };
    this._change = c;
    try {
      c.review = await this._useSend("preview", { group: id, to: c.to });
      c.selected = new Set(c.review.items.flatMap((i) => i.choices).filter((x) => x.selected).map((x) => x.id));
      if (this._linkOf(g)?.enabled) c.on = new Set(c.review.off);
    } catch (err) {
      c.error = reason(err);
    }
    c.phase = "review";
    if (this._change === c) this._renderLive();
  }

  async _refreshDelete() {
    const c = this._change;
    const asked = ++c.asked;
    c.waiting = true;
    this._renderLive();
    try {
      const review = await this._useSend("preview", { group: c.id, to: c.to, selected: [...c.selected] });
      if (asked !== c.asked) return;
      Object.assign(c, { review, error: "" });
    } catch (err) {
      if (asked !== c.asked) return;
      c.error = reason(err);
    }
    c.waiting = false;
    if (this._change === c) this._renderLive();
  }

  _deleteSum(c, g) {
    const count = (c.review?.items || []).filter((i) => i.change).length;
    return [
      `${g.name} is deleted. Its members stay.`,
      count ? `${plural(count, "place")} will use ${this._name(c.to)}.` : "",
      c.on.size ? `${plural(c.on.size, "automation")} will be turned on.` : "",
      "You cannot undo this.",
    ].filter(Boolean).join(" ");
  }

  // First the places, then the automations, and the group last. If something fails, the group stays.
  async _runDelete(c) {
    if (this._change !== c || c.phase !== "review" || c.waiting) return;
    Object.assign(c, { phase: "saving", progress: {}, error: "", notice: "" });
    this._renderLive();
    const g = this._groupById(c.id);
    const message = { group: c.id, to: c.to, selected: [...c.selected] };
    try {
      const review = await this._useSend("preview", message);
      if (!same(review, c.review)) {
        Object.assign(c, { review, phase: "review", notice: "Something changed since you opened this page. Check the list again." });
        this._renderLive();
        return;
      }
      if (review.items.some((i) => i.change)) {
        const { items } = await this._useSend("start", message);
        await this._saveAdd(c, "use", items);
        const failed = this._failed(c).length;
        if (failed) {
          c.review = await this._useSend("preview", message);
          throw new Error(`${plural(failed, "place")} did not change, so the group stays. Check the list, then try again.`);
        }
      }
      if (c.on.size) await this._hass.callService("automation", "turn_on", { entity_id: [...c.on] });
      await this._hass.connection.sendMessagePromise({ type: "group_manager/helper/delete", entry_id: g.entry_id });
    } catch (err) {
      Object.assign(c, { error: reason(err), phase: "review" });
      this._renderLive();
      if (this._page?.id !== c.id) this._toast(`Could not delete ${g.name}. Open its page and try again.`);
      return;
    }
    if (this._page?.kind === "delete-group" && this._page.id === c.id) this._back();
    this._toast("Successfully deleted");
  }

  _deleteHtml(id) {
    const g = this._groupById(id);
    if (!g) return GONE;
    if (this._change?.kind !== "delete-group" || this._change.id !== id) this._loadDelete(id);
    const c = this._change;
    if (!c.review && !c.error) return '<p class="muted" role="status">Looking for each use…</p>';
    const to = this._name(c.to);
    const items = c.review?.items || [];
    const saving = c.phase === "saving";
    const check = (action, x, on, label, lines) =>
      `<label class="check use"><input type="checkbox" data-action="${action}" data-id="${esc(x)}" ${on ? "checked" : ""} ${saving ? "disabled" : ""}><span>${esc(label)}${lines.map((l) => `<span class="line sub">${esc(l)}</span>`).join("")}</span></label>`;
    const choice = (x, i) => {
      const automation = i.kind === "automation" || i.kind === "script";
      const ids = x.notes?.includes("ids") ? ["Its device IDs become entity IDs."] : [];
      return check("delete-use", x.id, c.selected.has(x.id), automation ? `Where it controls ${g.name}` : this._choiceText(x, i, g)[0], ids);
    };
    const row = (i) => {
      const p = c.progress[`use:${i.kind}:${i.key}`];
      const states = { saving: "Saving…", saved: "Changed", failed: "Not changed" };
      return `<div class="place">${this._itemRow(i, [p?.text].filter(Boolean), p ? `<span class="m-state${p.state === "failed" ? " bad" : ""}">${states[p.state]}</span>` : "")}${i.choices.map((x) => choice(x, i)).join("")}${i.change ? this._diffHtml(i, c.review.names) : ""}</div>`;
    };
    const part = (title, text, html) => (html ? `<div><h3>${esc(title)}</h3>${text ? `<p class="muted">${esc(text)}</p>` : ""}${html}</div>` : "");
    const uses = items.filter((i) => i.choices.length).map(row).join("");
    const left = this._leftRows(items.filter((i) => i.left.length), c, (i) => Object.keys(APART).filter((n) => i.left.includes(n)).map((n) => APART[n]), false) + this._handFoot(c, false);
    const on = (c.review?.off || []).map((x) => check("delete-on", x, c.on.has(x), `Turn on ${this._name(x)}`, ["It is off now."])).join("");
    const rest = g.members.map((m) => m.entity_id).filter((x) => x !== c.to).map((x) => this._name(x));
    const head = (c.notice ? alertBox("warning", "", c.notice) : "") + (c.error ? alertBox("error", "", c.error) : "");
    return `<div class="d-head"><div class="d-title"><h2>Delete ${esc(g.name)}</h2></div></div>
      <div aria-live="polite">${head}</div>
      <p>${esc(to)} stays, and can take the place of ${esc(g.name)}. ${esc(listed(rest))} then ${rest.length === 1 ? "does" : "do"} not follow it any more${on ? ", unless an automation does this" : ""}.</p>
      <div class="two"><div class="stack">${part(`Will use ${to}`, `They use ${g.name} now. What you clear stops working.`, uses) || `<div><p class="muted">Nothing that Group Manager can change uses ${esc(g.name)}.</p></div>`}</div>
      <div class="stack">${part("Automations from before", `They make the other lights follow ${to}.`, on)}
      ${part("Change these yourself", "They still use the group, and stop working when it is deleted.", left)}</div></div>
      ${this._foot(this._deleteSum(c, g), `<button class="btn plain" data-action="back">Cancel</button><button class="btn danger" data-action="run-delete" ${c.phase !== "review" || c.waiting || !c.review ? "disabled" : ""}>${saving ? "Deleting…" : "Delete group"}</button>`)}`;
  }

  // ---- a hybrid group for a native group that Home Assistant uses ----

  // What uses the entity of this native group through Home Assistant. A remote in the same
  // network does not count: it does not know the entity. Empty for the native part of a group.
  _wrapFor(g) {
    return !this._isNative(g) || !this._canUse(g) || this._wholeOf(g.entity_id) ? [] : this._usedThroughHa(g);
  }

  // The same for the native part of a hybrid group: what still uses the native group by itself.
  _strayFor(g) {
    const part = this._partOf(g);
    return part && this._canUse(g) ? this._usedThroughHa(part) : [];
  }

  _strayDismissed(g) {
    return (this._data?.dismissed || []).includes(`part:${g.entity_id}`);
  }

  // on the page of a hybrid group
  _strayHtml(g) {
    const uses = this._strayFor(g);
    if (!uses.length || this._strayDismissed(g)) return "";
    const more = uses.length - 3;
    const one = uses.length === 1;
    const part = this._partOf(g);
    const name = part.name === g.name ? part.entity_id : part.name;
    return alertBox(
      "info",
      "Something still uses the native group",
      `${listed(more > 1 ? [...uses.slice(0, 3), `${more} others`] : uses)} ${one ? "uses" : "use"} ${name} and not this hybrid group. Use the hybrid group there. Then you change ${one ? "it" : "them"} only one time: the entity ID stays the same if you replace the lights later.`,
      `<div class="alert-actions"><button class="btn outlined" ${this._open("use-group", g.id)}>Show what to change</button><button class="btn plain" data-action="dismiss-part" data-id="${esc(g.entity_id)}">Dismiss</button></div>`,
    );
  }

  // the names of what uses the entity of a group through Home Assistant
  _usedThroughHa(g) {
    this._index();
    const controls = (this._controls.get(g.entity_id) || []).filter((c) => this._controlsNow(c) && !CONTROLS[c.kind]?.byDevice);
    return [...new Set([...controls.map((c) => c.name), ...this._screensOf(g.entity_id).map((x) => x.screen.name)])];
  }

  // The name on the card of the group. The entity can have another one.
  _fitName(fit) {
    return this._groupOf(fit.target)?.name || this._name(fit.target);
  }

  _wrapDismissed(g) {
    return (this._data?.dismissed || []).includes(`hybrid:${g.entity_id}`);
  }

  // on the page of a native group
  _wrapHtml(g) {
    const uses = this._wrapFor(g);
    if (!uses.length || this._wrapDismissed(g)) return "";
    const more = uses.length - 3;
    const who = listed(more > 1 ? [...uses.slice(0, 3), `${more} others`] : uses);
    return alertBox(
      "info",
      "We recommend a hybrid group here",
      `${who} ${uses.length === 1 ? "uses" : "use"} this group through Home Assistant. With a hybrid group, ${uses.length === 1 ? "it uses" : "they use"} an entity ID that stays the same if you replace the lights later, for example with Matter lights. The hybrid group still needs only one command. You see a preview first.`,
      `<div class="alert-actions"><button class="btn outlined" ${this._open("add-to", `${g.entity_id}|${ONLY}`)}>Create hybrid group</button><button class="btn plain" data-action="dismiss-wrap" data-id="${esc(g.entity_id)}">Dismiss</button></div>`,
    );
  }

  // ---- a Home Assistant group as a Group Manager group, and back ----

  // The entity stays the same, so nothing that uses the group changes.
  _canBeOwn(g) {
    return g?.source === "helper" && g.domain === "light" && !!this._state(g.entity_id);
  }

  _ownDismissed(g) {
    return (this._data?.dismissed || []).includes(`own:${g.entity_id}`);
  }

  // on the page of a group
  _typeHtml(g) {
    if (g.source === "own")
      return g.members.some((m) => m.entity_id.startsWith("switch.")) ? "" : `<button class="btn plain" data-action="to-helper" data-id="${esc(g.id)}">Change to a Home Assistant group</button>`;
    if (!this._canBeOwn(g)) return "";
    const open = this._open("own-group", g.id);
    if (this._ownDismissed(g)) return `<button class="btn plain" ${open}>Change to a Group Manager group</button>`;
    return alertBox(
      "info",
      "This can be a Group Manager group",
      "Then its light shows each lamp, and the group can also contain switches. Nothing that uses the group changes. You see a preview first.",
      `<div class="alert-actions"><button class="btn outlined" ${open}>Show preview</button><button class="btn plain" data-action="dismiss-own" data-id="${esc(g.id)}">Dismiss</button></div>`,
    );
  }

  _ownHtml(id) {
    const g = this._groupById(id);
    if (!g) return GONE;
    if (this._change?.kind !== "own-group" || this._change.id !== id) this._change = { kind: "own-group", id, phase: "review", error: "" };
    const c = this._change;
    const saving = c.phase === "saving";
    const facts = this._factsOf(g);
    const gone = this._gone(g);
    const lamps = facts.leaves.filter((x) => !gone.includes(x));
    const uses = [...new Set([...this._groupControls(g.entity_id), ...this._screensOf(g.entity_id).map((x) => x.screen.name)])];
    const inside = g.members.map((m) => this._groupOf(m.entity_id)).filter((x) => x && this._isNative(x));
    const rows = (list) => `<ul class="changes">${list.filter(Boolean).map((x) => `<li>${esc(x)}</li>`).join("")}</ul>`;
    return `<div class="d-head"><div class="d-title"><h2>Change ${esc(g.name)} to a Group Manager group</h2></div></div>
      <div aria-live="polite">${c.error ? alertBox("error", "The group did not change", c.error) : ""}</div>
      ${gone.length ? alertBox("info", "", goneText(gone)) : ""}
      <div class="two"><div class="stack">
      <div><h3>What changes</h3>${rows([
        `The light ${g.name} shows each of its lights.`,
        "You can add switches. They turn on and off with the lights.",
        "Group Manager controls the group. If you remove Group Manager, the group goes too.",
      ])}</div>
      <div><h3>The light shows ${esc(this._counted(lamps))}</h3>${lamps.map((x) => this._memberRow(this._member(x) || { entity_id: x, name: this._name(x), protocol: this._talks(x).protocol })).join("")}</div></div>
      <div class="stack"><div><h3>What stays the same</h3>${rows([
        `The entity ID ${g.entity_id}, and its name, area, icon, labels, and voice assistants.`,
        inside.length && `${listed(inside.map((x) => x.name))} still ${inside.length === 1 ? "gets" : "get"} one command for all ${inside.length === 1 ? "its" : "their"} lights.`,
        this._linkOf(g)?.enabled && "Group Manager keeps the lights together.",
        "You can change the group back while it has no switches.",
      ])}</div>
      <div><h3>Uses the group</h3><p>${uses.length ? `${esc(listed(uses))} ${uses.length === 1 ? "continues" : "continue"} to work without a change.` : "No remote, automation, or dashboard found."}</p></div></div></div>
      ${this._foot(`1 group will change. ${UNDO}`, `<button class="btn plain" data-action="back">Cancel</button><button class="btn accent" data-action="run-own" data-id="${esc(id)}" ${saving ? "disabled" : ""}>${saving ? "Changing…" : "Change group"}</button>`)}`;
  }

  // To the other type; the page follows the group, which gets a new id here.
  async _changeType(entryId, name, undo = true) {
    const { entry_id: entry, id } = await this._hass.connection.sendMessagePromise({ type: "group_manager/helper/change", entry_id: entryId });
    if (["group", "own-group"].includes(this._page?.kind) && this._page.id.endsWith(`:${entryId}`) && !this._draft) this._toGroup(id);
    const back = () => this._changeType(entry, name, false).catch((err) => this._toast(`Could not change ${name}: ${reason(err)}`));
    this._toast(undo ? `${name} is now a ${SOURCES[id.split(":")[0]].label}` : "Change undone", undo ? back : undefined, () => [this._typeLine(name, id.startsWith("own:") ? "helper" : "own")]);
  }

  async _runOwn(g) {
    const c = this._change;
    if (!g || c?.kind !== "own-group" || c.phase === "saving") return;
    Object.assign(c, { phase: "saving", error: "" });
    this._renderLive();
    try {
      await this._changeType(g.entry_id, g.name);
      c.phase = "done";
    } catch (err) {
      Object.assign(c, { phase: "review", error: reason(err) });
      this._renderLive();
    }
  }

  // ---- add lights to a group that exists ----

  // The hybrid group that a light or native group leads already; else the light or group itself.
  _homeOf(entityId) {
    const whole = this._wholeOf(entityId);
    if (whole) return whole.entity_id;
    const homes = (this._data?.groups || []).filter((g) => g.editable && this._linkOf(g)?.enabled && this._linkOf(g).leaders.includes(entityId));
    return homes.length === 1 ? homes[0].entity_id : entityId;
  }

  _linkOf(g) {
    return this._data?.links?.[g?.id] || null;
  }

  // The group that a suggestion fits in, and what to add to it: {target, ids}; null if there is none.
  _fits(s) {
    const ids = s.members.map((m) => m.entity_id);
    if (s.follow) return { target: this._homeOf(s.follow.leader), ids };
    if (this._existing(s)) return null;
    this._index();
    const usable = (this._data?.groups || []).filter((g) => this._canUse(g) && g.domain === s.domain);
    const inside = usable.filter((g) => ids.includes(g.entity_id));
    if (inside.length > 1) return null; // which one is the user's choice
    const buttons = (id) => {
      const controls = (this._controls.get(id) || []).filter((c) => this._controlsNow(c));
      return controls.length && controls.every((c) => this._hasButtons(c)) ? JSON.stringify(controls.map((c) => [c.id, c.does[id]])) : "";
    };
    let found = inside;
    if (!found.length) found = usable.filter((g) => g.members.length > 1 && g.members.every((m) => ids.includes(m.entity_id)));
    if (!found.length && s.remote && buttons(ids[0])) found = usable.filter((g) => buttons(g.entity_id) === buttons(ids[0]));
    // tiles that are together on a screen: a group with some of these lights is enough, if they are most of it
    if (!found.length && s.screens) {
      const leaves = (g) => this._factsOf(g).leaves;
      const both = (g) => leaves(g).filter((id) => ids.includes(id)).length;
      const [best] = usable.filter((g) => !this._wholeOf(g.entity_id) && both(g) > 1 && both(g) * 2 >= leaves(g).length).sort((a, b) => both(b) - both(a) || !!b.editable - !!a.editable);
      const more = best ? ids.filter((id) => !leaves(best).includes(id)) : [];
      return more.length ? { target: best.entity_id, ids: more } : null;
    }
    const [g] = found.sort((a, b) => !!b.editable - !!a.editable || b.members.length - a.members.length);
    const rest = g ? ids.filter((id) => id !== g.entity_id && !g.members.some((m) => m.entity_id === id)) : [];
    return rest.length ? { target: g.entity_id, ids: rest } : null;
  }

  _openAdd({ target = "", ids = [] }) {
    return this._open("add-to", `${target}|${ids.join(",")}`);
  }

  // phase: pick, loading, review, saving or done. steps: what is done, for Try again and for Undo.
  async _loadAdd(id) {
    const [target, list] = id.split("|");
    const only = list === ONLY; // the group is for its entity ID: it has no other lights yet
    const ids = only ? [] : list.split(",").filter(Boolean);
    const c = { kind: "add-to", id, target, ids, only, phase: "loading", picked: new Set(), search: "", use: null, selected: null, off: new Set(), replaces: [], missing: [], keep: false, open: new Set(), progress: {}, steps: {}, error: "", notice: "", undone: false };
    this._change = c;
    if (!target || (!ids.length && !only)) {
      c.phase = "pick";
      return;
    }
    const g = this._groupOf(target);
    const follow = this._suggestions().find((s) => s.follow && this._fits(s).target === target && s.members.some((m) => ids.includes(m.entity_id)))?.follow;
    c.domain = [target, ...ids].some((x) => x.startsWith("light.")) ? "light" : "switch";
    // else a new group goes around it; a switch group cannot contain a light
    c.group = !only && g?.editable && (g.domain === "light" || c.domain === "switch") ? g : null;
    // a Home Assistant light group cannot contain a switch
    c.own = c.group?.source === "helper" && c.domain === "light" && ids.some((x) => x.startsWith("switch."));
    c.name = c.group ? g.name : only ? this._name(target) : `${this._name(target)} all`;
    c.linked = !!this._linkOf(c.group)?.enabled;
    // a group with only a native group in it has nothing that follows yet, so no link
    c.leader = only ? "" : c.group ? this._linkOf(c.group)?.leaders[0] || (g.members.length === 1 && this._nativePart(g)) || "" : follow || this._isNative(g) || this._directly(target).length ? target : "";
    c.keep = !!c.leader && !c.linked;
    // only a group with all of these lights replaces them
    if (follow && (c.keep || c.linked)) Object.assign(c, { replaces: follow.replaces, off: new Set(follow.replaces), missing: follow.missing });
    try {
      Object.assign(c, await this._previewAdd(c));
      c.selected = new Set((c.use?.items || []).flatMap((i) => i.choices).filter((x) => x.selected).map((x) => x.id));
    } catch (err) {
      c.error = reason(err);
    }
    c.phase = "review";
    if (this._change === c) this._renderLive();
  }

  // What the steps change, from the backend. It changes nothing.
  async _previewAdd(c) {
    const selected = c.selected ? { selected: [...c.selected] } : {};
    const where = c.group ? { group: c.group.id } : { group: "", part: c.target, name: c.name, domain: c.domain, skip: c.replaces };
    return { use: await this._useSend("preview", { ...where, ...selected, ...(c.ids.length ? { add: c.ids } : {}) }) };
  }

  async _refreshAdd() {
    const c = this._change;
    if (c?.kind !== "add-to" || c.phase !== "review") return;
    const asked = (c.asked = (c.asked || 0) + 1);
    c.waiting = true;
    this._renderLive();
    try {
      const fresh = await this._previewAdd(c);
      if (asked !== c.asked) return;
      Object.assign(c, fresh, { error: "" });
    } catch (err) {
      if (asked !== c.asked) return;
      c.error = reason(err);
    }
    c.waiting = false;
    if (this._change === c) this._renderLive();
  }

  // a new group around another one is in the same area
  _addArea(c) {
    return this._areaOf(c.target) || this._newArea([c.target, ...c.ids]);
  }

  // the remotes that control it without Home Assistant
  _directly(entityId) {
    this._index();
    return [...new Set((this._controls.get(entityId) || []).filter((c) => !c.warning && CONTROLS[c.kind]?.byDevice).map((c) => c.name))];
  }

  _addSum(c) {
    const count = (c.use?.items || []).filter((i) => i.change).length;
    return [
      c.group ? "1 group will change." : "1 group will be created.",
      count ? `${plural(count, "place")} will change.` : "",
      c.off.size ? `${plural(c.off.size, "automation")} will be turned off, not deleted.` : "",
      UNDO,
    ].filter(Boolean).join(" ");
  }

  async _startAdd(c) {
    if (c.name.trim()) return this._runAdd(c);
    c.error = "Enter a name for the group.";
    this._renderLive();
    this.shadowRoot?.querySelector('[data-add="name"]')?.focus();
  }

  // One step after the other. A step that is done does not run again.
  async _runAdd(c) {
    if (this._change !== c || c.phase === "saving" || c.waiting) return;
    Object.assign(c, { phase: "saving", error: "", notice: "", undone: false });
    this._renderLive();
    const step = async (name, act) => {
      if (c.steps[name]) return;
      c.now = name;
      this._renderLive();
      await act();
      c.steps[name] = true;
    };
    const call = (message) => this._hass.connection.sendMessagePromise(message);
    try {
      if (!Object.keys(c.steps).length) {
        const fresh = await this._previewAdd(c);
        if (!same(fresh, { use: c.use })) {
          Object.assign(c, fresh, { phase: "review", notice: "Something changed since you opened this page. Check the list again." });
          this._renderLive();
          return;
        }
      }
      const change = async () => {
        c.group = { ...c.group, ...(await call({ type: "group_manager/helper/change", entry_id: c.group.entry_id })) };
      };
      if (c.own) await step("own", change);
      await step("group", async () => {
        if (c.group) {
          c.members = this._present(c.group);
          await call(this._memberMessage(c.group, [...c.members, ...c.ids]));
          c.made = c.group.id;
        } else {
          const { entry_id: entry, id: made } = await call({ ...this._saveMessage({ mode: "create", domain: c.domain, name: c.name.trim(), entities: [c.target, ...c.ids], hide_members: false, all: false, area: this._addArea(c) }) });
          Object.assign(c, { entry, made });
        }
      });
      if (c.keep)
        await step("keep", () => {
          const found = c.group || this._isNative(this._groupOf(c.target)) || this._directly(c.target).length;
          return call({ type: "group_manager/link/set", group: c.made, enabled: true, ...(found ? {} : { leaders: [c.target] }) });
        });
      if (c.use && c.selected.size)
        await step("use", async () => {
          const { items } = await this._useSend("start", { group: c.made, selected: [...c.selected], ...(c.group ? {} : { part: c.target, skip: c.replaces }), ...(c.ids.length ? { add: c.ids } : {}) });
          await this._saveAdd(c, "use", items);
        });
      // only now: until the group works, the automations do
      if (c.off.size && (c.keep || c.linked))
        await step("off", async () => {
          await this._hass.callService("automation", "turn_off", { entity_id: [...c.off] });
        });
    } catch (err) {
      c.error = reason(err);
    }
    c.phase = "done";
    this._renderLive();
    if (c.error) {
      if (this._page?.id !== c.id) this._toast(`Could not ${c.only ? "finish" : "add everything to"} ${c.name}. Open the page and try again.`);
    } else this._toast(c.only ? `${c.name} created` : `${this._counted(c.ids)} added to ${c.name}`, () => this._undoAdd(c), () => this._backLines(c));
  }

  _memberMessage(g, entities) {
    return this._saveMessage({ mode: "edit", entryId: g.entry_id, name: g.name, entities, hide_members: !!g.options?.hide_members, all: !!g.options?.all });
  }

  // Save each place of one step. A place that fails does not stop the others.
  async _saveAdd(c, part, items) {
    c[`${part}Items`] = items.filter((i) => i.change);
    for (const item of c[`${part}Items`]) {
      const key = `${part}:${item.kind}:${item.key}`;
      c.progress[key] = { state: "saving" };
      this._renderLive();
      try {
        await this._saveItem(item);
        c.progress[key] = { state: "saved" };
      } catch (err) {
        c.progress[key] = { state: "failed", text: reason(err) };
      }
    }
  }

  // The steps back, the last one first. It stops where something still needs a step.
  async _undoAdd(c) {
    if (c.phase !== "done" || c.undone || this._change?.phase === "saving") return;
    const call = (message) => this._hass.connection.sendMessagePromise(message);
    const { steps } = c;
    Object.assign(c, { phase: "saving", undone: true, error: "", now: "undo" });
    if (this._page?.kind === "add-to" && this._page.id === c.id) this._change = c;
    this._renderLive();
    const failed = (part) => (c[`${part}Items`] || []).filter((i) => c.progress[`${part}:${i.kind}:${i.key}`]?.state === "failed").map((i) => i.name);
    try {
      const hand = steps.group && !c.group ? this._hand(c) : [];
      if (hand.length) {
        const states = await this._askHand(hand);
        const moved = hand.filter((_, n) => states[n].includes("done")).map((i) => i.name);
        if (moved.length) throw new Error(`You changed ${listed(moved)} to the group, so the group stays. Change ${moved.length === 1 ? "it" : "them"} back first.`);
      }
      if (steps.off) await this._hass.callService("automation", "turn_on", { entity_id: [...c.off] });
      delete steps.off;
      if (steps.use) {
        const saved = c.useItems.filter((i) => c.progress[`use:${i.kind}:${i.key}`]?.state === "saved").map((i) => ({ ...i, before: i.after, after: i.before }));
        await this._saveAdd(c, "use", saved);
        if (failed("use").length) throw new Error(`${listed(failed("use"))} still ${failed("use").length === 1 ? "uses" : "use"} the group, so the group stays.`);
      }
      delete steps.use;
      if (steps.keep && c.group) await call({ type: "group_manager/link/set", group: c.made, enabled: false });
      delete steps.keep;
      if (steps.group) await call(c.group ? this._memberMessage(c.group, c.members) : { type: "group_manager/helper/delete", entry_id: c.entry });
      delete steps.group;
      if (steps.own) await call({ type: "group_manager/helper/change", entry_id: c.group.entry_id });
      delete steps.own;
    } catch (err) {
      c.error = reason(err);
    }
    c.phase = "done";
    this._renderLive();
    this._toast(c.error ? `Could not undo everything: ${c.error}` : "Change undone");
  }

  _addHtml(id) {
    if (this._change?.kind !== "add-to" || this._change.id !== id) this._loadAdd(id);
    const c = this._change;
    if (c.phase === "pick") return this._pickHtml(c);
    if (c.phase === "loading") return '<p class="muted" role="status">Looking for each use…</p>';
    const target = this._name(c.target);
    const native = this._isNative(this._groupOf(c.target));
    const linked = c.linked || c.keep;
    const live = c.phase === "review";
    const added = c.ids.map((x) => this._name(x));
    const g = { domain: c.group?.domain || c.domain, name: c.name, members: [...new Set([...(c.group ? c.members || c.group.members.map((m) => m.entity_id) : [c.target]), ...c.ids])].map((entity_id) => ({ entity_id })) };
    const states = { saving: "Saving…", saved: c.undone ? "Undone" : "Changed", failed: c.undone ? "Not undone" : "Not changed" };
    // mine: the choices that belong here; without it, what changed
    const rows = (part, items, mine) =>
      items
        .map((i) => {
          const p = c.progress[`use:${i.kind}:${i.key}`];
          const own = mine ? i.choices.filter(mine) : [];
          const choices = own.map((x) => this._addChoice(c, x, i, g)).join("");
          const diff = !mine || own.some((x) => c.selected.has(x.id)) ? this._diffHtml(i, c.use?.names, part) : "";
          return `<div class="place">${this._itemRow(i, [i.notes?.includes("template") && "Check this: it has a template.", p?.text].filter(Boolean), p ? `<span class="m-state${p.state === "failed" ? " bad" : ""}">${states[p.state]}</span>` : "")}${choices}${diff}</div>`;
        })
        .join("");
    const part = (title, text, body) => (body ? `<div><h3>${title}</h3>${text ? `<p class="muted">${esc(text)}</p>` : ""}${body}</div>` : "");
    const check = (action, on, label, lines, entity = "", can = true) => `<label class="check use"><input type="checkbox" data-action="${action}" data-id="${esc(entity)}" ${on ? "checked" : ""} ${live && can ? "" : "disabled"}><span>${esc(label)}${lines.map((l) => `<span class="line sub">${esc(l)}</span>`).join("")}</span></label>`;

    // the group
    const facts = this._facts([...(c.group ? c.group.members.map((m) => m.entity_id) : [c.target]), ...c.ids], c.domain);
    const members = [...(c.group ? [] : [c.target]), ...c.ids].map((x) => this._useRow([x === c.target ? (native ? "Native part: one command" : "Leading light") : c.domain === "light" && x.startsWith("switch.") ? "New: only on and off" : "New"], this._groupOf(x) ? "Group" : capital(DOMAINS[x.split(".")[0]].one), this._name(x), "")).join("");
    const nameField = c.group || !live ? "" : `<label class="field">Name of the new group *<input type="text" data-add="name" required value="${esc(c.name)}"><span class="sub">Entity ID: ${esc(groupId(c.domain, c.name))}</span><span class="line sub">Area: ${esc(this._areaName(this._addArea(c)) || NO_AREA)}</span></label>`;
    const near = native ? c.ids.filter((x) => this._talks(x).network && this._talks(x).network === this._talks(this._groupOf(c.target).members[0].entity_id).network) : [];
    const better = near.length ? alertBox("info", "One command can be enough", `${listed(near.map((x) => this._name(x)))} ${near.length === 1 ? "is" : "are"} on the same Zigbee network. Add ${near.length === 1 ? "it" : "them"} to ${target} in ${SOURCES[this._talks(near[0]).app].where} instead.`) : "";

    // where things are used
    const useItems = c.useItems || (c.use?.items || []).filter((i) => (live ? i.choices.length : i.change));
    const theirs = (x) => !x.added;
    const cards = live ? useItems.filter((i) => i.choices.some((x) => x.added)) : [];
    const cardIds = cards.flatMap((i) => i.choices).filter((x) => x.added).map((x) => x.id);
    const allCards = cardIds.every((x) => c.selected.has(x));
    const useLeft = (c.use?.items || []).filter((i) => i.left.length);
    const remotes = useLeft.filter(DIRECT);
    const rest = useLeft.filter((i) => !DIRECT(i));
    const also = c.group ? this._groupControls(c.group.entity_id) : [];
    const boards = c.group ? this._screensOf(c.group.entity_id).map((x) => x.screen.name) : [];
    const directly = this._directly(c.leader);

    // the head
    let head = c.notice ? alertBox("warning", "", c.notice) : "";
    let actions;
    if (c.phase === "done") {
      const failed = this._failed(c).length;
      if (c.error) head = alertBox("error", c.undone ? "Could not undo everything" : "The change stopped", `${c.error} What is not changed continues to work.`);
      else if (c.undone) head = alertBox("info", "Change undone", "Everything is as before.");
      else {
        head = c.only
          ? alertBox("info", `${c.name} is ready`, `Its entity ID stays the same if you replace the lights later. Then select Edit group, remove ${target}, and select the new lights.`)
          : alertBox("info", `${c.name} now controls all of them`, `Use ${c.name} on dashboards, in automations, and with voice assistants, as one light.`);
        if (failed) head += alertBox("warning", `${plural(failed, "place")} did not change`, "Check the list below. What is not changed continues to work as before.");
      }
      const again = c.error && !c.undone;
      const shown = c.made && !c.undone && this._groupById(c.made);
      actions = `${Object.keys(c.steps).length && !c.undone ? '<button class="btn plain" data-action="undo-add">Undo</button>' : ""}${shown ? `<button class="btn plain" ${this._open("group", c.made)}>Show group</button>` : ""}<button class="btn ${again ? "plain" : "accent"}" data-action="back">Close</button>${again ? '<button class="btn accent" data-action="retry-add">Try again</button>' : ""}`;
    } else {
      if (c.error) head += alertBox("error", "", c.error);
      const saving = c.phase === "saving";
      actions = `<button class="btn plain" data-action="back">Cancel</button><button class="btn accent" data-action="run-add" ${saving || c.waiting || (!c.group && !c.use) ? "disabled" : ""}>${saving ? (c.undone ? "Undoing…" : "Changing…") : c.group ? `Add to ${esc(c.name)}` : "Create group"}</button>`;
    }
    const gone = c.group ? this._gone(c.group) : [];
    const why = c.only
      ? `Group Manager makes a new group with ${target} in it. Automations and dashboards use the entity ID of the new group. If you replace the lights later, for example with Matter lights, you change only the group. ${target} stays, and still needs only one command. Scenes, and the triggers and conditions of automations, do not change.`
      : c.group
      ? `${c.name} then also controls ${listed(added)}.`
      : native
        ? `${target} is a native group, so it can contain only lights of its own Zigbee network. Group Manager makes a new group with ${target} and ${listed(added)} in it. ${target} stays, and still needs only one command.`
        : `Group Manager makes a new group with ${target} and ${listed(added)} in it.`;
    const follows = c.keep || (live && c.leader && !c.linked)
      ? check("add-keep", c.keep, "Keep the lights together", [
          `When a remote controls ${this._name(c.leader)} without the group, Group Manager switches the other lights too, with the same brightness and color.`,
          directly.length ? `Necessary for ${listed(directly)}.` : "",
          "This works only while Group Manager is installed.",
        ].filter(Boolean))
      : "";
    const offs = c.replaces
      .map((x) => check("add-off", c.off.has(x) && linked, `Turn off ${this._name(x)}`, [linked ? "The group does this now. You can turn it on again at any time." : "Only possible if Group Manager keeps the lights together."], x, linked))
      .join("");
    return `<div class="d-head"><div class="d-title"><h2>${c.only ? `Create a hybrid group for ${esc(target)}` : `Add ${esc(this._counted(c.ids))} to ${esc(c.group ? c.name : target)}`}</h2></div></div>
      <div aria-live="polite">${head}</div>
      ${live ? `<p>${esc(why)}</p>` : ""}${live && gone.length ? alertBox("info", "", goneText(gone)) : ""}${live && c.own ? alertBox("info", `${c.name} will change to a Group Manager group`, OWN_WHY) : ""}
      <div class="two"><div class="stack">
      <div>${nameField}<div class="kind-box ${facts.kind}"><strong>${esc(facts.label)}</strong><div>${esc(facts.text)}</div></div>${better}${members}</div>
      ${part("Keep together", "", follows)}
      ${part("Automations that are not necessary any more", "", offs)}
      ${c.missing.length && live ? "<div>" + alertBox("info", "", `${listed(c.missing)} ${c.missing.length === 1 ? "does" : "do"} not exist any more, but these automations still name ${c.missing.length === 1 ? "it" : "them"}.`) + "</div>" : ""}</div>
      <div class="stack">
      ${live ? part("Will use the new group", `They control or show only ${target} now.`, rows("use", useItems.filter((i) => i.choices.some(theirs)), theirs)) : part("Places that change", "", rows("use", useItems))}
      ${cards.length ? `<div><div class="h-row"><h3>Cards of the added lights</h3><button class="btn plain" data-action="add-cards" aria-label="${allCards ? "Clear" : "Select"} all: Cards of the added lights">${allCards ? "Clear all" : "Select all"}</button></div><p class="muted">They show the added lights separately, and stay as they are. Select a card to show ${esc(c.name)} there instead.</p>${rows("cards", cards, (x) => x.added)}</div>` : ""}
      ${part("Also controls the new members", `They use ${c.name} already.`, [...also, ...boards].length ? `<p>${esc(listed([...new Set([...also, ...boards])]))}</p>` : "")}
      ${linked || !remotes.length ? "" : part(c.only ? "Works without a change" : `Controls only ${esc(target)}`, c.only ? `They control ${target} directly, and it has the same lights. Keep this connection.` : `They control ${target} directly, and not the other lights. To control all of them, select Keep the lights together.`, remotes.map((i) => this._itemRow(i, [])).join(""))}
      ${linked ? part("Works without a change", `They control only ${target}. The other lights follow.`, [...remotes, ...rest.filter((i) => !i.steps?.length)].map((i) => this._itemRow(i, [])).join("")) : ""}
      ${linked && !rest.some((i) => i.steps?.length) ? "" : part("Change these yourself", c.only ? `They continue to use ${target}, and work as before. Change them before you replace the lights.` : `They continue to use only ${target}.`, this._leftRows(linked ? rest.filter((i) => i.steps?.length) : rest, c, (i) => Object.keys(APART).filter((n) => i.left.includes(n)).map((n) => APART[n])) + this._handFoot(c))}
      </div></div>
      ${this._foot(c.phase === "done" ? "" : this._addSum(c), actions)}`;
  }

  _addChoice(c, x, item, g) {
    let [label, ...lines] = this._choiceText(x, item, g).filter(Boolean);
    if ((item.kind === "automation" || item.kind === "script") && x.mode !== "template") label = `Where it controls ${listed(x.lights)}`;
    return `<label class="check use"><input type="checkbox" data-action="add-use" data-id="${esc(x.id)}" ${c.selected.has(x.id) ? "checked" : ""}><span>${esc(label)}${lines.map((l) => `<span class="line sub">${esc(l)}</span>`).join("")}</span></label>`;
  }

  // Select the group for a light, or the lights for a group.
  _pickHtml(c) {
    const area = this._areaOf(c.target || c.ids[0]);
    const q = c.search.trim().toLowerCase();
    const near = (a, b) => (b.area === area) - (a.area === area) || b.entity_id.startsWith("light.") - a.entity_id.startsWith("light.") || a.name.localeCompare(b.name);
    const found = (x) => !q || `${x.name} ${x.entity_id} ${this._areaName(x.area)}`.toLowerCase().includes(q);
    const search = `<input type="search" data-add="search" value="${esc(c.search)}" placeholder="Search by name or area" aria-label="Search">`;
    if (!c.target) {
      const switches = c.ids.every((x) => x.startsWith("switch."));
      const groups = (this._data?.groups || [])
        .filter((g) => this._canUse(g) && (g.domain === "light" || switches) && (g.editable || this._homeOf(g.entity_id) === g.entity_id) && !c.ids.every((x) => g.members.some((m) => m.entity_id === x)))
        .map((g) => ({ g, name: g.name, entity_id: g.entity_id, area: g.area_id || this._areaOf(g.entity_id) }))
        .filter(found)
        .sort(near);
      const row = (x) => `<button class="member" data-action="add-pick" data-id="${esc(x.entity_id)}"><span class="m-name"><span class="name">${esc(x.name)}</span><span class="line sub">${esc([this._areaName(x.area), this._counted(x.g.members.map((m) => m.entity_id))].filter(Boolean).join(" · "))}</span></span><span class="m-state sub">${KINDS[this._factsOf(x.g).kind].label}</span>${icon(ICONS.next)}</button>`;
      return `<div class="d-head"><div class="d-title"><h2>Add ${esc(listed(c.ids.map((x) => this._name(x))))} to a group</h2></div></div><p>Select a group. You see a preview first.</p>${search}
        <div>${groups.map(row).join("") || `<p class="muted">${q ? "No results found. Try changing the search." : "No groups yet."}</p>`}</div>
        <div class="actions"><button class="btn plain" data-action="back">Cancel</button><button class="btn outlined" data-action="create-for" data-id="${esc(c.ids.join(","))}">Create new group</button></div>`;
    }
    const g = this._groupOf(c.target);
    const inside = new Set([c.target, ...(g?.members || []).map((m) => m.entity_id)]);
    const lights = this._lights()
      .filter((l) => !inside.has(l.entity_id) && !l.extra)
      .map((l) => ({ entity_id: l.entity_id, name: l.name, area: this._areaOf(l.entity_id) }))
      .filter((x) => found(x) || c.picked.has(x.entity_id))
      .sort(near);
    const row = (x) => `<label class="pick"><input type="checkbox" data-action="add-light" data-id="${esc(x.entity_id)}" ${c.picked.has(x.entity_id) ? "checked" : ""}><span class="m-name">${esc(x.name)}<span class="sub">${esc(this._areaName(x.area) || x.entity_id)}</span></span><span class="sub">${esc([x.entity_id.startsWith("switch.") && g?.domain !== "switch" && "Switch", this._connectionOf(this._connection(x.entity_id)).label].filter(Boolean).join(" · "))}</span></label>`;
    return `<div class="d-head"><div class="d-title"><h2>Add lights to ${esc(this._name(c.target))}</h2></div></div><p>Select lights with any connection. You see a preview first.</p>${search}
      <div class="picker" role="group" aria-label="Lights and switches">${lights.map(row).join("") || '<p class="muted">No results found. Try changing the search.</p>'}</div>
      <div class="actions"><button class="btn plain" data-action="back">Cancel</button><button class="btn accent" data-action="add-next" ${c.picked.size ? "" : "disabled"}>Show preview</button></div>`;
  }

  // The same page with the selection, in place of the list.
  _picked(target, ids) {
    this._go(() => {
      this._page = { kind: "add-to", id: `${target}|${ids.join(",")}` };
      this._moved(0);
    }, true);
  }

  // On the page of a group: a part that a remote controls directly, and the lights that follow it.
  _linkHtml(g) {
    const link = this._linkOf(g);
    if (!link) return "";
    const open = this._leadersOpen === g.id;
    const names = link.leaders.map((id) => this._name(id));
    const others = g.members.map((m) => m.entity_id).filter((id) => !link.leaders.includes(id)).map((id) => this._name(id));
    const more = `<button class="btn plain" data-action="leaders" data-id="${esc(g.id)}" aria-expanded="${open}">${names.length ? "Change leading lights" : "Does a remote control one of these lights directly?"}</button>`;
    const list = open
      ? `<div role="group" aria-label="Leading lights"><p>Select what a remote controls without Home Assistant, for example with a Zigbee or Matter binding. The other lights follow it.</p>${g.members.map((m) => `<label class="check"><input type="checkbox" data-action="leader" data-id="${esc(g.id)}" data-entity="${esc(m.entity_id)}" ${link.leaders.includes(m.entity_id) ? "checked" : ""}>${esc(this._name(m.entity_id))}</label>`).join("")}</div>`
      : "";
    if (!names.length) return `<div>${more}${list}</div>`;
    const directly = [...new Set(link.leaders.flatMap((id) => this._directly(id)))];
    const text = others.length ? `${listed(others)} ${others.length === 1 ? "follows" : "follow"} ${listed(names)}, also when a remote controls ${names.length === 1 ? "it" : "them"} directly.` : "Each of these lights leads the others.";
    return `<div class="kind-box link-box"><div class="h-row"><strong id="keep-label">Keep the lights together</strong><button class="toggle${link.enabled ? " on" : ""}" role="switch" data-action="keep" data-id="${esc(g.id)}" aria-checked="${link.enabled}" aria-labelledby="keep-label"><span></span></button></div>
      <div>${esc(link.enabled ? text : `${directly.length ? `${listed(directly)} ${directly.length === 1 ? "controls" : "control"}` : "A remote can control"} only ${listed(names)}. Turn this on, and the other lights follow.`)}</div>${more}${list}</div>`;
  }

  // leaders: what the user selects; none: what Group Manager finds
  _linkLine(g, enabled, leaders) {
    const link = this._linkOf(g);
    const lead = leaders || link.leaders;
    const names = lead.map((id) => this._name(id));
    const others = g.members.map((m) => m.entity_id).filter((id) => !lead.includes(id)).map((id) => this._name(id));
    if (!enabled) return this._line("link", "Stop keeping the lights together", g.name, `<p>${esc(listed(others))} ${others.length === 1 ? "does" : "do"} not follow ${esc(listed(names))} any more. ${esc(g.name)} still controls all of them.</p>`);
    return this._line("link", link.enabled ? "Change the leading lights" : "Keep the lights together", g.name, `${rowsHtml([...names.map((n) => `${n} leads`), ...others.map((n) => `${n} follows`)])}
      <p>When something controls only ${esc(listed(names))}, Group Manager switches the other lights too, with the same brightness and color. No question comes for this. It works only while Group Manager is installed.</p>`);
  }

  _askLink(g, enabled, leaders, cancel) {
    const build = () => {
      const now = this._groupById(g.id);
      return now && this._linkOf(now) && { title: enabled ? "Keep the lights together?" : "Stop keeping the lights together?", lines: [this._linkLine(now, enabled, leaders)], note: UNDO, label: enabled ? "Keep together" : "Stop keeping together", tone: "accent" };
    };
    return this._preview(build, () => this._setLink(g, enabled, leaders, true), cancel);
  }

  async _setLink(g, enabled, leaders, undo = false) {
    const was = this._linkOf(g);
    const before = was && [was.enabled, was.chosen ? was.leaders : null];
    try {
      await this._hass.connection.sendMessagePromise({ type: "group_manager/link/set", group: g.id, enabled, ...(leaders ? { leaders } : {}) });
      if (undo) this._toast(enabled ? `${g.name} keeps its lights together` : `${g.name} does not keep its lights together any more`, () => this._setLink(g, ...before).then(() => this._toast("Change undone")), () => [this._linkLine(g, ...before)]);
    } catch (err) {
      this._toast(`Could not change ${g.name}: ${reason(err)}`);
      this._renderLive();
    }
  }

  _diffPre(item, names = {}) {
    if (!item.before || !item.after) return "";
    if (!DIFFS.has(item)) DIFFS.set(item, difference(toYaml(item.before, names), toYaml(item.after, names)));
    return marksHtml(DIFFS.get(item), `Changes in ${item.name}`);
  }

  // "Show changes": the lines that go away and the new ones, as in the YAML editor.
  _diffHtml(item, names = {}, of = "use", more = "") {
    if (!item.before || !item.after) return more ? `<div class="place-actions">${more}</div>` : "";
    const key = `${of}:${item.kind}:${item.key}`;
    const open = !!this._change?.open?.has(key);
    let html = "";
    if (open) html = this._diffPre(item, names);
    return `<div class="place-actions"><button class="btn plain" data-action="show-diff" data-id="${esc(key)}" aria-expanded="${open}">${open ? "Hide" : "Show"} changes</button>${more}</div>${html}`;
  }

  _suggestionHtml(id) {
    const s = this._suggestion(id);
    if (!s) return GONE;
    const existing = this._existing(s);
    const { one, many, group } = DOMAINS[s.domain];
    const fit = this._fits(s);
    const into = fit && this._fitName(fit);
    const facts = this._facts([...(s.follow ? [s.follow.leader] : []), ...s.members.map((m) => m.entity_id)], s.domain);
    const what = s.by ? listed(s.by) : this._usedBy(s);
    const hint = existing
      ? alertBox(
          "info",
          `${existing.name} has the same members`,
          `Use ${existing.name} in ${what} in place of the ${s.members.length === 1 ? one : `separate ${many}`}. You see a preview first.`,
          `<div class="alert-actions"><button class="btn outlined" ${this._open("use-group", existing.id)}>Show preview</button><button class="btn plain" ${this._open("group", existing.id)}>Show ${esc(existing.name)}</button></div>`,
        )
      : s.follow
      ? alertBox("info", `${capital(what)} ${s.uses.length === 1 ? "makes" : "make"} ${s.members.length === 1 ? `this ${one}` : `these ${many}`} follow ${s.follow.name}`, `They belong together. Add ${s.members.length === 1 ? "it" : "them"} to ${into}: you then control all of them as one light, and Group Manager keeps them together. You see a preview first.`)
      : fit
      ? alertBox("info", `${into} fits`, `Add ${listed(fit.ids.map((id) => this._name(id)))} to ${into}. ${this._isNative(this._groupOf(fit.target)) ? "This makes a hybrid group with a new entity ID, and automations, dashboards and screens can use it. " : ""}You see a preview first. Or create a new group.`)
      : s.by
      ? alertBox("info", ...this._directAdvice(s))
      : s.screens
      ? alertBox("info", `These ${many} have separate tiles on the ${s.screens.every((x) => x.name === s.screens[0].name) ? "screen" : "screens"} ${what}`, `They are in the same area. With a group, one tile and one automation can control all of them. After you create the group, you see a preview. There you select the tiles that change.`)
      : alertBox(
          "info",
          `${capital(what)} ${s.uses.length === 1 ? "switches" : "switch"} these ${many} together`,
          `Create a group. Then you see a preview, and Group Manager can use the group there in place of the separate ${many}.`,
        );
    const levels = s.uses.filter((u) => u.brightness);
    const dims = levels.length
      ? alertBox("info", "Only some of the lights have a brightness", `${levels.map((u) => `${u.name} turns on some of the lights with ${u.brightness} brightness.`).join(" ")} With a group, all lights get it. Lights that cannot dim only turn on.`)
      : "";
    const use = (u) => {
      const which = this._which(u.entity_id.startsWith("script.") ? "Script" : "Automation", u.name);
      return u.edit_url
        ? `<a class="member" href="${esc(u.edit_url)}" data-action="navigate"><span class="m-name">${which}</span></a>`
        : `<button class="member" data-action="more-info" data-entity="${esc(u.entity_id)}"><span class="m-name">${which}</span></button>`;
    };
    const board = (x) => this._itemRow({ kind: "tessera", name: x.name, url: x.url }, [x.page]);
    return `${this._head(this._suggestionName(s), [[s.follow ? "Suggestion" : `Suggested ${group.toLowerCase()}`, ...facts.protocols]])}
      <div class="two"><div>${hint}${dims}${existing || s.by || s.follow || s.screens ? "" : this._alsoControls(s)}
      ${existing ? "" : `<div class="kind-box ${facts.kind}"><strong>${esc(facts.label)}</strong><div>${esc(facts.text)}</div></div>`}
      <h3>${plural(s.members.length, "member")}</h3>${s.members.map((m) => this._memberRow(m)).join("")}</div>
      ${s.by ? this._controlsHtml(s.members[0].entity_id, DOMAINS[s.domain].one) : `<div><h3>${s.screens ? "Tiles on" : "Used by"}</h3>${s.screens ? s.screens.map(board).join("") : s.uses.map(use).join("")}</div>`}</div>
      <div class="actions"><button class="btn plain" data-action="dismiss" data-id="${esc(s.id)}">${s.dismissed ? "Restore" : "Dismiss"}</button>${
        existing || s.follow ? "" : `<button class="btn ${fit ? "outlined" : "accent"}" data-action="create-suggested" data-id="${esc(s.id)}">Create ${fit ? "new " : ""}group</button>`
      }${fit ? `<button class="btn accent" ${this._openAdd(fit)}>Add to ${esc(into)}</button>` : ""
      }</div>`;
  }

  _toggle(g) {
    if (!g.entity_id) return "";
    const st = this._state(g.entity_id);
    const on = st?.state === "on";
    return `<button class="toggle${on ? " on" : ""}" role="switch" data-action="toggle" data-entity="${esc(g.entity_id)}" ${!st || st.state === "unavailable" ? "disabled" : ""} aria-checked="${on}" aria-label="${esc(g.name)}"><span></span></button>`;
  }

  // The members: the native part with its lights, then the ones that follow it.
  _membersHtml(g) {
    const part = this._partOf(g);
    if (!part) return `<h3>${plural(g.members.length, "member")}</h3>${g.members.map((m) => this._memberRow(m)).join("")}`;
    const rest = g.members.filter((m) => m.entity_id !== part.entity_id);
    return `<div class="stack"><div><h3>${esc(this._counted(part.members.map((m) => m.entity_id)))} in the native part</h3>
      <p class="muted">One command for all of them, through <button class="link" ${this._open("group", part.id)}>${esc(part.name)}</button>.</p>${part.members.map((m) => this._memberRow(m)).join("")}</div>
      ${!rest.length ? "" : `<div><h3>${esc(this._counted(rest.map((m) => m.entity_id)))} that ${rest.length === 1 ? "follows" : "follow"}</h3>
      <p class="muted">Each one gets its own command.</p>${rest.map((m) => this._memberRow(m)).join("")}</div>`}</div>`;
  }

  _detailHtml(id) {
    const g = this._groupById(id);
    if (!g) return this._pending ? '<p class="muted" role="status">Loading the group…</p>' : GONE;
    const facts = this._factsOf(g);
    const gone = this._gone(g);
    const src = SOURCES[g.source] || { label: g.source, where: "" };
    const a = facts.advice;
    const swap =
      a?.ready && !a.whole && g.editable
        ? `<button class="btn accent" data-action="swap" data-id="${esc(g.id)}" ${this._busy ? "disabled" : ""}>Use ${esc(a.ready.name)}</button>`
        : "";
    let actions = "";
    if (g.editable)
      actions = `<button class="btn plain danger-text" data-action="delete" data-id="${esc(g.id)}">Delete</button>
        <button class="btn outlined" data-action="edit" data-id="${esc(g.id)}">Edit group</button>`;
    else if (g.edit_url) actions = `<a class="btn plain" href="${esc(g.edit_url)}" data-action="navigate">Edit in ${esc(src.where || src.label)}</a>`;
    else if (src.where) actions = `<span class="muted">Edit this group in ${esc(src.where)}.</span>`;
    if (this._canUse(g)) actions = `<button class="btn plain" ${this._open("use-group", g.id)}>Change where it is used</button>${actions}${this._isNative(g) && !this._wholeOf(g.entity_id) && !this._wrapHtml(g) ? `<button class="btn outlined" ${this._open("add-to", `${g.entity_id}|${ONLY}`)}>Create hybrid group</button>` : ""}${g.editable ? "" : `<button class="btn outlined" ${this._openAdd({ target: this._homeOf(g.entity_id) })}>Add lights</button>`}`;
    const place = g.entity_id ? this._areaPlace(g.entity_id) : null;
    const controls = this._controlsOf(g.entity_id);
    const part = this._partOf(g);
    const whole = this._wholeOf(g.entity_id);
    return `${this._head(g.name, this._groupMeta(g), this._toggle(g))}
      ${this._areaBox(place)}
      ${whole ? alertBox("info", `This is the native part of ${whole.name}`, whole.members.length > 1 ? `Use ${whole.name} to control all its lights. When something controls only ${g.name}, the other lights follow.` : `Use ${whole.name} in automations and on dashboards. Its entity ID stays the same if you replace the lights later.`, `<button class="btn plain" ${this._open("group", whole.id)}>Show ${esc(whole.name)}</button>`) : ""}
      <div class="two"><div>
      <div class="kind-box ${facts.kind}"><strong>${esc(facts.label)}</strong><div>${esc(facts.text)}</div></div>
      ${gone.length && g.editable ? alertBox("warning", `${plural(gone.length, "member")} not found`, `${listed(gone)} ${gone.length === 1 ? "does" : "do"} not exist any more. If you added the device again, it has a new entity ID. Edit the group, and select the new light or switch.`, `<button class="btn plain" data-action="edit" data-id="${esc(g.id)}">Edit group</button>`) : ""}${this._linkHtml(g)}${this._wrapHtml(g)}${this._strayHtml(g)}${this._typeHtml(g)}${this._useGroupBox(g)}${a ? alertBox("info", a.title, a.text, swap) : ""}
      ${(g.warnings || []).map((w) => alertBox("warning", "", WARNINGS[w] || w)).join("")}
      ${this._membersHtml(g)}</div>
      <div class="stack">${g.entity_id ? this._controlsHtml(g.entity_id, "group", { ...controls, direct: this._controlsOfGroup(g) }) + this._inScenesHtml(g.entity_id, [part, ...controls.through.map((t) => t.group)].filter(Boolean)) + this._alsoOnHtml(g.entity_id, [part, ...controls.through.map((t) => t.group)].filter(Boolean)) : ""}</div></div>
      <div class="actions">${actions}</div>`;
  }

  _memberRow(m) {
    const st = this._state(m.entity_id);
    const group = this._groupOf(m.entity_id);
    const names = { on: "On", off: "Off", unavailable: "Unavailable", unknown: "Unknown" };
    const state = st ? this._hass.formatEntityState?.(st) || names[st.state] || st.state : this._isMissing(m.entity_id) ? "Not found" : "Unavailable";
    const what = group ? "Group" : capital(DOMAINS[m.entity_id.split(".")[0]]?.one || "entity");
    const type = group ? KINDS[this._factsOf(group).kind].label : [!this._isMissing(m.entity_id) && this._protocolLabel(m.protocol), this._switchOf(m.entity_id) && m.protocol !== "switch_as_x" && AS_LIGHT].filter(Boolean).join(" · ");
    // a member opens on this page; one that is not there now, in Home Assistant's dialog
    const open = group ? this._open("group", group.id) : st ? this._open("light", m.entity_id) : `data-action="more-info" data-entity="${esc(m.entity_id)}"`;
    return `<button class="member" ${open}><span class="m-name">${this._which(what, this._name(m.entity_id))}</span>
      <span class="m-state">${esc(state)}<span class="sub">${esc(type)}</span></span>${icon(ICONS.next)}</button>`;
  }

  // ---- areas ----
  // Home Assistant keeps the area in the device, or in the entity if that one is different.

  // Where the area of an entity or a remote is kept; none if Home Assistant has no entry for it.
  // A group can be in the device of a gateway, so only a group that is its own device uses the device.
  _areaPlace(entityId, deviceId = "") {
    const reg = entityId ? this._hass?.entities?.[entityId] : null;
    if (entityId && !reg) return null;
    const id = reg ? reg.device_id : deviceId;
    const device = id && this._hass?.devices?.[id];
    const group = entityId && this._groupOf(entityId);
    if (reg && (reg.area_id || !device || (group && !INTEGRATIONS[group.source]?.group_is_device)))
      return { key: `entity:${entityId}`, entity_id: entityId, set: reg.area_id || "", behind: device?.area_id || "" };
    return device ? { key: `device:${id}`, device_id: id, set: device.area_id || "", behind: "" } : null;
  }

  _areaOf(entityId) {
    const reg = this._hass?.entities?.[entityId];
    return reg?.area_id || this._hass?.devices?.[reg?.device_id]?.area_id || "";
  }

  // The area of a new group: where most of its lights are. If that is not clear, what controls
  // them decides. "": it is not clear, so the user selects one.
  _newArea(entityIds) {
    const most = (areas) => {
      const count = new Map();
      for (const a of areas) if (this._areaName(a)) count.set(a, (count.get(a) || 0) + 1);
      const top = Math.max(0, ...count.values());
      return [...count].filter(([, n]) => n === top).map(([a]) => a);
    };
    const near = most(
      entityIds.flatMap((id) => {
        const leaves = this._groupOf(id) ? [...this._walk([id]).leaves].map((x) => this._areaOf(x)).filter(Boolean) : [];
        return leaves.length ? leaves : [this._areaOf(id)];
      }),
    );
    if (near.length === 1) return near[0];
    const reached = new Set([...entityIds, ...this._walk(entityIds).leaves]);
    const links = this._areaLinks(this._remotes().filter((x) => !x.warning));
    const by = most([...links.remotes.values(), ...links.automations].filter((x) => x.targets.some((t) => reached.has(t)) && (!near.length || near.includes(x.area))).map((x) => x.area));
    return by.length === 1 ? by[0] : "";
  }

  // the area of the new group in the form: the one that the user selected, else the automatic one
  _formArea(d) {
    return d.area ?? this._newArea(d.entities);
  }

  // the same for an item of the start page
  _placeOf(n) {
    if (n.board) return n.board.entity_id ? this._areaPlace(n.board.entity_id) : null;
    if (n.remote) return this._areaPlace("", n.remote.device_id);
    const entityId = n.scene ? n.key : n.col === "group" ? this._groupById(n.key)?.entity_id : n.col === "control" ? n.controls[0].entity_id : n.key;
    return entityId ? this._areaPlace(entityId) : null;
  }

  // Each remote, automation, script, group, light and switch that can have an area, once for each device, with suggestions.
  _areaItems() {
    const items = new Map();
    const add = (what, id, name, entityId, deviceId, used, open) => {
      const place = this._areaPlace(entityId, deviceId);
      if (!place) return;
      if (!items.has(place.key)) items.set(place.key, { ...place, area: place.set || place.behind, what, open, names: [], entities: [], remotes: [], used: false });
      const item = items.get(place.key);
      item.names.push(name);
      (entityId ? item.entities : item.remotes).push(id);
      item.used ||= used;
    };
    const remotes = this._remotes().filter((x) => !x.warning);
    for (const x of remotes) add("Remote", x.id, x.name, "", x.device_id, true, ["control", x.id]);
    // a screen is a device, for example with ESPHome
    for (const s of this._data?.screens || []) if (s.entity_id) add("Screen", s.id, s.name, "", this._hass?.entities?.[s.entity_id]?.device_id, true, null);
    const automations = (this._data?.controls || []).filter((c) => c.entity_id && !this._hasButtons(c) && !c.warning);
    for (const c of new Map(automations.map((x) => [x.entity_id, x])).values()) add(CONTROLS[c.kind].label, c.entity_id, c.name, c.entity_id, "", true, ["control", c.entity_id]);
    for (const g of this._data?.groups || []) if (g.entity_id) add("Group", g.entity_id, g.name, g.entity_id, "", true, ["group", g.id]);
    for (const s of this._data?.scenes || []) if (s.lights.length) add("Scene", s.id, s.name, s.id, "", this._controlsOf(s.id).names.length > 0, ["scene", s.id]);
    for (const l of this._lights()) add(l.entity_id.startsWith("switch.") ? "Switch" : "Light", l.entity_id, l.name, l.entity_id, "", !!(l.controls.names.length || l.controls.through.length), ["light", l.entity_id]);
    const links = this._areaLinks(remotes);
    return [...items.values()]
      .map((x) => ({ ...x, name: x.remotes.length ? x.names[0] : this._short([...new Set(x.names)]), suggested: this._suggestAreas(x, links) }))
      .sort((a, b) => a.name.localeCompare(b.name));
  }

  // what each remote and each automation controls
  _areaLinks(remotes) {
    const area = (x) => this._hass?.devices?.[x.device_id]?.area_id || "";
    return {
      screens: new Map((this._data?.screens || []).map((s) => [s.id, { name: s.name, targets: [...new Set(s.places.flatMap((p) => p.entities))] }])),
      remotes: new Map(remotes.map((x) => [x.id, { name: x.name, area: area(x), targets: [...new Set(x.uses.flatMap((u) => (u.target ? [u.target] : u.control.certain ? Object.keys(u.control.does) : [])))] }])),
      automations: (this._data?.controls || []).filter((c) => !this._hasButtons(c) && !c.warning).map((c) => ({ id: c.entity_id, certain: c.certain, name: c.name, area: this._areaOf(c.entity_id), targets: Object.keys(c.does) })),
    };
  }

  // The areas of what is connected to an item, the best first: [{area, why, sure}]. A nearer
  // connection comes first. sure: more connections of that type are there than in any other area.
  _suggestAreas({ area, entities, remotes }, links) {
    const own = new Set(entities);
    // a group without an area is where its lights are
    const where = (id) => {
      const known = this._areaOf(id);
      if (known || !this._groupOf(id)) return [known];
      return [...new Set([...this._walk([id]).leaves].map((leaf) => this._areaOf(leaf)))];
    };
    const at = (ids) => [...new Set(ids)].filter((id) => !own.has(id)).flatMap((id) => where(id).map((a) => ({ area: a, name: this._groupOf(id)?.name || this._name(id) })));
    const are = (names, text) => `${this._short(names)} ${names.length === 1 ? "is" : "are"} ${text}`;
    const parents = entities.flatMap((id) => this._controlsOf(id).through.map((t) => t.group)).filter((g) => g.entity_id);
    const reached = new Set([...entities, ...parents.map((g) => g.entity_id)]);
    // a screen often has the name of its room; it can have lights of many rooms
    const named = remotes.map((id) => links.screens.get(id)?.name.trim().toLowerCase()).filter(Boolean);
    const tiers = [
      { near: Object.keys(this._hass?.areas || {}).filter((id) => named.includes(this._areaName(id).trim().toLowerCase())).map((id) => ({ area: id, name: this._areaName(id) })), sure: true, why: () => "It has the name of this area" },
      { near: at([...remotes.flatMap((id) => (links.remotes.get(id) || links.screens.get(id))?.targets || []), ...links.automations.filter((x) => own.has(x.id)).flatMap((x) => x.targets)]), sure: !links.automations.some((x) => own.has(x.id) && !x.certain), why: (n) => `It controls ${this._short(n)}` },
      { near: at(entities.filter((id) => this._groupOf(id)).flatMap((id) => this._groupOf(id).members.map((m) => m.entity_id))), sure: true, why: (n) => are(n, "in this group") },
      { near: at(entities.flatMap((id) => (this._sceneOf(id)?.lights || []).filter((l) => l.problem !== "missing").map((l) => l.entity_id))), sure: true, why: (n) => are(n, "in this scene") },
      { near: at(parents.map((g) => g.entity_id)), sure: true, why: (n) => `It is in the ${n.length === 1 ? "group" : "groups"} ${this._short(n)}` },
      { near: [...links.remotes].filter(([id, x]) => !remotes.includes(id) && x.targets.some((t) => reached.has(t))).map(([, x]) => x), sure: true, why: (n) => `${this._short(n)} ${n.length === 1 ? "controls" : "control"} it` },
      { near: links.automations.filter((x) => x.targets.some((t) => reached.has(t))), sure: false, why: (n) => `${this._short(n)} ${n.length === 1 ? "controls" : "control"} it` },
      { near: links.automations.filter((x) => x.targets.some((t) => reached.has(t))).flatMap((x) => at(x.targets.filter((t) => !reached.has(t)))), sure: false, why: (n) => `An automation or script also controls ${this._short(n)}` },
    ];
    const found = new Map();
    for (const { near, sure, why } of tiers) {
      const areas = new Map();
      for (const x of near) if (this._areaName(x.area)) areas.set(x.area, (areas.get(x.area) || new Set()).add(x.name));
      const list = [...areas].sort((a, b) => b[1].size - a[1].size || this._areaName(a[0]).localeCompare(this._areaName(b[0])));
      const first = !found.size;
      list.forEach(([id, names], n) => {
        if (id !== area && !found.has(id)) found.set(id, { area: id, why: why([...names]), sure: first && sure && !n && names.size > (list[1]?.[1].size || 0) });
      });
    }
    return [...found.values()].slice(0, 3);
  }

  _areaItem(key) {
    return this._areaItems().find((x) => x.key === key);
  }

  // the area in the first line of a page: a button that changes it
  _areaLink(place, entityId = "") {
    if (!place) return "";
    const name = this._areaName(place.set || place.behind);
    return `<button class="link" data-action="area" data-id="${esc(place.key)}" data-entity="${esc(entityId)}" aria-label="${name ? `Change area, now ${esc(name)}` : "Set area"}">${esc(name || NO_AREA)}</button>`;
  }

  // on the page of an item without an area: what we suggest, one button for each
  _areaBox(place, entityId = "") {
    if (!place || place.set || place.behind) return "";
    const suggested = this._areaItem(place.key)?.suggested || [];
    const button = (style, action, text, area = "") => `<button class="btn ${style}" data-action="${action}" data-id="${esc(place.key)}" data-entity="${esc(entityId)}" data-area="${esc(area)}">${esc(text)}</button>`;
    if (!suggested.length) return alertBox("info", "", "This item has no area.", button("plain", "area", "Set area"));
    const [first] = suggested;
    return alertBox(
      "info",
      suggested.length === 1 || first.sure ? `Is this in ${this._areaName(first.area)}?` : "In which area is this?",
      `${first.why}.`,
      `<div class="alert-actions">${suggested.map((s, n) => button(n ? "plain" : "outlined", "set-area", `Set ${this._areaName(s.area)}`, s.area)).join("")}${button("plain", "area", "Other area")}</div>`,
    );
  }

  _areaOptions(selected, { suggested = [], none = "" } = {}) {
    const option = (id, name) => `<option value="${esc(id)}" ${id === selected ? "selected" : ""}>${esc(name)}</option>`;
    const first = suggested.map((s) => s.area);
    const others = Object.entries(this._hass?.areas || {})
      .filter(([id]) => !first.includes(id))
      .sort((a, b) => a[1].name.localeCompare(b[1].name))
      .map(([id, a]) => option(id, a.name))
      .join("");
    return `${none ? option("", none) : ""}${first.length ? `<optgroup label="Suggested">${first.map((id) => option(id, this._areaName(id))).join("")}</optgroup><optgroup label="Other areas">${others}</optgroup>` : others}`;
  }

  // one line for each area that gets items. changes: refer to _setAreas
  _areaLines(changes) {
    const to = new Map();
    for (const c of changes) to.set(c.to, [...(to.get(c.to) || []), c]);
    return [...to].map(([area, list]) => {
      const name = this._areaName(area);
      const from = (c) => this._areaName(c.set || c.behind) || NO_AREA;
      const devices = list.filter((c) => !c.entity_id).length;
      return this._line("area", name ? `${plural(list.length, "item")} ${list.length === 1 ? "moves" : "move"} to ${name}` : `${plural(list.length, "item")} ${list.length === 1 ? "gets" : "get"} no area of ${list.length === 1 ? "its" : "their"} own`, this._short(list.map((c) => c.name)),
        `${rowsHtml(list.map((c) => `${c.name}: ${from(c)} → ${name || this._areaName(c.behind) || NO_AREA}`))}${devices ? `<p>Sensors and other parts of ${devices === 1 ? "the device" : "these devices"} move with ${devices === 1 ? "it" : "them"}.</p>` : ""}`);
    });
  }

  // The dialog for one item: select the area, and see what moves. area: selected from the start.
  _askArea(key, entityId = "", area = null) {
    const item = this._areaItem(key);
    if (!item) return;
    // a device with more entities: the device with all of them, or only this entity
    const more = entityId && item.device_id && Object.entries(this._hass.entities).some(([id, e]) => id !== entityId && e.device_id === item.device_id && !e.area_id);
    const device = this._hass?.devices?.[item.device_id];
    const names = more ? { device: device?.name_by_user || device?.name || item.name, entity: this._name(entityId) } : null;
    const start = area ?? item.set;
    const suggestions = item.suggested.map((s) => `<button class="member" type="button" value="${esc(s.area)}" data-pick><span class="m-name"><span class="name">${esc(this._areaName(s.area))}</span><span class="line sub">${esc(s.why)}</span></span></button>`).join("");
    const body = `${suggestions ? `<div><h3>Suggested</h3>${suggestions}</div>` : ""}
      <label class="field">${suggestions ? "Or select an area" : "Area"}<select data-area autofocus>${this._areaOptions(start, { none: item.behind ? `Same as its device (${this._areaName(item.behind)})` : NO_AREA })}</select></label>
`;
    // how the device is connected, and the integration if that is something else
    const connection = this._connection(entityId);
    const type = names && {
      device: [connection !== "unknown" && this._connectionOf(connection).label, SOURCES[this._talks(entityId).app]?.label].filter(Boolean).join(" · "),
      entity: this._groupOf(entityId) ? "Group" : capital(DOMAINS[entityId.split(".")[0]]?.one || entityId.split(".")[0]),
    };
    const scope = (id, label, text) => `<button type="button" class="${id === "device" ? "on" : ""}" data-scope="${id}" aria-pressed="${id === "device"}"><span>${label}: ${esc(names[id])}</span><span class="line sub">${esc(type[id])}</span><span class="line sub">${text}</span></button>`;
    const top = names ? `<div class="seg" role="group" aria-label="What gets the area">${scope("device", "Device", "All entities of the device")}${scope("entity", "Entity", "Only this entity")}</div>` : "";
    const change = ({ area, only }) => {
      if (!only) return { ...item, ...(names ? { name: names.device } : {}), to: area };
      // the area of its device is no area of its own
      return { ...this._areaPlace(entityId), key: `entity:${entityId}`, entity_id: entityId, device_id: "", set: "", behind: item.set, name: names.entity, to: area === item.set ? "" : area };
    };
    const update = (picked) => {
      const c = change(picked);
      return c.to === c.set ? [] : this._areaLines([c]);
    };
    return this._ask({ title: names ? "Set area" : `Area of ${item.name}`, body: top + body, update, note: UNDO, label: "Set area", tone: "accent" }, (picked) => {
      const c = change(picked);
      if (c.to !== c.set) return this._setAreas([c]);
    });
  }

  async _writeAreas(changes) {
    const failed = [];
    const done = [];
    for (const c of changes) {
      const message = c.entity_id ? { type: "config/entity_registry/update", entity_id: c.entity_id } : { type: "config/device_registry/update", device_id: c.device_id };
      try {
        await this._hass.connection.sendMessagePromise({ ...message, area_id: c.to || null });
        done.push(c);
      } catch (err) {
        failed.push({ ...c, error: reason(err) });
      }
    }
    return { done, failed };
  }

  // changes: [{key, entity_id or device_id, name, set (the area before), to}]
  async _setAreas(changes) {
    const { done, failed } = await this._writeAreas(changes);
    const where = [...new Set(done.map((c) => c.to))];
    const what = done.length === 1 ? done[0].name : plural(done.length, "item");
    const undo = async () => {
      const back = await this._writeAreas(done.map((c) => ({ ...c, to: c.set, set: c.to })));
      this._toast(back.failed.length ? `Could not undo the area of ${this._short(back.failed.map((c) => c.name))}: ${back.failed[0].error}` : "Change undone");
    };
    if (done.length) this._toast(where.length > 1 ? `Areas of ${what} set` : where[0] ? `${what} moved to ${this._areaName(where[0])}` : `Area of ${what} removed`, undo, () => this._areaLines(done.map((c) => ({ ...c, to: c.set, set: c.to }))));
    if (failed.length && this._page?.kind !== "areas") this._toast(`Could not set the area of ${this._short(failed.map((c) => c.name))}: ${failed[0].error}`);
    return { done, failed };
  }

  // ---- the page that sets many areas ----

  // picked: the check boxes that the user changed; to: the areas that the user selected
  _newAreas() {
    return { picked: new Map(), to: new Map(), bulk: "", others: false, all: false, saving: false, failed: [] };
  }

  _areaLists() {
    const s = (this._areas ||= this._newAreas());
    const items = this._areaItems();
    const without = items.filter((x) => !x.area);
    const suggested = without.filter((x) => x.suggested.length);
    const rest = without.filter((x) => !x.suggested.length);
    const lists = {
      suggested,
      free: rest.filter((x) => x.used),
      others: rest.filter((x) => !x.used),
      have: items.filter((x) => x.area).sort((a, b) => this._areaName(a.area).localeCompare(this._areaName(b.area)) || a.name.localeCompare(b.name)),
    };
    const isPicked = (x) => s.picked.get(x.key) ?? !!(suggested.includes(x) && x.suggested[0].sure);
    const to = (x) => s.to.get(x.key) ?? x.suggested[0].area;
    return {
      ...lists,
      isPicked,
      to,
      setSuggested: suggested.filter(isPicked),
      // only what shows can be changed
      setBulk: [...lists.free, ...(s.others ? lists.others : []), ...(s.all ? lists.have : [])].filter(isPicked),
    };
  }

  _areasSlot() {
    const missing = this._areaItems().filter((x) => !x.area && x.used).length;
    return `<div class="h-buttons"><button class="btn outlined" ${this._open("lights", "")}>Lights and switches${this._data.problems ? ` (${this._data.problems})` : ""}</button><button class="btn outlined" ${this._open("areas", "")}>Set areas${missing ? ` (${missing})` : ""}</button></div>`;
  }

  _areasHtml() {
    const l = this._areaLists();
    const s = this._areas;
    const off = s.saving ? "disabled" : "";
    const row = (x, right = "") => {
      const gone = x.entities.length && x.entities.every((id) => this._state(id)?.state === "unavailable");
      const sub = [x.what, gone && "Unavailable", x.area ? this._areaName(x.area) : x.suggested[0]?.why].filter(Boolean).join(" · ");
      return `<div class="area-row"><label class="check"><input type="checkbox" data-action="area-pick" data-id="${esc(x.key)}" ${l.isPicked(x) ? "checked" : ""} ${off}><span class="m-name"><span class="name">${esc(x.name)}</span><span class="line sub">${esc(sub)}</span></span></label>${right}</div>`;
    };
    const target = (x) => `<select data-action="area-to" data-id="${esc(x.key)}" aria-label="Area for ${esc(x.name)}" ${off}>${this._areaOptions(l.to(x), x)}</select>`;
    const head = (title, list, id) =>
      `<div class="h-row"><h3>${title} (${list.length})</h3>${list.length > 1 ? `<button class="btn plain" data-action="area-all" data-id="${id}" ${off}>${list.every(l.isPicked) ? "Clear all" : "Select all"}</button>` : ""}</div>`;
    const more = (list, id, open, text) =>
      list.length ? `<div><button class="btn plain" data-action="area-more" data-id="${id}" aria-expanded="${open}">${open ? "Hide" : "Show"} ${text}</button></div>${open ? head(id === "have" ? "With an area" : "Not connected", list, id) + list.map((x) => row(x)).join("") : ""}` : "";
    const n = l.setSuggested.length;
    const m = l.setBulk.length;
    return `<h2>Set areas</h2>
      <p class="muted">An action for a complete area also controls the lights and switches that you put in it. Sensors and other parts of a device move with it.</p>
      ${s.failed.length ? alertBox("error", `Could not set the area of ${plural(s.failed.length, "item")}`, s.failed.map((f) => `${f.name}: ${f.error}`).join(". ")) : ""}
      ${l.suggested.length ? `<div class="area-list">${head("Suggested", l.suggested, "suggested")}<p class="muted">The suggestions come from what is connected. Check each area before you set it.</p>${l.suggested.map((x) => row(x, target(x))).join("")}
        <div class="bar on area-bar"><div><strong>${plural(n, "item")} selected</strong></div><select data-action="area-each" aria-label="Area for the selected suggestions" ${n && !s.saving ? "" : "disabled"}><option value="" selected>Area in each line</option>${this._areaOptions(null)}</select>
        <button class="btn accent" data-action="area-save" data-id="suggested" ${n && !s.saving ? "" : "disabled"}>${n ? `Set areas of ${plural(n, "item")}` : "Set areas"}</button></div></div>` : ""}
      ${l.free.length ? head("No suggestion", l.free, "free") + l.free.map((x) => row(x)).join("") : l.suggested.length ? "" : "<p>Everything that is connected has an area.</p>"}
      ${more(l.others, "others", s.others, `${plural(l.others.length, "item")} without a connection`)}
      ${more(l.have, "have", s.all, `${plural(l.have.length, "item")} with an area`)}
      ${m ? `<div class="bar on area-bar"><div><strong>${plural(m, "item")} selected</strong></div><select data-action="area-bulk" aria-label="Area for the selected items" ${off}>${s.bulk ? "" : '<option value="" selected>Select an area</option>'}${this._areaOptions(s.bulk)}</select>
        <button class="btn accent" data-action="area-save" data-id="bulk" ${s.bulk && !s.saving ? "" : "disabled"}>Set area</button></div>` : ""}`;
  }

  _pickAreas(keys, on) {
    for (const key of keys) this._areas.picked.set(key, on);
    this._renderLive();
  }

  _areaChanges(which) {
    const l = this._areaLists();
    return which === "bulk" ? l.setBulk.map((x) => ({ ...x, to: this._areas.bulk })) : l.setSuggested.map((x) => ({ ...x, to: l.to(x) }));
  }

  _askAreas(which) {
    const build = () => {
      const changes = this._areaChanges(which).filter((c) => c.to !== c.set);
      return changes.length && { title: `Set ${changes.length === 1 ? "the area" : "areas"} of ${plural(changes.length, "item")}?`, lines: this._areaLines(changes), note: UNDO, label: changes.length === 1 ? "Set area" : "Set areas", tone: "accent" };
    };
    // the items have this area already: only clear the selection
    return build() ? this._preview(build, () => this._saveAreas(which)) : this._saveAreas(which);
  }

  async _saveAreas(which) {
    const s = this._areas;
    const changes = this._areaChanges(which);
    if (!changes.length || s.saving) return;
    Object.assign(s, { saving: true, failed: [] });
    this._renderLive();
    const { done, failed } = await this._setAreas(changes.filter((c) => c.to !== c.set));
    for (const c of done) for (const map of [s.picked, s.to]) map.delete(c.key);
    if (which === "bulk" && !failed.length) for (const c of changes) s.picked.delete(c.key);
    Object.assign(s, { saving: false, failed });
    this._renderLive();
  }

  // The form is drawn when it opens; after that only its parts change, so typing and scrolling stay.
  _renderEditor() {
    const el = this.shadowRoot?.querySelector(".editor");
    if (!el) return;
    const d = this._draft;
    if (!d) {
      el.innerHTML = "";
      return;
    }
    const create = d.mode === "create";
    const controls = this._groupControls(d.ownEntity);
    el.innerHTML = `<div class="form"><div class="f-name">
      <label class="field">Name *<input type="text" data-form="name" required value="${esc(d.name)}" aria-describedby="err-name"></label>
      ${create ? '<p class="muted" id="entity-id"></p>' : ""}<p class="field-error" id="err-name" role="alert"></p>
      ${create ? '<div class="seg type-slot" role="group" aria-label="Type"></div>' : ""}
      ${create ? `<label class="field area-field">Area<select data-form="area" aria-describedby="area-why">${this._areaOptions("", { none: NO_AREA })}</select></label><p class="muted" id="area-why"></p>` : ""}</div>
      <div class="f-members"><div class="field-title count-slot"></div>
      <input type="search" data-form="search" placeholder="Search by name or area" aria-label="Search members">
      <div class="picker" role="group" aria-label="Members"></div>
      <p class="field-error" id="err-members" role="alert"></p></div>
      <div class="f-options"><div class="facts-slot" aria-live="polite"></div>
      <div><label class="check"><input type="checkbox" data-form="hide_members" ${d.hide_members ? "checked" : ""}>Hide the members</label>
      <label class="check"><input type="checkbox" data-form="all" ${d.all ? "checked" : ""}>On only when all members are on</label></div>
      ${controls.length ? `<p class="muted">Controlled by ${esc(this._short(controls))}. They keep working and control the members that you select here.</p>` : ""}
      <div class="error-slot"></div></div></div>
      <div class="actions"><button class="btn plain" data-action="cancel">Cancel</button><button class="btn accent" data-action="save">${create ? "Create" : "Save"}</button></div>`;
    this._renderPicker();
    this._renderForm();
  }

  _renderPicker() {
    const d = this._draft;
    const list = this._pickerEntities(d.domain, d.search, d.order);
    this.shadowRoot.querySelector(".picker").innerHTML =
      list
        .map(
          (e) => `<label class="pick"><input type="checkbox" data-form="member" value="${esc(e.entity_id)}" ${d.entities.includes(e.entity_id) ? "checked" : ""}>
          <span class="m-name">${esc(e.name)}<span class="sub">${esc(e.area || e.entity_id)}</span></span><span class="sub">${esc(e.type)}</span></label>`,
        )
        .join("") ||
      `<p class="muted">${d.search ? "No results found. Try changing the search." : `No ${d.domain === "light" ? "lights" : "switches"} yet.`}</p>`;
  }

  _renderForm() {
    const d = this._draft;
    const root = this.shadowRoot;
    const type = (domain, label) =>
      `<button class="${d.domain === domain ? "on" : ""}" data-action="domain" data-domain="${domain}" aria-pressed="${d.domain === domain}">${label}</button>`;
    this._put(".type-slot", type("light", "Light group") + type("switch", "Switch group"));
    this._put(".count-slot", `Members * <span class="muted">(${d.entities.length} selected)</span>`);
    const own = this._facts(d.entities, d.domain);
    const saved = this._formEntities(d);
    const ready = own.advice?.ready && !own.advice.whole ? own.advice : null;
    const facts = saved === d.entities ? own : this._facts(saved, d.domain);
    const native = ready
      ? alertBox("info", d.separate ? ready.title : `Uses the native group ${ready.ready.name}`, d.separate ? ready.text : `It already contains ${listed(ready.replaced.map((id) => this._name(id)))}, and needs only one command.`, d.domain === "light" && !d.helper ? "" : `<button class="btn plain" data-action="keep-separate">${d.separate ? `Use ${esc(ready.ready.name)}` : "Keep the lights separate"}</button>`)
      : own.advice
        ? alertBox("info", own.advice.title, own.advice.text)
        : "";
    const separate = d.mode === "create" && this._separate(d.entities, true);
    const switches = this._formSwitches(d);
    this._put(
      ".facts-slot",
      `<div class="kind-box ${facts.kind}"><strong>${esc(facts.label)}</strong><div>${esc(
        d.entities.length ? facts.text : "Each member you select gets one command. A native group counts as one member.",
      )}</div></div>${d.gone.length ? alertBox("info", "", goneText(d.gone)) : ""}${
        switches.length ? alertBox("info", `${d.name.trim() || "This group"} will change to a Group Manager group`, OWN_WHY) : ""
      }${native}${
        separate || (d.mode === "create" && this._usedAlone(d.entities))
          ? alertBox("info", separate ? `${capital(this._usedBy(separate))} can use this group` : "Other places use these members now", "Create the group to see a preview. You then select where the group is used.")
          : ""
      }`,
    );
    root.querySelector("#err-name").textContent = d.errName || "";
    const entityId = root.querySelector("#entity-id");
    if (entityId) entityId.textContent = `Entity ID: ${groupId(d.domain, d.name)}`;
    const area = root.querySelector('[data-form="area"]');
    if (area) {
      area.value = this._formArea(d);
      root.querySelector("#area-why").textContent = d.area !== undefined || !d.entities.length ? "" : area.value ? "Group Manager selects the area from the members." : "The area is not clear from the members. You can select one.";
    }
    root.querySelector("#err-members").textContent = d.errMembers || "";
    root.querySelector('[data-form="name"]').setAttribute("aria-invalid", String(!!d.errName));
    this._put(".error-slot", d.error ? alertBox("error", "Could not save the group", d.error) : "");
    const save = root.querySelector('[data-action="save"]');
    save.disabled = !!d.saving;
    save.textContent = d.saving ? "Saving…" : d.mode === "create" ? "Create" : "Save";
  }

  // ---- the preview of a change ----

  // One line of a preview: what changes, in a few words, and the details below it.
  // tone "warn": something stops working, so its details are open.
  _line(image, title, sub, html, tone = "") {
    return { image, title, sub, html, tone };
  }

  _linesHtml(lines) {
    return lines
      .map(
        (l) => `<details class="line-box ${l.tone}" ${l.tone || lines.length === 1 ? "open" : ""}><summary>${icon(ICONS[l.image])}<span class="m-name"><span class="name">${esc(l.title)}</span><span class="line sub">${esc(l.sub)}</span></span>${icon(ICONS.next)}</summary><div class="in">${l.html}</div></details>`,
      )
      .join("");
  }

  // The buttons of a page that is a preview; they stay visible, with what will change.
  _foot(text, actions) {
    return text ? `<div class="actions foot"><p>${esc(text)}</p><div class="foot-buttons">${actions}</div></div>` : `<div class="actions">${actions}</div>`;
  }

  // Show what will change, then do it. build makes the preview from the data of now. If that is
  // different when the user confirms, the new preview shows, and nothing happens yet.
  _preview(build, act, cancel) {
    const show = (shown, notice) =>
      this._ask(
        { ...shown, notice },
        (picked) => {
          const now = build();
          if (now && !same(now, shown)) return show(now, "Something changed since you opened this. Check it again.");
          return act(picked);
        },
        cancel,
      );
    const first = build();
    return first ? show(first) : undefined;
  }

  // a group in words: what a save changes
  _stateOf(g) {
    return { name: g.name, entities: g.members.map((m) => m.entity_id), hide_members: !!g.options?.hide_members, all: !!g.options?.all };
  }

  // from: none for a new group
  _groupLine(from, to, domain) {
    const added = to.entities.filter((id) => !from?.entities.includes(id));
    const removed = (from?.entities || []).filter((id) => !to.entities.includes(id));
    const text = (id) => `${this._name(id) === id ? id : `${this._name(id)} (${id})`}${this._isMissing(id) ? ", does not exist any more" : ""}`;
    const kind = (x) => this._facts(x.entities.filter((id) => !this._isMissing(id)), domain).label;
    const on = (x) => (x.all ? "all members are on" : "one member is on");
    const notes = from
      ? [
          from.name !== to.name && `Name: ${from.name} → ${to.name}. The entity ID stays the same.`,
          kind(from) !== kind(to) && `Commands: ${kind(from)} → ${kind(to)}`,
          from.all !== to.all && `The group is on when ${on(to)}. Before: when ${on(from)}.`,
        ]
      : [`Entity ID: ${groupId(domain, to.name)}`, `Area: ${this._areaName(to.area) || NO_AREA}`, kind(to), to.all && `The group is on when ${on(to)}.`];
    const sub = from ? [added.length && `${plural(added.length, "member")} added`, removed.length && `${added.length ? removed.length : plural(removed.length, "member")} removed`, from.name !== to.name && "new name", from.all !== to.all && "new option"].filter(Boolean).join(", ") : plural(to.entities.length, "member");
    const marks = [...removed.map((id) => ["-", text(id)]), ...to.entities.map((id) => [added.includes(id) ? "+" : " ", text(id)])];
    return this._line("group", from ? `Change ${from.name}` : `Create ${to.name}`, capital(sub), `${rowsHtml(notes.filter(Boolean))}${marksHtml(marks, "Members")}`);
  }

  // to: the source of the group after the change
  _typeLine(name, to) {
    return this._line("group", `Change ${name} to a ${SOURCES[to].label}`, "Everything that uses it continues to work", rowsHtml(
      to === "own"
        ? ["Its light shows each lamp, and it can contain switches.", "The entity ID, the name, the area, and everything that uses the group stay the same.", "If you remove Group Manager, the group goes too."]
        : ["Its light shows a native group as one light, and it cannot contain switches.", "The entity ID, the name, the area, and the members stay the same.", "The group also works without Group Manager."],
    ));
  }

  // items: each with the configuration before and after
  _placesLine(items, title, names) {
    return this._line(PLACE_ICONS[items[0].kind] || "script", title, this._short(items.map((i) => i.name)), items.map((i) => `<div class="place"><strong>${esc(i.name)}</strong>${this._diffPre(i, names)}</div>`).join(""));
  }

  // What Undo does after a page changed something, by the page.
  _backLines(c) {
    const turned = (items) => items.map((i) => ({ ...i, before: i.after, after: i.before }));
    const use = (items, what, names) => (items.length ? [this._placesLine(turned(items), `${plural(items.length, "place")} ${items.length === 1 ? "uses" : "use"} ${what} again`, names)] : []);
    if (c.kind === "use-group") return use(this._savedUse(c), "the separate members", c.review.names);
    if (c.kind === "add-to") {
      const saved = (c.useItems || []).filter((i) => c.progress[`use:${i.kind}:${i.key}`]?.state === "saved");
      const g = c.group;
      const state = g && this._stateOf(g);
      return [
        c.steps.off && this._line("robot", `Turn on ${plural(c.off.size, "automation")}`, listed([...c.off].map((x) => this._name(x))), "<p>They do again what the group does now.</p>"),
        ...use(saved, saved.some((i) => i.choices.some((x) => x.selected && x.added)) ? "the separate lights" : this._name(c.target), c.use?.names),
        c.steps.keep && g && this._line("link", "Stop keeping the lights together", c.name, "<p>The lights do not follow each other any more.</p>"),
        c.steps.group && (g ? this._groupLine({ ...state, entities: [...c.members, ...c.ids] }, { ...state, entities: c.members }, g.domain) : this._line("trash", `Delete ${c.name}`, "The group that this change created", "<p>Its members are not deleted.</p>")),
        c.steps.own && this._typeLine(c.name, "helper"),
      ].filter(Boolean);
    }
    const one = c.review.switches.length === 1;
    const saved = (c.items || []).filter((i) => c.progress[`${i.kind}:${i.key}`]?.state === "saved");
    return [this._line("switch", `Show ${this._short(c.review.switches.map((x) => x.name))} as ${one ? "a switch" : "switches"} again`, one ? "The light is removed" : "The lights are removed", `<p>Home Assistant shows the ${one ? "switch" : "switches"} again. The ${one ? "light is" : "lights are"} removed when nothing uses ${one ? "it" : "them"}.</p>`), ...use(saved, one ? "the switch" : "the switches", c.review.names)];
  }

  _askUndo(lines, act) {
    return this._ask({ title: "Undo this change?", lines: lines(), label: "Undo", tone: "accent" }, act);
  }

  // A dialog. With lines (refer to _line) or update it is a large one: the preview of a change.
  // body: html for a choice; act gets what was selected. update: the lines for this choice.
  // The focus is on Cancel, if the change cannot be undone, else on the main button.
  _ask({ title, text, body, lines, update, note, notice, label, tone = "danger" }, act, cancel) {
    const slot = this.shadowRoot.querySelector(".dialog-slot");
    const large = !!(lines || update);
    const focus = (yes) => (body ? "" : (large && tone !== "danger") === yes ? "autofocus" : "");
    slot.innerHTML = `<dialog class="${large ? "large" : ""}" role="${large ? "dialog" : "alertdialog"}" aria-labelledby="ask-title" ${large ? "" : 'aria-describedby="ask-text"'}>
      <h2 id="ask-title">${esc(title)}</h2>${large ? `<div class="ask-body">${notice ? alertBox("warning", "", notice) : ""}${text ? `<p>${esc(text)}</p>` : ""}${body || ""}<div class="lines-slot" ${update ? 'aria-live="polite"' : ""}>${this._linesHtml(lines || [])}</div></div>` : `<p id="ask-text">${esc(text)}</p>`}
      <div class="actions">${note ? `<p>${esc(note)}</p>` : ""}<button class="btn plain" value="no" ${focus(false)}>Cancel</button><button class="btn ${tone}" value="yes" ${focus(true)}>${esc(label)}</button></div></dialog>`;
    const dialog = slot.querySelector("dialog");
    const picked = () => ({ area: dialog.querySelector("[data-area]")?.value, only: !!dialog.querySelector('[data-scope="entity"].on') });
    const refresh = () => {
      if (!update) return;
      const now = update(picked());
      dialog.querySelector(".lines-slot").innerHTML = this._linesHtml(now);
      dialog.querySelector('[value="yes"]').disabled = !now.length;
      for (const b of dialog.querySelectorAll("[data-pick]")) b.setAttribute("aria-pressed", String(b.value === picked().area));
    };
    // not in the close event: browsers send that one only with the next frame
    const finish = (value) => {
      const choice = picked();
      dialog.close();
      slot.innerHTML = "";
      if (value === "yes") act(choice);
      else cancel?.();
    };
    dialog.addEventListener("click", (e) => {
      const button = e.target.closest("button");
      if (button?.dataset.pick !== undefined) {
        dialog.querySelector("[data-area]").value = button.value;
        refresh();
      } else if (button?.dataset.scope) {
        for (const b of dialog.querySelectorAll("[data-scope]")) {
          b.classList.toggle("on", b === button);
          b.setAttribute("aria-pressed", String(b === button));
        }
        refresh();
      } else if (button?.value) finish(button.value);
    });
    dialog.addEventListener("change", refresh);
    dialog.addEventListener("cancel", (e) => {
      e.preventDefault();
      finish("no");
    });
    refresh();
    dialog.showModal();
  }

  // Home Assistant's own toast. back: the lines that show what Undo does, before it does it
  _toast(message, undo, back) {
    const action = undo && (back ? () => this._askUndo(back, undo) : undo);
    this.dispatchEvent(
      new CustomEvent("hass-notification", {
        bubbles: true,
        composed: true,
        detail: { message, duration: undo ? 8000 : 4000, ...(undo ? { action: { text: "Undo", action } } : {}) },
      }),
    );
  }

  // ---- events ----

  _onInput(e) {
    const t = e.target;
    if (t.dataset?.zha) {
      this._zha = { device: t.value, reading: false, result: null };
      this._renderLive();
      this.shadowRoot.querySelector("[data-zha]")?.focus({ preventScroll: true });
      return;
    }
    if (t.dataset?.asGroup) {
      if (e.type === "change") this._selectGroup(t.dataset.asGroup, t.checked);
      return;
    }
    if (t.dataset?.over) {
      const { over } = t.dataset;
      if (e.type === "change") this._pickRepair((c) => (c.over[over] = t.value));
      return;
    }
    if (t.dataset?.repair) {
      const { repair } = t.dataset;
      if (e.type === "change") this._pickRepair((c) => (c.choices[repair] = t.value));
      return;
    }
    if (t.dataset?.add) {
      const c = this._change;
      if (t.dataset.add === "name") {
        c.name = t.value;
        if (e.type === "change") this._refreshAdd();
      } else if (e.type === "input") {
        c.search = t.value;
        this._renderLive();
        const field = this.shadowRoot.querySelector('[data-add="search"]');
        field?.focus({ preventScroll: true });
        field?.setSelectionRange(c.search.length, c.search.length);
      }
      return;
    }
    if (t.dataset?.lamps) {
      this._lamps.search = t.value;
      this._renderLive();
      const field = this.shadowRoot.querySelector("[data-lamps]");
      field?.focus({ preventScroll: true });
      if (e.type === "input") field?.setSelectionRange(t.value.length, t.value.length);
      return;
    }
    if (t.dataset?.filter) {
      this._search = t.value;
      this._renderLive();
      return;
    }
    if (t.dataset?.action === "lamp-part") {
      if (e.type !== "change") return;
      this._change.parts = { ...this._change.parts, [t.dataset.id]: t.value };
      return this._askLamp(this._change);
    }
    if (["area-to", "area-bulk", "area-each"].includes(t.dataset?.action)) {
      if (e.type !== "change") return;
      if (t.dataset.action === "area-bulk") this._areas.bulk = t.value;
      else if (t.dataset.action === "area-each") for (const x of t.value ? this._areaLists().setSuggested : []) this._areas.to.set(x.key, t.value);
      else {
        this._areas.to.set(t.dataset.id, t.value);
        this._areas.picked.set(t.dataset.id, true);
      }
      this._renderLive();
      return;
    }
    const d = this._draft;
    const key = t.dataset?.form;
    if (!d || !key) return;
    if (key === "name") {
      d.name = t.value;
      d.errName = "";
    } else if (key === "search") {
      if (e.type === "input") {
        d.search = t.value;
        this._renderPicker();
      }
      return;
    } else if (e.type !== "change") return;
    else if (key === "area") d.area = t.value;
    else if (key === "member") {
      d.entities = t.checked ? [...d.entities, t.value] : d.entities.filter((x) => x !== t.value);
      d.errMembers = "";
    } else d[key] = t.checked;
    this._renderForm();
  }

  async _onClick(e) {
    const target = e.target.closest("[data-action]");
    if (!target) return;
    const { id, kind } = target.dataset;
    const group = this._groupById(id);
    switch (target.dataset.action) {
      case "menu":
        this.dispatchEvent(new CustomEvent("hass-toggle-menu", { bubbles: true, composed: true }));
        break;
      case "reload":
        location.reload();
        break;
      case "more-info":
        this.dispatchEvent(new CustomEvent("hass-more-info", { bubbles: true, composed: true, detail: { entityId: target.dataset.entity } }));
        break;
      case "toggle":
        await this._hass.callService("homeassistant", "toggle", { entity_id: target.dataset.entity });
        break;
      case "navigate":
        // a new tab or window stays the browser's
        if (e.ctrlKey || e.metaKey || e.shiftKey) break;
        e.preventDefault();
        this._keepTop();
        history.pushState(null, "", target.getAttribute("href"));
        window.dispatchEvent(new CustomEvent("location-changed"));
        break;
      case "pick":
        this._go(() => this._select(this._sel === id ? null : id));
        break;
      case "left": {
        const { value } = target.dataset;
        this._hiddenLeft = this._hiddenLeft.includes(value) ? this._hiddenLeft.filter((x) => x !== value) : [...this._hiddenLeft, value];
        try {
          localStorage.setItem(LEFT_KEY, JSON.stringify(this._hiddenLeft));
        } catch {} // no storage: until the page closes
        if (this._sel && this._map().all.get(this._sel)?.hide) this._sel = null;
        this._renderLive();
        break;
      }
      case "view":
        this._go(() => this._setView(target.dataset.value));
        break;
      case "clear":
        this._go(() => this._select(null));
        this.shadowRoot.querySelector(".search")?.focus({ preventScroll: true });
        break;
      case "open":
        this._guard(() => this._visit(kind, id));
        break;
      case "back":
        this._guard(() => this._back());
        break;
      case "off-too":
        this._go(() => (this._offToo = !this._offToo));
        this._renderLive();
        break;
      case "old-too":
        this._go(() => (this._oldToo = !this._oldToo));
        this._renderLive();
        break;
      case "reload-lamps":
        this._lamps.error = "";
        this._loadLamps();
        this._renderLive();
        break;
      case "lamp-view":
        this._lamps.shows = target.dataset.value;
        this._renderLive();
        break;
      case "lamp-settings":
        this._lamps.settings = target.checked;
        this._renderLive();
        break;
      case "lamp-pick":
        this._lamps.picked[target.checked ? "add" : "delete"](id);
        this._renderLive();
        break;
      case "lamp-uses": {
        const open = (this._lamps.open ||= new Set());
        open[open.has(id) ? "delete" : "add"](id);
        this._renderLive();
        break;
      }
      case "lamp-keep":
        await this._keepLamps(id ? [id] : [...this._lamps.picked], target.dataset.keep === "yes");
        break;
      case "lamp-undo":
        await this._askUndoLamp(id);
        break;
      case "lamp-other": {
        const page = { kind: this._change.kind, id: `${this._change.ids[0]}|${id}` };
        this._go(() => {
          this._page = page;
          this._moved(0);
        }, true);
        break;
      }
      case "lamp-how":
        this._change.how = id;
        await this._askLamp(this._change);
        break;
      case "lamp-take":
        this._change.take[target.checked ? "add" : "delete"](id);
        await this._askLamp(this._change);
        break;
      case "lamp-rest-keep":
        await this._keepLamps(id.split(","), true);
        break;
      case "lamp-skip":
        this._change.skip[target.checked ? "delete" : "add"](id);
        this._renderLive();
        break;
      case "run-lamp":
        await this._runLamp(this._change);
        break;
      case "lamp-retry":
        await this._retryLamp(this._change);
        break;
      case "others-too":
        this._go(() => (this._othersToo = this._othersToo.includes(id) ? this._othersToo.filter((x) => x !== id) : [...this._othersToo, id]));
        this._renderLive();
        break;
      case "read-bindings":
        await this._readBindings();
        break;
      case "create-suggested": {
        const s = this._suggestion(id);
        if (s) this._edit(null, { domain: s.domain, name: s.name, entities: s.members.map((m) => m.entity_id) });
        break;
      }
      case "create-for":
        this._edit(null, { domain: /(^|,)light\./.test(id) ? "light" : "switch", entities: id.split(",") });
        break;
      case "dismiss": {
        const s = this._suggestion(id);
        if (s) await this._dismiss(s, !s.dismissed);
        break;
      }
      case "dismiss-light": {
        const x = this._data.show_as.switches.find((w) => w.entity_id === id);
        if (x) await this._dismiss({ id: `show_as:${id}` }, !x.dismissed);
        break;
      }
      case "dismiss-own":
        if (group) await this._dismiss({ id: `own:${group.entity_id}` }, true);
        break;
      case "dismiss-wrap":
        await this._dismiss({ id: `hybrid:${id}` }, true);
        break;
      case "dismiss-part":
        await this._dismiss({ id: `part:${id}` }, true);
        break;
      case "run-own":
        await this._runOwn(group);
        break;
      case "to-helper":
        if (group)
          this._preview(
            () => this._groupById(id) && { title: "Change to a Home Assistant group?", lines: [this._typeLine(group.name, "helper")], note: UNDO, label: "Change group", tone: "accent" },
            () => this._changeType(group.entry_id, group.name).catch((err) => this._toast(`Could not change ${group.name}: ${reason(err)}`)),
          );
        break;
      case "no-lights-too":
        this._noLightsToo = !this._noLightsToo;
        this._renderLive();
        break;
      case "run-change":
        await this._runChange(true);
        break;
      case "retry-change":
        await this._runChange(false);
        break;
      case "reload-change":
        this._loadChange(this._change.kind, this._change.id);
        this._renderLive();
        break;
      case "run-use":
        await this._runUse(this._change);
        break;
      case "undo-use":
        this._askUndo(() => this._backLines(this._change), () => this._undoUse(this._change));
        break;
      case "pick-use":
        await this._pickUse([id], target.checked);
        break;
      case "pick-all": {
        const kinds = id.split(" ");
        const ids = this._change.review.items.filter((i) => kinds.includes(i.kind)).flatMap((i) => i.choices.map((x) => x.id));
        await this._pickUse(ids, !ids.every((x) => this._change.selected.has(x)));
        break;
      }
      case "activate":
        await this._hass.callService("scene", "turn_on", { entity_id: target.dataset.entity });
        break;
      case "repair-split":
        await this._pickRepair((c) => {
          c.split[target.checked ? "add" : "delete"](id);
          c.wholes.delete(id); // one of the two
        });
        break;
      case "repair-whole":
        await this._pickRepair((c) => {
          if (target.checked) c.wholes.set(id, target.dataset.entity);
          else c.wholes.delete(id);
          c.split.delete(id);
        });
        break;
      case "dismiss-part":
        await this._dismiss({ id: `scene:${id}` }, true);
        break;
      case "repair-rest":
        await this._pickRepair((c) => {
          for (const [e, v] of Object.entries(c.choices)) if (v === KEEP) c.choices[e] = "";
        });
        break;
      case "run-repair":
        await this._runRepair(this._change);
        break;
      case "reload-repair":
        this._loadRepair(this._change.id);
        this._renderLive();
        break;
      case "undo-repair":
        await this._askRevert(id);
        break;
      case "add-pick":
        this._picked(id, this._change.ids);
        break;
      case "add-light":
        this._change.picked[target.checked ? "add" : "delete"](id);
        this._renderLive();
        break;
      case "add-next":
        this._picked(this._change.target, [...this._change.picked]);
        break;
      case "add-use":
        this._change.selected[target.checked ? "add" : "delete"](id);
        await this._refreshAdd();
        break;
      case "add-cards": {
        const { selected, use } = this._change;
        const ids = use.items.flatMap((i) => i.choices).filter((x) => x.added).map((x) => x.id);
        const all = ids.every((x) => selected.has(x));
        for (const x of ids) selected[all ? "delete" : "add"](x);
        await this._refreshAdd();
        break;
      }
      case "add-keep":
        this._change.keep = target.checked;
        this._change.off = new Set(target.checked ? this._change.replaces : []);
        this._renderLive();
        break;
      case "delete-use":
        this._change.selected[target.checked ? "add" : "delete"](id);
        await this._refreshDelete();
        break;
      case "delete-on":
        this._change.on[target.checked ? "add" : "delete"](id);
        this._renderLive();
        break;
      case "run-delete":
        await this._runDelete(this._change);
        break;
      case "add-off":
        this._change.off[target.checked && (this._change.keep || this._change.linked) ? "add" : "delete"](id);
        this._renderLive();
        break;
      case "run-add":
        await this._startAdd(this._change);
        break;
      case "retry-add":
        await this._runAdd(this._change);
        break;
      case "undo-add":
        this._askUndo(() => this._backLines(this._change), () => this._undoAdd(this._change));
        break;
      case "keep":
        if (group) this._askLink(group, !this._linkOf(group).enabled, this._linkOf(group).chosen ? this._linkOf(group).leaders : null);
        break;
      case "leaders":
        this._leadersOpen = this._leadersOpen === id ? null : id;
        this._renderLive();
        break;
      case "leader": {
        const { entity } = target.dataset;
        const leaders = this._linkOf(group).leaders.filter((x) => x !== entity);
        if (target.checked) leaders.push(entity);
        // with no leader there is nothing to follow
        this._askLink(group, leaders.length > 0, leaders.length ? leaders : null, () => (target.checked = !target.checked));
        break;
      }
      case "keep-separate":
        this._draft.separate = !this._draft.separate;
        this._renderForm();
        break;
      case "use-back":
        this._askBack(id);
        break;
      case "show-diff": {
        const { open } = this._change;
        open[open.has(id) ? "delete" : "add"](id);
        this._renderLive();
        break;
      }
      case "check-hand":
        await this._checkHand(this._change);
        break;
      case "reload-use":
        this._loadUse(this._change.id);
        this._renderLive();
        break;
      case "area":
        this._askArea(id, target.dataset.entity);
        break;
      case "set-area":
        this._askArea(id, target.dataset.entity, target.dataset.area);
        break;
      case "area-pick":
        this._pickAreas([id], target.checked);
        break;
      case "area-all": {
        const l = this._areaLists();
        this._pickAreas(l[id].map((x) => x.key), !l[id].every(l.isPicked));
        break;
      }
      case "area-more": {
        const which = id === "have" ? "all" : "others";
        this._areas[which] = !this._areas[which];
        this._renderLive();
        break;
      }
      case "area-save":
        this._askAreas(id);
        break;
      case "group-lights":
        this._edit(null, { domain: "light", entities: id.split(",") });
        break;
      case "dismissed-too":
        this._go(() => (this._dismissedToo = !this._dismissedToo));
        this._renderLive();
        break;
      case "new":
        this._edit(null);
        break;
      case "edit":
        if (group) this._edit(group);
        break;
      case "swap":
        if (group) this._askSwap(group);
        break;
      case "delete":
        if (group) this._guard(() => this._askDelete(group));
        break;
      case "domain":
        if (this._draft && this._draft.domain !== target.dataset.domain) {
          Object.assign(this._draft, { domain: target.dataset.domain, entities: [], order: [] });
          this._renderPicker();
          this._renderForm();
        }
        break;
      case "cancel":
        this._guard(() => this._back());
        break;
      case "save":
        await this._save();
        break;
    }
  }

  // who controls a group itself, once each; not the remotes that are gone
  _groupControls(entityId) {
    return entityId ? [...new Set(this._controlsOf(entityId).direct.filter((c) => !c.warning).map((c) => c.name))] : [];
  }

  // A group with a native group in it has a page for this: the native group can take its place.
  _askDelete(group) {
    if (this._nativePart(group)) return this._visit("delete-group", group.id);
    const build = () => {
      const g = this._groupById(group.id);
      if (!g) return null;
      const { members } = g;
      const hidden = g.options?.hide_members ? members.filter((m) => this._hass.entities?.[m.entity_id]?.hidden) : [];
      const controls = this._groupControls(g.entity_id);
      const boards = this._screensOf(g.entity_id).map((x) => `${x.screen.name} (${SCREENS[x.screen.kind] || "Screen"})`);
      const stops = [...controls, ...new Set(boards)];
      const lines = [this._line("trash", `Delete ${g.name}`, `Its ${plural(members.length, "member")} ${members.length === 1 ? "stays" : "stay"}`, `<p>${g.entity_id ? `${esc(g.entity_id)} does not exist any more after this.` : "The group does not exist any more after this."}</p>${rowsHtml(members.map((m) => `${this._name(m.entity_id)} stays`))}`)];
      if (hidden.length) lines.push(this._line("light", `Show ${plural(hidden.length, "member")} again`, this._short(hidden.map((m) => this._name(m.entity_id))), "<p>The group hides them now.</p>"));
      if (stops.length) lines.push(this._line("warning", `${plural(stops.length, "place")} will stop working`, this._short(stops), `${rowsHtml(stops)}<p>They do not control or show these ${DOMAINS[g.domain].many} through the group any more. To keep them, select Cancel, and change these places first.</p>`, "warn"));
      return { title: "Delete group?", lines, note: "You cannot undo this.", label: "Delete" };
    };
    return this._preview(build, () => this._delete(group));
  }

  // ---- moving between the pages ----
  // Each step is an entry in the browser history, so the back button of the browser, the
  // mouse and the phone go one step back.

  // what an entry must know to show the same again
  _view() {
    return { page: this._page, sel: this._sel, view: this._viewed, old: this._oldToo, off: this._offToo, others: this._othersToo, dismissed: this._dismissedToo, form: this._draft ? this._form : null };
  }

  // the page, form or selection of an entry: Back in the toolbar goes out of it in one go
  _place({ page, form, sel }) {
    return JSON.stringify([page, form, !page && !form && !!sel]);
  }

  // the page opens, new or again: use the entry of the browser, or fill in a new one
  _enter() {
    const entry = history.state?.[HISTORY];
    if (this._entry && entry?.index === this._entry.index) return; // it was only hidden
    if (entry && !this._draft) {
      this._show({ ...entry, form: null }); // a form does not come back with its content
      this._startTop = entry.top || 0;
    } else this._entry = { ...this._view(), steps: 0, index: 0 };
    history.replaceState({ ...history.state, [HISTORY]: this._entry }, "");
  }

  // One step: change() changes what shows. steps: how many entries Back in the toolbar goes back.
  // prev: the page there.
  _go(change, replace = false) {
    const from = this._entry;
    this._keepTop();
    change();
    const view = this._view();
    if (JSON.stringify(view) === JSON.stringify(Object.fromEntries(Object.keys(view).map((k) => [k, from[k]])))) return;
    if (replace) {
      this._entry = { ...view, steps: from.steps, index: from.index, prev: from.prev };
      history.replaceState({ ...history.state, [HISTORY]: this._entry }, "");
      return;
    }
    const inside = this._place(view) === this._place(from);
    this._entry = { ...view, steps: !inside ? 1 : from.steps && from.steps + 1, index: from.index + 1, prev: inside ? from.prev : this._place(from) };
    history.pushState({ [HISTORY]: this._entry }, "");
  }

  _keepTop() {
    history.replaceState({ ...history.state, [HISTORY]: { ...this._entry, top: window.scrollY } }, "");
  }

  // the browser went to another entry, back or forward
  _popped(to) {
    if (!to || to.index === this._entry.index) return; // a dialog of Home Assistant, or our own return
    const away = to.index - this._entry.index;
    const cancel = this.shadowRoot.querySelector('dialog [value="no"]');
    if (cancel || this._dirty()) {
      history.go(-away); // stay here
      if (cancel) cancel.click();
      else
        this._guard(() => {
          this._draft = null;
          history.go(away);
        });
      return;
    }
    if (this._isGone(to.page)) {
      if (away > 0) history.go(-away);
      else if (to.steps) {
        this._entry = to;
        history.go(-to.steps);
      } else this._show({ ...to, page: null, form: null });
      return;
    }
    const same = this._place(to) === this._place(this._entry);
    this._show(to);
    this._moved(to.top || 0, !same);
    // the browser scrolls after this event, to where it was when the next page was already open
    globalThis.requestAnimationFrame?.(() => this._entry === to && window.scrollTo(0, to.top || 0));
  }

  // a page of something that was deleted since then
  _isGone(page) {
    if (!page || !this._data) return false;
    if (["group", "use-group", "delete-group", "own-group"].includes(page.kind)) return page.id !== this._pending && !this._groupById(page.id);
    if (["scene", "repair-scene"].includes(page.kind)) return !this._sceneOf(page.id.split("|")[0]);
    return page.kind === "suggestion" && !this._suggestion(page.id);
  }

  _show(entry) {
    this._entry = entry;
    Object.assign(this, { _page: entry.page, _sel: entry.sel, _viewed: viewOf(entry.view), _oldToo: entry.old, _offToo: entry.off, _othersToo: [entry.others || []].flat().filter((x) => typeof x === "string"), _dismissedToo: entry.dismissed, _draft: null });
    const group = entry.form?.id && this._groupById(entry.form.id);
    if (entry.form && (group || !entry.form.id)) this._openForm(group, entry.form.start);
  }

  _select(key) {
    if (!this._sel) this._listScroll = window.scrollY;
    this._sel = key;
    this._renderLive();
    // the lists get shorter with a selection; without one they are again where they were
    if (this._narrow || this._viewed !== "all") window.scrollTo(0, key ? 0 : this._listScroll);
  }

  _setView(view) {
    this._viewed = view;
    try {
      localStorage.setItem(VIEW_KEY, view);
    } catch {} // no storage: until the page closes
    this._renderLive();
    if (view !== "all") window.scrollTo(0, 0);
    else this.shadowRoot.querySelector(".item.sel")?.scrollIntoView({ block: "center" });
  }

  // open the page of an item; Back returns to the page before it
  _visit(kind, id) {
    const c = this._change;
    // lights that are added: Back does not open the same preview again
    const done = c?.kind === "add-to" && this._page?.kind === "add-to" && this._page.id === c.id && c.phase === "done" && !c.undone && !c.error;
    if (done && this._entry.steps && this._entry.prev === this._place({ page: { kind, id } })) return this._back();
    if (c?.phase !== "saving") this._change = null; // look again
    if (kind === "areas") this._areas = this._newAreas();
    if (kind === "lights") this._loadLamps();
    this._go(() => {
      this._page = { kind, id };
      this._draft = null;
      this._moved(0);
    }, done);
  }

  // out of the form, the page, or on a phone the selection
  _back() {
    this._draft = null;
    if (this._entry.steps) history.go(-this._entry.steps);
    else
      this._go(() => {
        this._page = null;
        this._sel = null;
        this._moved(0);
      });
  }

  _moved(top, focus = true) {
    this._renderEditor();
    this._renderLive();
    window.scrollTo(0, top);
    if (focus) this.shadowRoot.querySelector(this._draft ? '[data-form="name"]' : ".title")?.focus({ preventScroll: true });
  }

  _content(d) {
    return JSON.stringify([d.domain, d.name, [...d.entities].sort(), d.hide_members, d.all, d.area]);
  }

  _dirty() {
    return !!this._draft && this._content(this._draft) !== this._draft.saved;
  }

  // leaving a changed form asks first
  _guard(act) {
    if (!this._dirty()) act();
    else this._ask({ title: "Discard changes?", text: "The changes to this group are not saved.", label: "Discard" }, act);
  }

  // a group to change, or none for a new one, which can start with some content
  _edit(group, start = {}) {
    this._go(() => {
      this._openForm(group, start);
      this._moved(0);
    });
  }

  _openForm(group, start = {}) {
    this._form = group ? { id: group.id } : { start };
    const entities = group ? this._present(group) : start.entities || [];
    this._draft = {
      id: group?.id,
      from: group ? this._stateOf(group) : null,
      gone: group ? this._gone(group) : [],
      mode: group ? "edit" : "create",
      entryId: group?.entry_id,
      ownEntity: group?.entity_id,
      helper: group?.source === "helper",
      domain: group?.domain || start.domain || "light",
      name: group?.name || start.name || "",
      entities,
      order: entities, // these stay on top while the form is open
      hide_members: !!group?.options?.hide_members,
      all: !!group?.options?.all,
      search: "",
    };
    this._draft.saved = this._content(this._draft);
  }

  _saveMessage(d) {
    const base = { name: d.name, entities: d.entities, hide_members: d.hide_members, all: d.all };
    return d.mode === "create"
      ? { type: "group_manager/helper/create", domain: d.domain, ...base, ...(d.area ? { area_id: d.area } : {}) }
      : { type: "group_manager/helper/update", entry_id: d.entryId, ...base };
  }

  // A Home Assistant group cannot contain these switches, so it changes to a Group Manager group.
  _formSwitches(d) {
    return d.helper && d.domain === "light" ? d.entities.filter((id) => id.startsWith("switch.")) : [];
  }

  // what the form changes; none: nothing
  _savePreview(d) {
    const g = d.mode === "edit" ? this._groupById(d.moved || d.id) : null;
    const from = g ? this._stateOf(g) : d.from;
    const to = { name: d.name.trim(), entities: this._formEntities(d), hide_members: !!d.hide_members, all: !!d.all };
    const sorted = (x) => x && { ...x, entities: [...x.entities].sort() };
    if (same(sorted(from), sorted(to))) return null;
    if (!from) to.area = this._formArea(d);
    const lines = [];
    if (this._formSwitches(d).length) lines.push(this._typeLine(from.name, "own"));
    lines.push(this._groupLine(from, to, d.domain));
    const hidden = (id) => !!this._hass.entities?.[id]?.hidden;
    const hide = to.hide_members ? to.entities.filter((id) => this._hass.entities?.[id] && !hidden(id)) : [];
    const show = from?.hide_members ? from.entities.filter((id) => hidden(id) && !(to.hide_members && to.entities.includes(id))) : [];
    const names = (ids) => this._short(ids.map((id) => this._name(id)));
    if (hide.length) lines.push(this._line("light", `Hide ${plural(hide.length, "member")}`, names(hide), `${rowsHtml(hide.map((id) => this._name(id)))}<p>Home Assistant does not show them on its own dashboards. They continue to work.</p>`));
    if (show.length) lines.push(this._line("light", `Show ${plural(show.length, "member")} again`, names(show), rowsHtml(show.map((id) => this._name(id)))));
    const uses = d.ownEntity ? [...new Set([...this._groupControls(d.ownEntity), ...this._screensOf(d.ownEntity).map((x) => x.screen.name)])] : [];
    if (uses.length) lines.push(this._line("info", `${plural(uses.length, "place")} ${uses.length === 1 ? "uses" : "use"} this group`, this._short(uses), `${rowsHtml(uses)}<p>They do not change. They control or show the group with its new members.</p>`));
    const next = !from && (this._separate(d.entities, true) || this._usedAlone(d.entities));
    return { title: from ? "Save group?" : "Create group?", text: next ? "After this, you select where the group is used." : "", lines, note: UNDO, label: from ? "Save group" : "Create group", tone: "accent" };
  }

  // Undo of a saved group. from: how it was; helper: it was a Home Assistant group
  async _undoSave(d, from, helper) {
    try {
      const entities = from.entities.filter((id) => !this._isMissing(id));
      await this._hass.connection.sendMessagePromise(this._saveMessage({ ...from, entities, mode: "edit", entryId: d.entryId }));
      if (helper) await this._changeType(d.entryId, from.name, false);
      else this._toast("Change undone");
    } catch (err) {
      this._toast(`Could not undo the change of ${from.name}: ${reason(err)}`);
    }
  }

  // confirmed: the user saw the preview
  async _save(confirmed = false) {
    const d = this._draft;
    if (!d || (d.saving && !confirmed)) return;
    d.errName = d.name.trim() ? "" : "Enter a name for the group.";
    d.errMembers = d.entities.length ? "" : "Select at least one member.";
    d.error = null;
    if (d.errName || d.errMembers) {
      this._renderForm();
      this.shadowRoot.querySelector(`[data-form="${d.errName ? "name" : "search"}"]`)?.focus();
      return;
    }
    if (!confirmed) {
      if (this._savePreview(d)) return this._preview(() => this._savePreview(d), () => (this._draft === d ? this._save(true) : undefined));
      this._back(); // nothing to save
      return;
    }
    d.saving = true;
    this._renderForm();
    try {
      const switches = this._formSwitches(d);
      const g = this._groupById(d.moved || d.id);
      const from = g ? this._stateOf(g) : d.from;
      const to = { name: d.name.trim(), entities: this._formEntities(d), hide_members: !!d.hide_members, all: !!d.all };
      if (switches.length) {
        // from now on the form changes the new group, also if the save fails
        const { entry_id: entryId, id } = await this._hass.connection.sendMessagePromise({ type: "group_manager/helper/change", entry_id: d.entryId });
        Object.assign(d, { entryId, moved: id, helper: false, wasHelper: true });
      }
      const result = await this._hass.connection.sendMessagePromise(this._saveMessage({ ...d, entities: this._formEntities(d), area: this._formArea(d) }));
      if (d.mode === "create")
        this._toast(`${to.name} created`, () => {
          const made = this._groupById(result.id);
          if (made) this._askDelete(made);
        });
      else this._toast("Successfully saved", () => this._undoSave(d, from, d.wasHelper), () => [this._groupLine(to, from, d.domain), d.wasHelper && this._typeLine(from.name, "helper")].filter(Boolean));
      // the form can be closed, or another one opened, while the save ran
      if (this._draft !== d) return;
      if (d.moved) {
        this._toGroup(d.moved);
        return;
      }
      if (d.mode === "edit") {
        this._back();
        return;
      }
      const id = result.id;
      this._toGroup(id);
      // then the preview of the automations that can use it; Back goes to the group
      if (this._separate(d.entities, true) || this._usedAlone(d.entities)) {
        this._created = id;
        this._visit("use-group", id);
      }
    } catch (err) {
      d.saving = false;
      d.error = reason(err);
      if (this._draft === d) {
        this._renderPicker();
        this._renderForm();
      }
    }
  }

  // The page of a group that is new, or has a new id, in place of this one: Back does not come here again.
  _toGroup(id) {
    if (!this._groupById(id)) this._pending = id;
    this._go(() => {
      this._draft = null;
      this._page = { kind: "group", id };
      this._moved(0);
    }, true);
  }

  // The members with the suggested native group in place of the ones it has.
  _swapped(group, advice) {
    return this._withNative(this._present(group), advice);
  }

  _withNative(ids, advice) {
    const gone = new Set(advice.replaced);
    return [advice.ready.entity_id, ...ids.filter((id) => !gone.has(id))];
  }

  // What the form saves: a native group in place of its lights, if the user does not want them separate.
  _formEntities(d) {
    const advice = d.separate ? null : this._facts(d.entities, d.domain).advice;
    return advice?.ready && !advice.whole ? this._withNative(d.entities, advice) : d.entities;
  }

  _askSwap(group) {
    const build = () => {
      const g = this._groupById(group.id);
      const advice = g && this._factsOf(g).advice;
      if (!advice?.ready || advice.whole) return null;
      const from = this._stateOf(g);
      return { title: `Use ${advice.ready.name}?`, text: `${advice.ready.name} already contains ${listed(advice.replaced.map((id) => this._name(id)))}. The same lights are controlled, with fewer commands.`, lines: [this._groupLine(from, { ...from, entities: this._swapped(g, advice) }, g.domain)], note: UNDO, label: `Use ${advice.ready.name}`, tone: "accent" };
    };
    return this._preview(build, () => this._swap(this._groupById(group.id)));
  }

  async _swap(group) {
    const advice = this._factsOf(group).advice;
    if (this._busy || !advice?.ready || advice.whole) return;
    const message = (entities) =>
      this._saveMessage({
        mode: "edit",
        entryId: group.entry_id,
        name: group.name,
        entities,
        hide_members: !!group.options?.hide_members,
        all: !!group.options?.all,
      });
    const send = async (entities, done) => {
      this._busy = true;
      this._renderLive();
      try {
        await this._hass.connection.sendMessagePromise(message(entities));
        done();
      } catch (err) {
        this._busy = false;
        this._renderLive();
        this._toast(`Could not change ${group.name}: ${err?.message || err}`);
      }
    };
    const before = this._present(group);
    await send(this._swapped(group, advice), () =>
      this._toast(`${group.name} now uses ${advice.ready.name}`, () => send(before, () => this._toast("Change undone")), () => [this._groupLine({ ...this._stateOf(group), entities: this._swapped(group, advice) }, { ...this._stateOf(group), entities: before }, group.domain)]),
    );
  }

  async _dismiss(s, dismissed) {
    const send = (value) =>
      this._hass.connection
        .sendMessagePromise({ type: "group_manager/suggestion/dismiss", suggestion_id: s.id, dismissed: value })
        .then(() => true)
        .catch((err) => {
          this._toast(`Could not ${value ? "dismiss" : "restore"} the suggestion: ${err?.message || err}`);
          return false;
        });
    if (!(await send(dismissed))) return;
    if (dismissed && this._page?.id === s.id) this._back();
    this._toast(dismissed ? "Suggestion dismissed" : "Suggestion restored", () => send(!dismissed));
  }

  async _delete(group) {
    try {
      await this._hass.connection.sendMessagePromise({ type: "group_manager/helper/delete", entry_id: group.entry_id });
      if (this._page?.id === group.id) this._back();
      this._toast("Successfully deleted");
    } catch (err) {
      this._toast(`Could not delete ${group.name}: ${err?.message || err}`);
    }
  }
}
// Home Assistant's design tokens, each with its value as the fallback.
const sp = (n) => `var(--ha-space-${n}, ${n * 4}px)`;
const FONT = { s: 12, m: 14, l: 16, xl: 20, "2xl": 24 };
const fs = (size) => `var(--ha-font-size-${size}, ${FONT[size]}px)`;
const RADIUS = { sm: 4, md: 8, lg: 12, "3xl": 24, pill: 9999 };
const br = (size) => `var(--ha-border-radius-${size}, ${RADIUS[size]}px)`;
const MEDIUM = "var(--ha-font-weight-medium, 500)";
const BOLD = "var(--ha-font-weight-bold, 700)";
const FAST = "var(--ha-animation-duration-fast, 150ms)";

const STYLE = `
:host {
  display: block; min-height: 100vh;
  background: var(--primary-background-color); color: var(--primary-text-color);
  font-family: var(--ha-font-family-body, Roboto, sans-serif); font-size: ${fs("m")}; line-height: 1.4;
  -webkit-font-smoothing: antialiased;
  --gm-card: var(--ha-card-background, var(--card-background-color, #fff));
  --gm-line: var(--divider-color, #e0e0e0);
  --gm-edge: var(--ha-color-border-neutral-loud, var(--secondary-text-color));
  --gm-link: color-mix(in srgb, var(--primary-color) 60%, var(--primary-text-color));
  --gm-direct: color-mix(in srgb, var(--error-color, #db4437) 85%, var(--primary-text-color));
  --gm-soft: var(--ha-color-fill-primary-normal-resting, color-mix(in srgb, var(--primary-color) 14%, transparent));
  --gm-quiet: var(--ha-color-fill-neutral-normal-resting, var(--secondary-background-color, rgba(127, 127, 127, 0.14)));
}
* { box-sizing: border-box; }
[hidden] { display: none !important; }
svg { width: 24px; height: 24px; fill: currentColor; flex: none; }
h1, h2, h3, p { margin: 0; }
h2, h3 { font-weight: ${BOLD}; line-height: var(--ha-line-height-condensed, 1.2); }
button, input, select { font: inherit; color: inherit; }
button { cursor: pointer; }
button:focus-visible, a:focus-visible, input:focus-visible, select:focus-visible {
  outline: 2px solid var(--ha-color-focus, var(--primary-color)); outline-offset: 2px; }
.muted, .sub { color: var(--secondary-text-color); }
.sub { font-size: ${fs("s")}; }
.toolbar {
  display: flex; align-items: center; gap: ${sp(1)}; height: var(--header-height, 56px); padding: 0 ${sp(3)};
  background: var(--app-header-background-color, var(--primary-color));
  color: var(--app-header-text-color, var(--text-primary-color, #fff));
  border-bottom: var(--app-header-border-bottom, none);
  position: sticky; top: 0; z-index: 2;
}
.title:focus { outline: none; }
.title { flex: 1; min-width: 0; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; font-size: ${fs("xl")}; font-weight: 400; margin-left: ${sp(1)}; }
.toolbar button { background: none; border: none; border-radius: ${br("pill")}; }
.toolbar button:hover { background: rgba(127, 127, 127, 0.15); }
.toolbar button:focus-visible { outline-color: currentColor; outline-offset: -2px; }
.icon-btn { display: grid; place-items: center; width: 48px; height: 48px; margin-left: calc(-1 * ${sp(2)}); }
.tb-btn { display: inline-flex; align-items: center; gap: ${sp(1)}; height: 40px; padding: 0 ${sp(4)} 0 ${sp(2)}; font-weight: ${MEDIUM}; }
.content { max-width: calc(var(--ha-content-width-wide, 1280px) + 2 * var(--ha-content-gutter, 16px)); margin: 0 auto;
  padding: ${sp(5)} var(--ha-content-gutter, 16px) ${sp(8)}; }
.content { container-type: inline-size; }
.start { display: flex; flex-direction: column; gap: ${sp(3)}; }
.start > div:empty { display: none; }
.bar { display: flex; flex-wrap: wrap; align-items: center; gap: ${sp(3)}; padding: ${sp(3)} ${sp(4)}; border-radius: ${br("lg")}; background: var(--gm-quiet); }
.bar.on { background: var(--gm-soft); }
.bar > div { flex: 1 1 240px; min-width: 0; }
.view-row { display: flex; flex-wrap: wrap; align-items: center; gap: ${sp(1)} ${sp(4)}; }
.view-row:not(:has(.view-slot > *)) { display: none; }
.view-slot { display: flex; align-items: center; gap: ${sp(2)}; margin-inline-start: auto; }
.view-slot:empty { display: none; }
.chips { display: flex; flex-wrap: wrap; align-items: center; gap: ${sp(2)}; margin: ${sp(3)} 0; }
.chip { display: inline-flex; align-items: center; gap: ${sp(1)}; min-height: 32px; padding: 0 ${sp(3)}; border: 1px solid var(--gm-edge); border-radius: ${br("lg")}; background: none; }
.chip svg { width: 18px; height: 18px; }
.chip.on { background: var(--gm-soft); border-color: transparent; }
.view-slot .seg button { flex: none; min-height: 32px; white-space: nowrap; }
.bar strong { font-size: ${fs("l")}; font-weight: ${MEDIUM}; overflow-wrap: anywhere; }
.top { position: sticky; top: var(--header-height, 56px); z-index: 2; display: flex; flex-direction: column; gap: ${sp(2)}; padding-bottom: ${sp(1)}; background: var(--primary-background-color); }
.top:not(:has(.bar)) { display: none; }
.legend { position: sticky; bottom: 0; z-index: 1; display: flex; flex-wrap: wrap; gap: ${sp(1)} ${sp(6)}; padding: ${sp(2)} ${sp(1)}; background: var(--primary-background-color); font-size: ${fs("s")}; }
.legend span { display: inline-flex; align-items: center; gap: ${sp(2)}; }
.legend [hidden] { display: none; }
.legend .line { width: 32px; height: 8px; }
.board { position: relative; }
.lines { position: absolute; inset: 0; width: 100%; height: 100%; overflow: visible; pointer-events: none; }
.e { fill: none; stroke: var(--gm-edge); stroke-width: 1.5; opacity: 0.5; }
.e.dev { stroke: var(--primary-color); stroke-width: 4; opacity: 0.4; }
.e.lit { stroke: var(--gm-link); stroke-width: 2; opacity: 1; }
.e.dev.lit { stroke: var(--primary-color); stroke-width: 4; }
.e.direct, .e.direct.lit { stroke: var(--gm-direct); }
.e.direct { opacity: 0.7; }
.e.direct.lit { opacity: 1; }
.e.link { stroke-dasharray: 6 4; }
.e.dim { opacity: 0.13; }
.link-box { background: var(--gm-quiet); }
.link-box > * + * { margin-top: ${sp(1)}; }
.cols { display: flex; flex-direction: column; gap: ${sp(5)}; }
.area-block { padding: ${sp(4)} ${sp(5)} ${sp(5)}; border: 1px solid var(--gm-line); border-radius: ${br("lg")}; background: color-mix(in srgb, var(--gm-quiet) 45%, transparent); }
.area-more { padding: 0 ${sp(5)}; }
.narrow .area-block { padding: ${sp(3)}; }
.narrow .area-more { padding: 0 ${sp(3)}; }
.area-cols { display: grid; grid-template-columns: 280px 280px minmax(280px, 380px); column-gap: ${sp(16)}; justify-content: space-between; align-items: start; }
@container (max-width: 1049px) { .area-cols { grid-template-columns: repeat(auto-fit, minmax(min(100%, 280px), 1fr)); column-gap: ${sp(6)}; } .area-cols > :empty { display: none; } }
.narrow .area-cols { grid-template-columns: minmax(0, 1fr); }
.area-cols > div { min-width: 0; }
.area-head { display: flex; flex-wrap: wrap; align-items: baseline; justify-content: space-between; gap: ${sp(1)} ${sp(4)}; }
.cols h2 { font-size: ${fs("xl")}; font-weight: ${MEDIUM}; overflow-wrap: anywhere; }
h3.section, h4.section { margin: ${sp(4)} ${sp(1)} ${sp(2)}; font-size: ${fs("m")}; color: var(--secondary-text-color); }
.none { padding: ${sp(4)} ${sp(1)}; }
.area-cols > div > .btn { margin-top: ${sp(3)}; }
.btn + .none { padding: 0 ${sp(4)}; font-size: ${fs("s")}; }
.items { display: flex; flex-direction: column; gap: ${sp(2)}; }
.item { position: relative; z-index: 1; overflow: hidden; background: var(--gm-card); border: 1px solid var(--ha-card-border-color, var(--gm-line)); border-radius: ${br("lg")}; }
.item:hover { border-color: var(--gm-edge); }
.item > button { display: flex; align-items: flex-start; gap: ${sp(3)}; width: 100%; min-height: 48px; padding: ${sp(2)} ${sp(3)}; border: none; background: none; text-align: start; }
.item.one > button { align-items: center; }
.item.one .side { align-self: center; }
.item .row { display: flex; align-items: center; justify-content: space-between; gap: ${sp(2)}; min-height: 20px; }
.item .row + .row { margin-top: 2px; }
.item.light .name { min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.item.light .hints { display: flex; gap: ${sp(3)}; min-width: 0; }
.item.light .hints > span { margin: 0; min-width: 0; flex-wrap: nowrap; white-space: nowrap; }
.item.light .hints > span > span { overflow: hidden; text-overflow: ellipsis; }
/* the icons stand on the line of the text */
.item.light .hints svg { position: relative; top: -2px; }
/* the connection: small, at the top right of the icon */
.kinds { flex: none; display: flex; align-items: flex-start; width: 34px; height: 24px; }
.kinds .conns { flex-wrap: nowrap; gap: 0; max-width: none; margin: -2px 0 0 -4px; }
.item > button:has(.kinds) { gap: ${sp(2)}; }
.kinds .conn svg { width: 14px; height: 14px; }
/* a group or a remote: its connections in place of an icon */
.types { flex: none; width: 24px; }
.types .conns, .types .conn { display: flex; flex-direction: column; align-items: center; gap: 2px; color: var(--gm-link); }
.types .conn svg { width: 24px; height: 24px; }
.types.many .conn svg { width: 18px; height: 18px; }
.item.one .types.many { margin: calc(-1 * ${sp(1)}) 0; }
.item > button:focus-visible { outline-offset: -3px; border-radius: ${br("lg")}; }
.item.near { border-color: var(--primary-color); }
.item.sel { border-color: var(--primary-color); box-shadow: 0 0 0 1px var(--primary-color); background: linear-gradient(var(--gm-soft), var(--gm-soft)), var(--gm-card); }
.item.dim > button { opacity: 0.6; }
.item.dim > button:hover, .item.dim > button:focus-visible { opacity: 1; }
.item.dim .sub { color: inherit; }
.item .what { display: flex; color: var(--gm-link); }
.tip.warn svg { color: var(--warning-color, #ffa600); }
.setting { display: inline-flex; align-items: center; justify-content: flex-end; gap: ${sp(2)}; }
.swatch { flex: none; width: 20px; height: 20px; border: 1px solid var(--gm-edge); border-radius: 50%; }
.fix { display: flex; flex-direction: column; gap: ${sp(2)}; padding: ${sp(3)} 0; border-bottom: 1px solid var(--gm-line); }
.tip.unused, .tip.unused svg { color: var(--secondary-text-color); }
.item .what.gone { color: var(--secondary-text-color); }
.gap, .slash { fill: none; stroke: var(--gm-card); stroke-width: 6; }
.slash { stroke: currentColor; stroke-width: 2; }
.item .text { flex: 1; min-width: 0; }
.item .sub { display: flex; flex-wrap: wrap; align-items: center; gap: ${sp(1)} ${sp(2)}; margin-top: 2px; }
.item.sel .native, .item.sel .software { background: var(--gm-card); }
.conns { flex: none; display: flex; flex-wrap: wrap; justify-content: flex-end; gap: ${sp(1)} ${sp(2)}; max-width: 76px; }
.side { flex: none; align-self: stretch; display: flex; flex-direction: column; justify-content: space-between; align-items: flex-end; gap: ${sp(1)}; }
.screens { flex-wrap: nowrap; gap: ${sp(1)}; }
.conn { display: inline-flex; color: var(--secondary-text-color); }
.conn svg { width: 20px; height: 20px; }
.hint { padding: 0 ${sp(1)} ${sp(2)}; font-size: ${fs("s")}; }
.alert-actions { display: flex; flex-wrap: wrap; gap: ${sp(2)}; }
.bad { color: color-mix(in srgb, var(--error-color, #db4437) 80%, var(--primary-text-color)); }
.item.idea { padding: ${sp(3)}; border: 1px dashed var(--gm-edge); }
.idea > .name { display: block; padding-inline-end: ${sp(8)}; }
.idea > .icon-btn { position: absolute; top: 0; inset-inline-end: 0; width: 40px; height: 40px; margin: 0; color: var(--secondary-text-color); }
.idea > .icon-btn svg { width: 20px; height: 20px; }
.idea .actions { justify-content: flex-start; gap: ${sp(2)}; }
.idea .actions .btn.plain { padding-inline: ${sp(2)}; }
.page { background: var(--gm-card); border: 1px solid var(--ha-card-border-color, var(--gm-line));
  border-radius: var(--ha-card-border-radius, 12px); padding: ${sp(6)}; }
.narrow .page { padding: ${sp(4)}; }
.two { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); gap: ${sp(3)} ${sp(10)}; align-items: start; }
.two > div { display: flex; flex-direction: column; gap: ${sp(2)}; min-width: 0; }
.stack > div > h3:first-child { margin-top: 0; }
.stack > div { display: flex; flex-direction: column; gap: ${sp(2)}; }
.stack > div + div { margin-top: ${sp(3)}; }
.two .btn { align-self: flex-start; }
.form { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); grid-template-areas: "name members" "options members"; grid-template-rows: auto 1fr; gap: ${sp(5)} ${sp(10)}; }
.f-name { grid-area: name; }
.f-members { grid-area: members; }
.f-options { grid-area: options; }
.form > div { display: flex; flex-direction: column; gap: ${sp(3)}; min-width: 0; }
@container (max-width: 760px) {
  .two { grid-template-columns: minmax(0, 1fr); }
  .form { grid-template-columns: minmax(0, 1fr); grid-template-areas: "name" "members" "options"; grid-template-rows: none; }
  .form .picker { max-height: 320px; }
}
.find-row { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: ${sp(3)}; }
.find-row:not(:has(.search:not([hidden]))) { display: none; }
.find-row .search { display: block; flex: 1 1 280px; max-width: 480px; height: 40px; font-size: ${fs("m")}; }
.narrow .find-row .search { max-width: none; }
input[type="search"], input[type="text"], select {
  width: 100%; height: ${sp(11)}; padding: 0 ${sp(3)}; font-size: ${fs("l")};
  background: var(--gm-card); border: 1px solid var(--gm-edge); border-radius: ${br("md")}; }
select { font-size: ${fs("m")}; }
input[aria-invalid="true"] { border-color: var(--error-color, #db4437); }
.seg { display: flex; gap: ${sp(1)}; padding: ${sp(1)}; border-radius: ${br("lg")}; background: var(--gm-quiet); }
.seg button { flex: 1; min-height: 40px; border: none; border-radius: ${br("md")}; background: none; }
.seg button.on { background: var(--gm-card); font-weight: ${MEDIUM}; box-shadow: 0 1px 3px rgba(0, 0, 0, 0.25); }
.member:hover, .pick:hover { background: color-mix(in srgb, var(--primary-text-color) 4%, transparent); }
.member:focus-visible { outline-offset: -2px; }
.name { font-weight: ${MEDIUM}; overflow-wrap: anywhere; }
.item .name { display: block; }
.kind { padding: 2px ${sp(2)}; border-radius: ${br("pill")}; font-weight: ${MEDIUM}; color: var(--primary-text-color); white-space: nowrap; }
.kind.from { border: 1px solid var(--divider-color, #e0e0e0); font-weight: 400; }
.kind-box { padding: ${sp(3)} ${sp(4)}; border-radius: ${br("lg")}; }
.native { background: var(--gm-soft); }
.hybrid { box-shadow: inset 0 0 0 1px var(--primary-color); }
.software { background: var(--gm-quiet); }
.tip { display: flex; align-items: center; gap: ${sp(1)}; margin-top: ${sp(1)}; font-size: ${fs("s")}; font-weight: ${MEDIUM}; }
.item.zha { display: flex; flex-direction: column; gap: ${sp(3)}; padding: ${sp(4)}; }
.item.zha select { display: block; margin-top: ${sp(2)}; font-weight: 400; }
.tip svg { width: 16px; height: 16px; color: var(--info-color, #039be5); }
.member > svg { width: 20px; height: 20px; color: var(--secondary-text-color); }
.alert { display: flex; gap: ${sp(2)}; padding: ${sp(2)}; border-radius: ${br("sm")}; overflow-wrap: anywhere;
  --gm-type: var(--info-color, #039be5); background: color-mix(in srgb, var(--gm-type) 12%, transparent); }
.alert.warning { --gm-type: var(--warning-color, #ffa600); }
.alert.error { --gm-type: var(--error-color, #db4437); }
.alert > svg { color: var(--gm-type); }
.alert > div { flex: 1; min-width: 0; padding: 2px 0; }
.alert-title { font-weight: ${BOLD}; }
.alert .btn { margin-top: ${sp(3)}; }
.notice-slot .alert { margin-bottom: ${sp(3)}; }
.errors-slot { display: flex; flex-direction: column; gap: ${sp(2)}; }
.detail, .editor { display: flex; flex-direction: column; gap: ${sp(3)}; }
.detail:empty, .editor:empty { display: none; }
.detail h2 { font-size: ${fs("2xl")}; overflow-wrap: anywhere; }
.detail h3 { margin-top: ${sp(3)}; font-size: ${fs("m")}; }
.d-head { display: flex; align-items: flex-start; gap: ${sp(4)}; }
.d-title { flex: 1; min-width: 0; }
.meta { overflow-wrap: anywhere; }
.d-title .muted { margin-top: ${sp(1)}; overflow-wrap: anywhere; }
.link { padding: 0; border: none; background: none; color: inherit; text-decoration: underline; text-align: start; }
.member { display: flex; align-items: center; gap: ${sp(3)}; width: 100%; min-height: 48px; padding: ${sp(2)} 0;
  border: none; border-bottom: 1px solid var(--gm-line); background: none; text-align: start; }
a.member { color: inherit; text-decoration: none; }
.m-name { flex: 1; min-width: 0; overflow-wrap: anywhere; }
.m-state .sub { display: block; }
.m-name > .line { display: block; }
.m-name > .press { display: flex; gap: ${sp(2)}; }
.press .muted { flex: none; min-width: 92px; }
.m-name + .which { flex: 0 1 auto; max-width: 50%; text-align: end; overflow-wrap: anywhere; }
.m-state { text-align: end; }
.changes { display: flex; flex-direction: column; gap: ${sp(1)}; margin: 0; padding-inline-start: ${sp(5)}; }
.actions { display: flex; flex-wrap: wrap; align-items: center; justify-content: flex-end; gap: ${sp(3)}; margin-top: ${sp(2)}; }
.btn { display: inline-flex; align-items: center; justify-content: center; min-height: 40px; padding: ${sp(1)} ${sp(4)};
  border: 1px solid transparent; border-radius: ${br("pill")}; background: none; color: var(--gm-link);
  font-weight: ${MEDIUM}; text-decoration: none; transition: background ${FAST} ease-out; }
.btn:hover { background: color-mix(in srgb, var(--primary-color) 10%, transparent); }
.btn.outlined { border-color: var(--primary-color); }
.btn.accent { background: var(--ha-color-fill-primary-loud-resting, var(--primary-color)); color: var(--ha-color-on-primary-loud, var(--text-primary-color, #fff)); }
.btn.danger { background: var(--ha-color-fill-danger-loud-resting, var(--error-color, #db4437)); color: var(--ha-color-on-danger-loud, #fff); }
.btn.accent:hover, .btn.danger:hover { filter: brightness(0.93); }
.btn.danger-text { color: color-mix(in srgb, var(--error-color, #db4437) 80%, var(--primary-text-color)); }
.btn:disabled { opacity: 0.5; cursor: default; }
.toggle { flex: none; position: relative; width: 48px; height: 24px; padding: 0; border: 1px solid var(--gm-edge); border-radius: ${br("pill")};
  background: var(--gm-quiet); }
.toggle::after { content: ""; position: absolute; inset: -9px; }
.toggle span { position: absolute; top: 2px; inset-inline-start: 2px; width: 18px; height: 18px; border-radius: 50%; background: var(--gm-edge);
  transition: inset-inline-start ${FAST} ease; }
.toggle.on { background: var(--gm-soft); border-color: var(--primary-color); }
.toggle.on span { inset-inline-start: 26px; background: var(--primary-color); }
.toggle:disabled { opacity: 0.4; cursor: default; }
.field, .field-title { font-weight: ${MEDIUM}; }
.field input { display: block; margin-top: ${sp(2)}; font-weight: 400; }
.lamp-part { display: block; margin-top: ${sp(3)}; }
.lamp-part .sub { display: block; font-weight: 400; }
.lamp-part select { width: 100%; }
.field-title .muted { font-weight: 400; }
.field-error { font-size: ${fs("s")}; color: color-mix(in srgb, var(--error-color, #db4437) 80%, var(--primary-text-color)); }
.field-error:empty, .error-slot:empty { display: none; }
.facts-slot { display: flex; flex-direction: column; gap: ${sp(2)}; }
.picker { max-height: 680px; overflow: auto; border: 1px solid var(--gm-line); border-radius: ${br("md")}; }
.picker > p { padding: ${sp(4)}; }
.pick { display: flex; align-items: center; gap: ${sp(4)}; min-height: 48px; padding: ${sp(2)} ${sp(4)}; cursor: pointer; }
.pick .sub { display: block; }
.pick + .pick { border-top: 1px solid var(--gm-line); }
.pick:has(input:checked) { background: var(--gm-soft); }
input[type="checkbox"] { flex: none; width: 20px; height: 20px; margin: 0; accent-color: var(--primary-color); }
.check .line { display: block; }
.check.use { align-items: flex-start; padding: ${sp(1)} 0 ${sp(1)} ${sp(2)}; }
.h-row { display: flex; align-items: center; justify-content: space-between; gap: ${sp(3)}; }
.h-row h3 { margin: 0; }
.area-row { display: flex; flex-wrap: wrap; align-items: center; gap: ${sp(1)} ${sp(3)}; padding: ${sp(1)} 0; border-bottom: 1px solid var(--gm-line); }
.area-row .check { flex: 1 1 260px; min-width: 0; min-height: 48px; }
.area-row .line { display: block; }
.area-row select, .area-bar select { flex: 0 1 260px; width: auto; }
.narrow .area-row select, .narrow .area-bar select { flex: 1 1 100%; }
.h-buttons { display: flex; flex-wrap: wrap; gap: ${sp(2)}; }
.lamp { padding: ${sp(2)} 0; border-bottom: 1px solid var(--gm-line); }
.lamp .area-row { padding: 0; border: none; }
.lamp .area-row .member { flex: 1 1 260px; width: auto; border: none; }
.lamp-buttons { display: flex; flex-wrap: wrap; }
.lamp-best { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 0 ${sp(3)}; padding: ${sp(1)} ${sp(3)}; border-radius: ${br("md")}; background: var(--gm-soft); overflow-wrap: anywhere; }
.lamp-ask { margin: ${sp(1)} 0; font-weight: ${MEDIUM}; }
.lamp-used { margin: 0; }
.btn.lamp-used { margin-inline-start: -${sp(4)}; }
.boxed > :not(.area-row) { margin-inline-start: ${sp(8)}; }
.boxed > .btn.lamp-used { margin-inline-start: ${sp(4)}; }
.lamp-uses { padding-inline-start: ${sp(3)}; }
.use-row { display: grid; grid-template-columns: auto minmax(0, 1fr); align-items: start; gap: ${sp(3)}; }
.use-row > input { margin-top: ${sp(4)}; }
.area-list { display: flex; flex-direction: column; gap: ${sp(1)}; }
.area-bar { position: sticky; bottom: ${sp(4)}; z-index: 1; background: linear-gradient(var(--gm-soft), var(--gm-soft)), var(--gm-card); }
.narrow .area-bar > div { flex: 1 1 100%; }
.foot { position: sticky; bottom: 0; z-index: 1; justify-content: space-between; padding: ${sp(3)} 0; border-top: 1px solid var(--gm-line); background: var(--gm-card); }
.foot > p { flex: 1 1 260px; }
.foot-buttons { display: flex; flex-wrap: wrap; justify-content: flex-end; gap: ${sp(3)}; margin-inline-start: auto; }
dialog.large[open] { display: flex; flex-direction: column; box-sizing: border-box; width: min(var(--ha-dialog-width-lg, 1024px), calc(100vw - 32px)); max-width: none; max-height: calc(100dvh - 48px); }
dialog.large h2 { font-size: ${fs("2xl")}; }
dialog.large .actions > p { flex: 1 1 200px; margin: 0; color: var(--secondary-text-color); }
dialog.large p { margin: 0; }
.lines-slot { display: flex; flex-direction: column; gap: ${sp(2)}; }
.ask-body .seg button { padding: ${sp(1)} ${sp(2)}; overflow-wrap: anywhere; }
.line-box { border: 1px solid var(--gm-line); border-radius: ${br("md")}; }
.line-box summary { display: flex; align-items: center; gap: ${sp(3)}; min-height: 56px; box-sizing: border-box; padding: ${sp(2)} ${sp(3)}; border-radius: ${br("md")}; list-style: none; cursor: pointer; }
.line-box summary::-webkit-details-marker { display: none; }
.line-box summary svg { flex: none; width: 24px; height: 24px; fill: var(--secondary-text-color); }
.line-box summary svg:last-child { transition: transform ${FAST} ease-out; }
.line-box[open] summary svg:last-child { transform: rotate(90deg); }
.line-box.warn { border-color: var(--warning-color, #ffa600); }
.line-box.warn summary svg:first-child { fill: var(--warning-color, #ffa600); }
.line-box .in { display: flex; flex-direction: column; gap: ${sp(2)}; padding: 0 ${sp(3)} ${sp(3)} 48px; }
.line-box .diff { margin: 0; }
.member[aria-pressed="true"] { background: var(--gm-soft); }
@media (max-width: 600px) {
  dialog.large[open] { width: 100vw; height: 100dvh; max-height: none; margin: 0; padding: ${sp(4)}; border-radius: 0; }
  dialog.large .ask-body { flex: 1; }
  .line-box .in { padding-inline-start: ${sp(3)}; }
}
.ask-body { display: flex; flex-direction: column; gap: ${sp(3)}; margin: ${sp(3)} calc(-1 * ${sp(1)}); padding: ${sp(1)}; overflow: auto; }
.ask-body h3 { font-size: ${fs("m")}; }
.ask-body .line { display: block; }
.field > .line { display: block; }
.field select { display: block; margin-top: ${sp(2)}; font-weight: 400; }
.place { display: flex; flex-direction: column; }
.place.hand { padding-bottom: ${sp(2)}; }
.hand-step { display: flex; justify-content: space-between; align-items: baseline; gap: ${sp(3)}; padding: ${sp(1)} 0; overflow-wrap: anywhere; }
.hand-step .m-state { flex: none; }
.hand-foot { display: flex; flex-direction: column; gap: ${sp(2)}; margin-top: ${sp(2)}; }
.place-actions { display: flex; flex-wrap: wrap; gap: ${sp(2)}; }
.diff { margin: ${sp(1)} 0 ${sp(2)}; padding: ${sp(2)} 0; max-height: 400px; overflow: auto; border-radius: ${br("sm")}; background: var(--gm-quiet); font: ${fs("s")}/1.5 var(--ha-font-family-code, monospace); }
.diff > * { display: block; width: max-content; min-width: 100%; box-sizing: border-box; padding: 0 ${sp(3)}; text-decoration: none; }
.diff del { background: color-mix(in srgb, var(--error-color, #db4437) 18%, transparent); }
.diff ins { background: color-mix(in srgb, var(--success-color, #43a047) 18%, transparent); }
.check { display: flex; align-items: center; gap: ${sp(3)}; min-height: 40px; cursor: pointer; }
.footer { text-align: center; font-size: ${fs("s")}; margin-top: ${sp(6)}; }
dialog { width: min(var(--ha-dialog-width-sm, 320px), calc(100vw - 32px)); padding: ${sp(6)} ${sp(6)} ${sp(4)}; border: none;
  border-radius: ${br("3xl")}; background: var(--card-background-color, #fff); color: inherit; }
dialog::backdrop { background: rgba(0, 0, 0, 0.5); }
dialog h2 { font-size: ${fs("xl")}; font-weight: ${MEDIUM}; }
dialog p { margin: ${sp(3)} 0 ${sp(4)}; overflow-wrap: anywhere; }
@media (prefers-reduced-motion: reduce) { * { transition: none !important; } }
`;

if (!customElements.get("group-manager-panel")) customElements.define("group-manager-panel", GroupManagerPanel);
