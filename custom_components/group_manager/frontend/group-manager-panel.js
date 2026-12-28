// Group Manager sidebar panel: every light and switch group, how many commands
// it needs, and how it can need fewer; and the groups to suggest, because
// automations switch their members together; and what controls each light and
// group: automations, scripts and remotes. Plain web component, no build step; the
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
  back: "M20,11V13H8L13.5,18.5L12.08,19.92L4.16,12L12.08,4.08L13.5,5.5L8,11H20Z",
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
  bulbs:
    "M12,2A7,7 0 0,0 5,9C5,11.38 6.19,13.47 8,14.74V17A1,1 0 0,0 9,18H15A1,1 0 0,0 16,17V14.74C17.81,13.47 19,11.38 19,9A7,7 0 0,0 12,2M9,21A1,1 0 0,0 10,22H14A1,1 0 0,0 15,21V20H9V21Z",
};

const SOURCES = {
  helper: { label: "Home Assistant group", where: "" },
  yaml_group: { label: "YAML group", where: "configuration.yaml" },
  deconz: { label: "deCONZ", where: "deCONZ (Phoscon)" },
  zha: { label: "ZHA", where: "ZHA" },
  z2m: { label: "Zigbee2MQTT", where: "the Zigbee2MQTT frontend" },
  matter_helper: { label: "Matter Binding Helper", where: "Matter Binding Helper" },
};

const PROTOCOLS = { zigbee: "Zigbee", matter: "Matter", group: "Group", unknown: "Unknown", mqtt: "MQTT", esphome: "ESPHome", hue: "Hue" };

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

// what controls a light or group: an automation, or a remote's own binding
const CONTROLS = {
  automation: { icon: "robot", label: "Automation" },
  script: { icon: "script", label: "Script" },
  bilresa: { icon: "remote" },
  deconz: { icon: "remote" },
  z2m: { icon: "remote", label: "Works without Home Assistant" },
  zha: { icon: "remote", label: "Works without Home Assistant" },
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

// what an error in the data is about, when it is not about the groups of a source
const PARTS = {
  suggestions: "automations",
  controls_automation: "automations and scripts",
  controls_bilresa: "IKEA BILRESA bindings",
  controls_deconz: "deCONZ rules",
  controls_z2m: "Zigbee2MQTT bindings",
  controls_zha: "ZHA bindings",
};

// where a new native group is made, by the integration of its members
const NETWORK_APPS = { deconz: "deCONZ (Phoscon)", zha: "ZHA", z2m: "Zigbee2MQTT" };

// the words for a domain: one group of it, its entities
const DOMAINS = { light: { group: "Light group", one: "light", many: "lights" }, switch: { group: "Switch group", one: "switch", many: "switches" } };

const plural = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;
const listed = (names) => {
  if (names.length < 3) return names.join(" and ");
  return `${names.slice(0, -1).join(", ")}, and ${names.at(-1)}`;
};
const esc = (s) =>
  String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const icon = (path) => `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="${path}"></path></svg>`;
const alertBox = (type, title, text, action = "") =>
  `<div class="alert ${type}"${type === "error" ? ' role="alert"' : ""}>${icon(ICONS[type])}<div>${title ? `<div class="alert-title">${esc(title)}</div>` : ""}<div>${esc(text)}</div>${action}</div></div>`;

class GroupManagerPanel extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._data = null; // {groups, suggestions, controls, errors}
    this._error = null;
    this._unsub = null;
    this._subscribing = false;
    this._filter = { search: "", source: "", domain: "", kind: "", show: "", by: "area" }; // show: "" (all), "faster", "suggested", "lights" or "remotes"
    this._sel = null; // the id of the selected group; none: the first in the list
    this._selSuggestion = null; // the same for the suggestions
    this._selLight = null; // the entity id of the selected light or switch
    this._selRemote = null; // the id of the selected remote
    this._oldToo = false; // the details also show the remotes that are gone
    this._from = null; // the group whose member was opened: Back goes there
    this._zha = { device: "", reading: false, result: null }; // the remote to ask for its bindings
    this._dismissedToo = false; // the list also shows the dismissed suggestions
    this._pending = null; // the id of a group just created, until it is in the data
    this._open = false; // narrow screens show the list or the selected group
    this._busy = false; // a swap is on its way
    this._draft = null; // the open form: {mode, entryId, ownEntity, domain, name, entities, hide_members, all, search, order, saved, errName, errMembers, error, saving}
    this._beforeUnload = (e) => {
      if (this._dirty()) e.preventDefault();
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
    if (this._hass && !this._unsub && !this._subscribing) this._subscribe();
    this._render();
  }

  disconnectedCallback() {
    window.removeEventListener("beforeunload", this._beforeUnload);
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
          this._data = data;
          this._error = null;
          this._busy = false;
          if (this._pending && data.groups.some((g) => g.id === this._pending)) this._pending = null;
          this._render();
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

  _index() {
    if (this._indexed === this._data && this._groupsByEntity) return;
    this._indexed = this._data;
    this._groupsByEntity = new Map();
    this._membersByEntity = new Map();
    this._parents = new Map(); // the groups that an entity is a member of
    this._controls = new Map(); // what controls an entity, by itself
    const add = (map, key, value) => map.set(key, [...(map.get(key) || []), value]);
    for (const c of this._data?.controls || []) for (const id of Object.keys(c.does)) add(this._controls, id, c);
    for (const s of this._data?.suggestions || []) for (const m of s.members) this._membersByEntity.set(m.entity_id, m);
    for (const g of this._data?.groups || []) {
      if (g.entity_id) this._groupsByEntity.set(g.entity_id, g);
      for (const m of g.members) {
        this._membersByEntity.set(m.entity_id, m);
        add(this._parents, m.entity_id, g);
      }
    }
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
        through.push({ group, controls: this._controls.get(group.entity_id) || [] });
        if (group.entity_id) visit(group.entity_id);
      }
    };
    visit(entityId);
    const direct = this._controls.get(entityId) || [];
    // who controls it now, once each, the remotes first; not the remotes that are gone
    const all = [...direct, ...through.flatMap((t) => t.controls)].filter((c) => !c.warning);
    const names = [...new Set([...all.filter(isRemote), ...all.filter((c) => !isRemote(c))].map((c) => c.name))];
    return { direct, through, names };
  }

  _light(entityId) {
    const reg = this._hass.entities?.[entityId];
    const area = this._areaName(reg?.area_id || this._hass.devices?.[reg?.device_id]?.area_id);
    return { entity_id: entityId, name: this._name(entityId), area, controls: this._controlsOf(entityId), extra: !!(reg?.entity_category || reg?.hidden) };
  }

  // The lights and switches that are not groups and match the search and the type.
  // Settings of a device and hidden entities are left out, unless something controls them.
  _lights() {
    const { search, domain } = this._filter;
    const q = search.trim().toLowerCase();
    return Object.values(this._hass?.states || {})
      .filter((s) => /^(light|switch)\./.test(s.entity_id) && (!domain || s.entity_id.startsWith(`${domain}.`)) && !this._groupOf(s.entity_id))
      .map((s) => this._light(s.entity_id))
      .filter((l) => {
        if (l.extra && !l.controls.names.length) return false;
        const who = [...l.controls.direct, ...l.controls.through.flatMap((t) => t.controls)].flatMap((c) => [c.name, ...c.triggers.map((t) => t.name)]);
        return !q || [l.name, l.entity_id, l.area, ...who].join(" ").toLowerCase().includes(q);
      })
      .sort((a, b) => !a.area - !b.area || a.area.localeCompare(b.area) || a.name.localeCompare(b.name));
  }

  // Every remote with its buttons, and what each button does: with lights and groups, and which
  // automations it starts. A trigger knows the name of its remote only.
  _remotes() {
    const all = this._data?.controls || [];
    const remotes = new Map();
    for (const c of all) {
      const parts = Object.values(c.does).flat();
      // a motion sensor or a schedule in deCONZ has no buttons
      if (!isRemote(c) || (c.kind === "deconz" && parts.length && !parts.some((p) => p.part))) continue;
      const buttons = new Map(c.buttons.map((b) => [b, []]));
      for (const [id, list] of Object.entries(c.does)) {
        for (const part of new Set(list.map((p) => p.part))) {
          buttons.set(part, [...(buttons.get(part) || []), { target: id, parts: list.filter((p) => p.part === part) }]);
        }
      }
      remotes.set(c.id, { id: c.id, name: c.name, warning: c.warning, edit_url: c.edit_url, buttons });
    }
    for (const c of all) {
      for (const t of c.triggers.filter((x) => x.remote)) {
        const same = [...remotes.values()].filter((x) => x.name === t.name && !x.warning);
        const id = same.length === 1 ? same[0].id : `trigger:${t.name}`;
        if (!remotes.has(id)) remotes.set(id, { id, name: t.name, warning: null, edit_url: null, buttons: new Map() });
        const { buttons } = remotes.get(id);
        const uses = buttons.get(t.part) || [];
        if (!uses.some((u) => u.control === c && u.press === t.press)) buttons.set(t.part, [...uses, { control: c, press: t.press }]);
      }
    }
    const q = this._filter.search.trim().toLowerCase();
    const words = (u) => (u.control ? u.control.name : `${this._name(u.target)} ${u.target}`);
    return [...remotes.values()]
      .map((x) => ({ ...x, uses: [...x.buttons.values()].flat() }))
      .filter((x) => !q || [x.name, ...x.uses.map(words)].join(" ").toLowerCase().includes(q))
      .sort((a, b) => !!a.warning - !!b.warning || a.name.localeCompare(b.name));
  }

  _currentRemote(remotes = this._remotes()) {
    return remotes.find((x) => x.id === this._selRemote) || remotes[0] || null;
  }

  _currentLight(lights = this._lights()) {
    if (this._selLight && this._state(this._selLight)) {
      return lights.find((l) => l.entity_id === this._selLight) || this._light(this._selLight); // also when a filter hides it
    }
    return lights[0] || null;
  }

  _isNative(g) {
    return g?.mechanism === "native_multicast";
  }

  // What an entity talks over, and the Zigbee network it is on. Only members of
  // one network can be one native group.
  _talks(entityId) {
    const reg = this._hass?.entities?.[entityId];
    const platform = reg?.platform;
    const device = reg?.device_id ? this._hass?.devices?.[reg.device_id] : undefined;
    const entry = device?.primary_config_entry || device?.config_entries?.[0] || "";
    if (platform === "deconz" || platform === "zha") return { protocol: "zigbee", app: platform, network: `${platform}:${entry}` };
    if (platform === "mqtt" && (device?.identifiers || []).some(([d, id]) => d === "mqtt" && String(id).startsWith("zigbee2mqtt_")))
      return { protocol: "zigbee", app: "z2m", network: `z2m:${device.via_device_id || ""}` };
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
      advice,
      label: KINDS[kind].label + (entityIds.length ? ` · ${plural(commands, "command")}` : ""),
      text: KINDS[kind].text + (native || advice ? "" : this._limit([...walk.leaves], domain)),
    };
  }

  // Why a software group cannot need fewer commands, when there is a known reason.
  _limit(leaves, domain) {
    const talks = leaves.map((id) => this._talks(id));
    if (talks.length > 1 && talks.every((t) => t.protocol === "matter")) return " Home Assistant has no native Matter groups yet.";
    if (domain === "switch" && talks.length > 1 && talks.every((t) => t.app === "deconz")) return " deCONZ has no native groups for switches.";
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
        // a group entity on the network is not a device; deCONZ groups are light groups
        if (!network || this._groupOf(id) || (app === "deconz" && domain !== "light")) continue;
        if (!networks.has(network)) networks.set(network, { app, ids: [] });
        networks.get(network).ids.push(id);
      }
      const best = [...networks.values()].sort((a, b) => b.ids.length - a.ids.length)[0];
      if (!best || best.ids.length < 2) return null;
      replaced = best.ids;
      where = NETWORK_APPS[best.app];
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

  // the groups that match every filter but "Can be faster", with their facts
  _matching() {
    const f = this._filter;
    const q = f.search.trim().toLowerCase();
    return (this._data?.groups || [])
      .map((group) => ({ group, facts: this._factsOf(group) }))
      .filter(({ group: g, facts }) => {
        if (f.source && g.source !== f.source) return false;
        if (f.domain && g.domain !== f.domain) return false;
        if (f.kind && facts.kind !== f.kind) return false;
        if (!q) return true;
        return [g.name, g.entity_id, this._areaName(g.area_id), ...g.members.flatMap((m) => [m.name, this._name(m.entity_id), m.entity_id])]
          .join(" ")
          .toLowerCase()
          .includes(q);
      });
  }

  _filtered(matching = this._matching()) {
    return this._filter.show === "faster" ? matching.filter(({ facts }) => facts.advice) : matching;
  }

  // the suggestions that match the search and the type, the dismissed ones too
  _suggestions() {
    const { search, domain } = this._filter;
    const q = search.trim().toLowerCase();
    return (this._data?.suggestions || []).filter((s) => {
      if (domain && s.domain !== domain) return false;
      const words = [s.name, ...s.uses.map((u) => u.name), ...s.members.flatMap((m) => [this._name(m.entity_id), m.entity_id, this._areaName(m.area_id)])];
      return !q || words.join(" ").toLowerCase().includes(q);
    });
  }

  _currentSuggestion() {
    const shown = this._suggestions().filter((s) => this._dismissedToo || !s.dismissed);
    return shown.find((s) => s.id === this._selSuggestion) || shown.find((s) => !s.dismissed) || shown[0] || null;
  }

  _suggestionName(s) {
    return s.name || listed(s.members.map((m) => this._name(m.entity_id)));
  }

  // the group that already has these members, if there is one
  _existing(s) {
    return (s.existing && (this._data?.groups || []).find((g) => g.id === s.existing)) || null;
  }

  _sections(rows) {
    const bySource = this._filter.by === "source";
    const sections = new Map();
    for (const row of rows) {
      const g = row.group;
      const key = bySource ? SOURCES[g.source]?.label || g.source : this._areaName(g.area_id) || "No area";
      if (!sections.has(key)) sections.set(key, []);
      sections.get(key).push(row);
    }
    const last = bySource ? null : "No area";
    return [...sections.entries()].sort(([a], [b]) => (a === last) - (b === last) || a.localeCompare(b));
  }

  _protocolLabel(protocol) {
    return PROTOCOLS[protocol] || protocol;
  }

  _current() {
    const groups = this._data?.groups || [];
    const found = groups.find((g) => g.id === this._sel);
    if (found) return found;
    if (this._sel && this._sel === this._pending) return null;
    return this._sections(this._filtered())[0]?.[1][0].group || groups[0] || null;
  }

  // The entities a group of this domain can have: the ones in `first`, then native groups, then the rest.
  _pickerEntities(domain, search, first) {
    const q = (search || "").trim().toLowerCase();
    const top = new Set(first);
    const own = this._draft?.ownEntity;
    return Object.values(this._hass?.states || {})
      .filter((s) => s.entity_id.startsWith(`${domain}.`) && s.entity_id !== own)
      .map((s) => {
        const reg = this._hass?.entities?.[s.entity_id];
        const device = reg?.device_id ? this._hass?.devices?.[reg.device_id] : undefined;
        const group = this._groupOf(s.entity_id);
        const native = this._isNative(group);
        return {
          entity_id: s.entity_id,
          name: s.attributes.friendly_name || s.entity_id,
          type: native ? "Native group" : group ? "Group" : this._protocolLabel(this._talks(s.entity_id).protocol),
          area: this._areaName(reg?.area_id || device?.area_id),
          rank: top.has(s.entity_id) ? 0 : native ? 1 : 2,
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
          <div class="cols">
            <section class="left" aria-label="All groups"><div class="filters"></div><div class="list"></div><div class="zha-slot"></div></section>
            <section class="right" aria-label="Selected group"><div class="detail"></div><div class="editor"></div></section>
          </div>
          <div class="footer muted"></div>
        </div>
        <div class="dialog-slot"></div>`;
      root.addEventListener("click", (e) => this._onClick(e));
      root.addEventListener("input", (e) => this._onInput(e));
      root.addEventListener("change", (e) => this._onInput(e));
      this._renderFilters();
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
    const inside = this._open || !!this._draft;
    root.querySelector(".cols").className = `cols${this._narrow ? (inside ? " narrow inside" : " narrow") : ""}`;
    const lead = !this._narrow
      ? ""
      : inside
        ? `<button class="icon-btn" data-action="back" aria-label="Back">${icon(ICONS.back)}</button>`
        : `<button class="icon-btn" data-action="menu" aria-label="Menu">${icon(ICONS.menu)}</button>`;
    this._put(".toolbar", `${lead}<h1 class="title">Groups</h1><button class="tb-btn" data-action="new">${icon(ICONS.plus)}Create group</button>`);
    const matching = this._data ? this._matching() : [];
    const show = this._filter.show;
    const suggested = show === "suggested";
    const single = show === "lights";
    const byRemote = show === "remotes";
    const lights = this._data ? this._lights() : [];
    const remotes = this._data ? this._remotes() : [];
    const seg = (value, label, count) =>
      `<button class="${show === value ? "on" : ""}" data-action="show" data-value="${value}" aria-pressed="${show === value}">${label} ${count}</button>`;
    this._put(
      ".seg-slot",
      seg("", "All", matching.length) +
        seg("faster", "Can be faster", matching.filter(({ facts }) => facts.advice).length) +
        seg("suggested", "Suggested", this._suggestions().filter((s) => !s.dismissed).length) +
        seg("lights", "Lights", lights.length) +
        seg("remotes", "Remotes", remotes.filter((x) => !x.warning).length),
    );
    // a suggestion or a light has no kind, source or section
    for (const key of ["kind", "source", "by"]) root.querySelector(`[data-filter="${key}"]`).hidden = suggested || single || byRemote;
    root.querySelector('[data-filter="domain"]').hidden = byRemote;
    this._put(".list", suggested ? this._suggestedHtml() : single ? this._lightsHtml(lights) : byRemote ? this._remotesHtml(remotes) : this._listHtml(matching));
    this._put(".zha-slot", byRemote && this._data ? this._zhaHtml() : "");
    this._put(".detail", this._draft ? "" : suggested ? this._suggestionHtml() : single ? this._lightHtml(lights) : byRemote ? this._remoteHtml(remotes) : this._detailHtml());
    root.querySelector(".right").classList.toggle("empty", !this._draft && (suggested ? !this._currentSuggestion() : single ? !this._currentLight(lights) : byRemote ? !this._currentRemote(remotes) : !this._current() && !this._pending));
  }

  // Replace a part when it changed, and keep the keyboard focus in it.
  _put(selector, html) {
    const el = this.shadowRoot.querySelector(selector);
    if (!el || el._html === html) return;
    const active = this.shadowRoot.activeElement;
    const key = active && el.contains(active) ? { ...active.dataset } : null;
    el._html = html;
    el.innerHTML = html;
    if (key?.action)
      [...el.querySelectorAll("[data-action]")].find((n) => Object.keys(key).every((k) => n.dataset[k] === key[k]))?.focus({ preventScroll: true });
  }

  _renderFilters() {
    const opt = (v, label) => `<option value="${esc(v)}">${esc(label)}</option>`;
    this.shadowRoot.querySelector(".filters").innerHTML = `
      <input class="search" type="search" placeholder="Search groups, members, and areas" data-filter="search" aria-label="Search groups, members, and areas">
      <div class="seg seg-slot" role="group" aria-label="Show"></div>
      <select data-filter="kind" aria-label="Kind">${opt("", "All kinds")}${Object.entries(KINDS).map(([k, v]) => opt(k, v.label)).join("")}</select>
      <select data-filter="source" aria-label="Source">${opt("", "All sources")}${Object.entries(SOURCES).map(([k, v]) => opt(k, v.label)).join("")}</select>
      <select data-filter="domain" aria-label="Type">${opt("", "Lights and switches")}${opt("light", "Lights")}${opt("switch", "Switches")}</select>
      <select data-filter="by" aria-label="Sort by">${opt("area", "By area")}${opt("source", "By source")}</select>`;
  }

  // What the list shows in place of rows while there is no data, and the sources that failed.
  _notLoaded() {
    if (this._error) return alertBox("error", "Could not load the groups", this._error);
    return this._data ? "" : '<p class="muted" role="status">Loading groups…</p>';
  }

  _errorsHtml() {
    const what = (source) => PARTS[source] || `${SOURCES[source]?.label || source} groups`;
    return (this._data.errors || []).map((e) => alertBox("warning", "", `Could not read the ${what(e.source)}: ${e.error}`)).join("");
  }

  _emptyHtml(title, text) {
    return `<div class="empty-state">${icon(ICONS.bulbs)}<h2>${title}</h2><p>${text}</p></div>`;
  }

  _listHtml(matching = this._matching()) {
    const notLoaded = this._notLoaded();
    if (notLoaded) return notLoaded;
    const errors = this._errorsHtml();
    const empty = (title, text) => errors + this._emptyHtml(title, text);
    if (!(this._data.groups || []).length)
      return empty("No groups yet", "Create a group to switch several lights or switches together. Groups from deCONZ, ZHA, and Zigbee2MQTT show here too.");
    const rows = this._filtered(matching);
    if (!rows.length) return empty("No results found", "No group matches. Try changing the search or the filters.");
    const current = this._narrow ? null : this._current();
    return (
      errors +
      this._sections(rows)
        .map(([title, list]) => `<h2 class="section">${esc(title)}</h2><div class="card">${list.map((r) => this._row(r, r.group === current)).join("")}</div>`)
        .join("")
    );
  }

  _lightsHtml(lights) {
    const notLoaded = this._notLoaded();
    if (notLoaded) return notLoaded;
    if (!lights.length)
      return (
        this._errorsHtml() +
        (this._filter.search.trim() || this._filter.domain
          ? this._emptyHtml("No results found", "No light or switch matches. Try changing the search or the type.")
          : this._emptyHtml("No lights or switches yet", "Add a light or a switch to Home Assistant. Then this page shows what controls it."))
      );
    const current = this._narrow ? null : this._currentLight(lights);
    const areas = new Map();
    for (const l of lights) areas.set(l.area, [...(areas.get(l.area) || []), l]);
    const row = (l) => {
      const selected = l === current;
      return `<div class="row${selected ? " sel" : ""}">
        <button class="row-main" data-action="light" data-id="${esc(l.entity_id)}" aria-pressed="${selected}">
          <span class="name">${esc(l.name)}</span>
          <span class="sub">${esc(this._controlledBy(l.controls.names))}</span>
        </button>${this._toggle(l)}</div>`;
    };
    return (
      this._errorsHtml() +
      [...areas].map(([area, list]) => `<h2 class="section">${esc(area || "No area")}</h2><div class="card">${list.map(row).join("")}</div>`).join("")
    );
  }

  _remotesHtml(remotes) {
    const notLoaded = this._notLoaded();
    if (notLoaded) return notLoaded;
    if (!remotes.length)
      return (
        this._errorsHtml() +
        (this._filter.search.trim()
          ? this._emptyHtml("No results found", "No remote matches. Try changing the search.")
          : this._emptyHtml("No remotes yet", "A remote shows here when Group Manager can read what its buttons do."))
      );
    const current = this._narrow ? null : this._currentRemote(remotes);
    const row = (x) => {
      const selected = x === current;
      const names = [...new Set(x.uses.map((u) => u.control?.name || this._name(u.target)))];
      const shown = names.length > 3 ? [...names.slice(0, 2), `${names.length - 2} more`] : names;
      return `<div class="row${selected ? " sel" : ""}">
        <button class="row-main" data-action="remote" data-id="${esc(x.id)}" aria-pressed="${selected}">
          <span class="name">${esc(x.name)}</span>
          <span class="sub">${esc(names.length ? `Used for ${listed(shown)}` : "No use found")}</span>
        </button></div>`;
    };
    const card = (title, list) => (list.length ? `<h2 class="section">${title}</h2><div class="card">${list.map(row).join("")}</div>` : "");
    return this._errorsHtml() + card("Remotes", remotes.filter((x) => !x.warning)) + card("Old remotes", remotes.filter((x) => x.warning));
  }

  // One remote: each button, and below it what the button does.
  _remoteHtml(remotes) {
    if (!this._data || this._error) return "";
    const x = this._currentRemote(remotes);
    if (!x) return "";
    const row = (u) => {
      if (u.control) {
        const press = PRESSES[u.press];
        const sub = `${press ? `${press}: starts` : "Starts"} this ${u.control.kind === "script" ? "script" : "automation"}`;
        return `<button class="member" data-action="more-info" data-entity="${esc(u.control.entity_id)}">${icon(ICONS[CONTROLS[u.control.kind].icon])}<span class="m-name">${esc(u.control.name)}<span class="sub">${esc(sub)}</span></span></button>`;
      }
      const group = this._groupOf(u.target);
      const open = group ? `show-group" data-id="${esc(group.id)}` : this._state(u.target) ? `light" data-id="${esc(u.target)}` : `more-info" data-entity="${esc(u.target)}`;
      const lines = this._does(u.parts.map((p) => ({ ...p, part: "" })));
      return `<button class="member" data-action="${open}"><span class="m-name">${esc(this._name(u.target))}${this._lines(lines)}</span><span class="m-state sub">${group ? "Group" : esc(capital(DOMAINS[u.target.split(".")[0]]?.one || ""))}</span></button>`;
    };
    return `<div class="d-head"><div class="d-title"><h2>${esc(x.name)}</h2></div></div>
      ${x.warning ? alertBox("warning", "", "This remote is gone, but its settings are still there. You can delete them.") : ""}
      ${[...x.buttons]
        .map(([button, uses]) => `<h3>${esc(button || (x.buttons.size > 1 ? "Other" : "Controls"))}</h3>${uses.length ? `<div class="members">${uses.map(row).join("")}</div>` : '<p class="muted">No use found.</p>'}`)
        .join("")}
      ${x.buttons.size ? "" : '<p class="muted">Group Manager found nothing that this remote controls.</p>'}
      ${x.edit_url ? `<div class="actions"><a class="btn outlined" href="${esc(x.edit_url)}" data-action="navigate">Edit buttons</a></div>` : ""}`;
  }

  // "Controlled by Hall remote, Cooking, and 2 more"
  _controlledBy(names) {
    if (!names.length) return "No remote or automation found";
    const shown = names.length > 3 ? [...names.slice(0, 2), `${names.length - 2} more`] : names;
    return `Controlled by ${listed(shown)}`;
  }

  _lightHtml(lights) {
    if (!this._data || this._error) return "";
    const l = this._currentLight(lights);
    if (!l) return "";
    const { one } = DOMAINS[l.entity_id.split(".")[0]];
    const { direct, through } = l.controls;
    return `<div class="d-head"><div class="d-title"><h2>${esc(l.name)}</h2>
        <div class="muted"><button class="link" data-action="more-info" data-entity="${esc(l.entity_id)}">${esc(l.entity_id)}</button> · ${esc(
          [l.area || "No area", this._protocolLabel(this._talks(l.entity_id).protocol)].join(" · "),
        )}</div></div>${this._toggle(l)}</div>
      ${this._controlsHtml(l.entity_id, one, l.controls)}`;
  }

  // What controls a light or a group: by itself, then through each group it is in.
  _controlsHtml(entityId, what, { direct, through } = this._controlsOf(entityId)) {
    const now = (controls) => controls.filter((c) => !c.warning);
    const rows = (controls, id) => `<div class="members">${controls.map((c) => this._controlRow(c, id)).join("")}</div>`;
    const outer = through.filter((t) => now(t.controls).length);
    const old = [{ id: entityId, controls: direct }, ...through.map((t) => ({ id: t.group.entity_id, controls: t.controls }))]
      .map((t) => ({ ...t, controls: t.controls.filter((c) => c.warning) }))
      .filter((t) => t.controls.length);
    const count = new Set(old.flatMap((t) => t.controls.map((c) => c.id))).size;
    return `<h3>Controlled by</h3>
      ${now(direct).length ? rows(now(direct), entityId) : `<p class="muted">${outer.length ? `Nothing controls only this ${what}.` : `No remote or automation found for this ${what}.`}</p>`}
      ${outer
        .map(
          ({ group, controls }) => `<h3>Together with <button class="link" data-action="show-group" data-id="${esc(group.id)}">${esc(group.name)}</button></h3>
        ${rows(now(controls), group.entity_id)}`,
        )
        .join("")}
      ${
        count
          ? `<div><button class="btn plain" data-action="old-too" aria-expanded="${!!this._oldToo}">${this._oldToo ? "Hide" : "Show"} ${plural(count, "old remote")}</button></div>${
              this._oldToo
                ? `<p class="muted">These remotes are gone, but their settings are still there. You can delete them.</p>${old.map((t) => rows(t.controls, t.id)).join("")}`
                : ""
            }`
          : ""
      }`;
  }

  // One line for each button: "Button 1 · Press: turn on · Hold: brighten"
  _does(parts) {
    const lines = new Map();
    for (const { part, press, does } of parts) {
      const words = does.filter((w) => w !== "off" || !does.includes("on")).map((w) => (w === "on" && does.includes("off") ? "turn on and off" : DOES[w] || w));
      const text = words.join(", ");
      const line = lines.get(part) || [];
      if (text) line.push(PRESSES[press] ? `${PRESSES[press]}: ${text}` : capital(text));
      lines.set(part, line);
    }
    return [...lines].map(([part, line]) => [part, ...line].filter(Boolean).join(" · ")).filter(Boolean);
  }

  _lines(lines) {
    return lines.map((line) => `<span class="sub">${esc(line)}</span>`).join("");
  }

  _controlRow(c, entityId) {
    const startedBy = ({ name, part, press }) => {
      const how = [part, PRESSES[press]?.toLowerCase()].filter(Boolean).join(", ");
      return how ? `${name} (${how})` : name;
    };
    const kind = CONTROLS[c.kind] || { icon: "remote" };
    const day = c.read_at ? new Date(c.read_at).toLocaleDateString(this._hass?.locale?.language || undefined, { dateStyle: "medium" }) : "";
    const sub = [
      kind.label,
      c.triggers.length && `Started by ${listed(c.triggers.map(startedBy))}`,
      !c.certain && "Can also control other lights",
      day && `Read on ${day}`,
    ]
      .filter(Boolean)
      .join(" · ");
    const body = `${icon(ICONS[kind.icon])}<span class="m-name">${esc(c.name)}${this._lines([...this._does(c.does[entityId] || []), sub].filter(Boolean))}</span>`;
    if (c.edit_url) return `<a class="member" href="${esc(c.edit_url)}" data-action="navigate">${body}</a>`;
    if (c.entity_id) return `<button class="member" data-action="more-info" data-entity="${esc(c.entity_id)}">${body}</button>`;
    return `<div class="member">${body}</div>`;
  }

  // ZHA does not know the bindings of its remotes: ask one, while it is awake.
  _zhaHtml() {
    const devices = Object.values(this._hass?.devices || {})
      .filter((d) => (d.identifiers || []).some(([domain]) => domain === "zha"))
      .map((d) => ({ id: d.id, name: d.name_by_user || d.name || d.id }))
      .sort((a, b) => a.name.localeCompare(b.name));
    if (!devices.length) return "";
    const { device, reading, result } = this._zha;
    return `<h2 class="section">ZHA remotes</h2><div class="card zha">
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

  _suggestedHtml() {
    const notLoaded = this._notLoaded();
    if (notLoaded) return notLoaded;
    const all = this._suggestions();
    const open = all.filter((s) => !s.dismissed);
    const dismissed = all.filter((s) => s.dismissed);
    const current = this._narrow ? null : this._currentSuggestion();
    const card = (list) => `<div class="card">${list.map((s) => this._suggestionRow(s, s === current)).join("")}</div>`;
    let main;
    if (open.length) main = `<h2 class="section">Switched together by automations</h2>${card(open)}`;
    else if (this._filter.search.trim() || this._filter.domain)
      main = dismissed.length ? "" : this._emptyHtml("No results found", "No suggestion matches. Try changing the search or the type.");
    else
      main = this._emptyHtml(
        "No suggestions yet",
        "When an automation or script switches two or more lights or switches together, a group for them shows here.",
      );
    const more = dismissed.length
      ? `<button class="btn plain" data-action="dismissed-too" aria-expanded="${this._dismissedToo}">${this._dismissedToo ? "Hide" : "Show"} dismissed (${dismissed.length})</button>${
          this._dismissedToo ? `<h2 class="section">Dismissed</h2>${card(dismissed)}` : ""
        }`
      : "";
    return this._errorsHtml() + main + more;
  }

  _suggestionRow(s, selected) {
    const existing = this._existing(s);
    return `<div class="row${selected ? " sel" : ""}">
      <button class="row-main" data-action="suggestion" data-id="${esc(s.id)}" aria-pressed="${selected}">
        <span class="name">${esc(this._suggestionName(s))}</span>
        <span class="sub">${esc(`${DOMAINS[s.domain].group} · ${plural(s.members.length, "member")} · Used by ${this._usedBy(s)}`)}</span>
        ${existing ? `<span class="tip">${icon(ICONS.info)}${esc(existing.name)} has the same members</span>` : ""}
      </button></div>`;
  }

  // "2 automations", "1 automation and 1 script"
  _usedBy(s) {
    const scripts = s.uses.filter((u) => u.entity_id.startsWith("script.")).length;
    const automations = s.uses.length - scripts;
    return listed([automations && plural(automations, "automation"), scripts && plural(scripts, "script")].filter(Boolean));
  }

  _suggestionHtml() {
    if (!this._data || this._error) return "";
    const s = this._currentSuggestion();
    if (!s) return "";
    const existing = this._existing(s);
    const { many, group } = DOMAINS[s.domain];
    const facts = this._facts(
      s.members.map((m) => m.entity_id),
      s.domain,
    );
    const what = this._usedBy(s);
    const hint = existing
      ? alertBox(
          "info",
          `${existing.name} has the same members`,
          `Use ${existing.name} in ${what} in place of the separate ${many}.`,
          `<button class="btn plain" data-action="show-group" data-id="${esc(existing.id)}">Show ${esc(existing.name)}</button>`,
        )
      : alertBox(
          "info",
          `${what[0].toUpperCase() + what.slice(1)} ${s.uses.length === 1 ? "switches" : "switch"} these ${many} together`,
          `Create a group. Then use it there in place of the separate ${many}. Group Manager does not change your automations and scripts.`,
        );
    const uses = s.uses
      .map((u) =>
        u.edit_url
          ? `<a class="member" href="${esc(u.edit_url)}" data-action="navigate"><span class="m-name">${esc(u.name)}<span class="sub">${esc(u.entity_id)}</span></span></a>`
          : `<button class="member" data-action="more-info" data-entity="${esc(u.entity_id)}"><span class="m-name">${esc(u.name)}<span class="sub">${esc(u.entity_id)}</span></span></button>`,
      )
      .join("");
    return `<div class="d-head"><div class="d-title"><h2>${esc(this._suggestionName(s))}</h2>
        <div class="muted">${esc(["Suggested " + group.toLowerCase(), ...facts.protocols].join(" · "))}</div></div></div>
      ${hint}
      ${existing ? "" : `<div class="kind-box ${facts.kind}"><strong>${esc(facts.label)}</strong><div>${esc(facts.text)}</div></div>`}
      <h3>Used by</h3><div class="members">${uses}</div>
      <h3>${plural(s.members.length, "member")}</h3>
      <div class="members">${s.members.map((m) => this._memberRow(m)).join("")}</div>
      <div class="actions"><button class="btn plain" data-action="dismiss" data-id="${esc(s.id)}">${s.dismissed ? "Restore" : "Dismiss"}</button>${
        existing ? "" : `<button class="btn accent" data-action="create-suggested" data-id="${esc(s.id)}">Create group</button>`
      }</div>`;
  }

  _toggle(g) {
    if (!g.entity_id) return "";
    const st = this._state(g.entity_id);
    const on = st?.state === "on";
    return `<button class="toggle${on ? " on" : ""}" role="switch" data-action="toggle" data-entity="${esc(g.entity_id)}" ${!st || st.state === "unavailable" ? "disabled" : ""} aria-checked="${on}" aria-label="${esc(g.name)}"><span></span></button>`;
  }

  _row({ group: g, facts }, selected) {
    const line = [SOURCES[g.source]?.label || g.source, g.members.length ? facts.protocols.join(" + ") : "no members"].join(" · ");
    return `<div class="row${selected ? " sel" : ""}">
      <button class="row-main" data-action="select" data-id="${esc(g.id)}" aria-pressed="${selected}">
        <span class="name">${esc(g.name)}</span>
        <span class="sub"><span class="kind ${facts.kind}">${esc(facts.label)}</span><span>${esc(line)}</span></span>
        ${facts.advice ? `<span class="tip">${icon(ICONS.info)}${esc(facts.advice.title)}</span>` : ""}
      </button>${this._toggle(g)}</div>`;
  }

  _detailHtml() {
    if (!this._data || this._error) return "";
    const g = this._current();
    if (!g) return this._pending ? '<p class="muted" role="status">Loading the group…</p>' : "";
    const facts = this._factsOf(g);
    const src = SOURCES[g.source] || { label: g.source, where: "" };
    const meta = [src.label, this._areaName(g.area_id) || "No area", ...(facts.protocols.length ? [facts.protocols.join(" + ")] : [])];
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
    return `<div class="d-head"><div class="d-title"><h2>${esc(g.name)}</h2>
        <div class="muted">${g.entity_id ? `<button class="link" data-action="more-info" data-entity="${esc(g.entity_id)}">${esc(g.entity_id)}</button> · ` : ""}${esc(meta.join(" · "))}</div></div>${this._toggle(g)}</div>
      <div class="kind-box ${facts.kind}"><strong>${esc(facts.label)}</strong><div>${esc(facts.text)}</div></div>
      ${a ? alertBox("info", a.title, a.text, swap) : ""}
      ${(g.warnings || []).map((w) => alertBox("warning", "", WARNINGS[w] || w)).join("")}
      <h3>${plural(g.members.length, "member")}</h3>
      <div class="members">${g.members.map((m) => this._memberRow(m)).join("")}</div>
      ${g.entity_id ? this._controlsHtml(g.entity_id, "group") : ""}
      <div class="actions">${actions}</div>`;
  }

  _memberRow(m) {
    const st = this._state(m.entity_id);
    const group = this._groupOf(m.entity_id);
    const names = { on: "On", off: "Off", unavailable: "Unavailable", unknown: "Unknown" };
    const state = st ? this._hass.formatEntityState?.(st) || names[st.state] || st.state : "Unavailable";
    const type = this._isNative(group) ? "Native group" : group ? "Group" : this._protocolLabel(m.protocol);
    // a member opens on this page; one that is not there now, in Home Assistant's dialog
    const open = group ? `show-group" data-id="${esc(group.id)}` : st ? `light" data-id="${esc(m.entity_id)}` : `more-info" data-entity="${esc(m.entity_id)}`;
    return `<button class="member" data-action="${open}">
      <span class="m-name">${esc(this._name(m.entity_id))}</span>
      <span class="m-state">${esc(state)}<span class="sub">${esc(type)}</span></span></button>`;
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
    el.innerHTML = `<h2>${create ? "Create group" : "Edit group"}</h2>
      <label class="field">Name *<input type="text" data-form="name" required value="${esc(d.name)}" aria-describedby="err-name"></label>
      <p class="field-error" id="err-name" role="alert"></p>
      ${create ? '<div class="seg type-slot" role="group" aria-label="Type"></div>' : ""}
      <div class="field-title count-slot"></div>
      <input type="search" data-form="search" placeholder="Search by name or area" aria-label="Search members">
      <div class="picker" role="group" aria-label="Members"></div>
      <p class="field-error" id="err-members" role="alert"></p>
      <div class="facts-slot" aria-live="polite"></div>
      <label class="check"><input type="checkbox" data-form="hide_members" ${d.hide_members ? "checked" : ""}>Hide the members</label>
      <label class="check"><input type="checkbox" data-form="all" ${d.all ? "checked" : ""}>On only when all members are on</label>
      <div class="error-slot"></div>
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
    const facts = this._facts(d.entities, d.domain);
    this._put(
      ".facts-slot",
      `<div class="kind-box ${facts.kind}"><strong>${esc(facts.label)}</strong><div>${esc(
        d.entities.length ? facts.text : "Each member you select gets one command. A native group counts as one member.",
      )}</div></div>${facts.advice ? alertBox("info", facts.advice.title, facts.advice.text) : ""}`,
    );
    root.querySelector("#err-name").textContent = d.errName || "";
    root.querySelector("#err-members").textContent = d.errMembers || "";
    root.querySelector('[data-form="name"]').setAttribute("aria-invalid", String(!!d.errName));
    this._put(".error-slot", d.error ? alertBox("error", "Could not save the group", d.error) : "");
    const save = root.querySelector('[data-action="save"]');
    save.disabled = !!d.saving;
    save.textContent = d.saving ? "Saving…" : d.mode === "create" ? "Create" : "Save";
  }

  // Ask before something that cannot be undone. Cancel has the focus.
  _ask({ title, text, label }, act) {
    const slot = this.shadowRoot.querySelector(".dialog-slot");
    slot.innerHTML = `<dialog role="alertdialog" aria-labelledby="ask-title" aria-describedby="ask-text">
      <h2 id="ask-title">${esc(title)}</h2><p id="ask-text">${esc(text)}</p>
      <div class="actions"><button class="btn plain" value="no" autofocus>Cancel</button><button class="btn danger" value="yes">${esc(label)}</button></div></dialog>`;
    const dialog = slot.querySelector("dialog");
    // not in the close event: browsers send that one only with the next frame
    const finish = (value) => {
      dialog.close();
      slot.innerHTML = "";
      if (value === "yes") act();
    };
    dialog.addEventListener("click", (e) => {
      const value = e.target.closest("button")?.value;
      if (value) finish(value);
    });
    dialog.addEventListener("cancel", (e) => {
      e.preventDefault();
      finish("no");
    });
    dialog.showModal();
  }

  // Home Assistant's own toast
  _toast(message, undo) {
    this.dispatchEvent(
      new CustomEvent("hass-notification", {
        bubbles: true,
        composed: true,
        detail: { message, duration: undo ? 8000 : 4000, ...(undo ? { action: { text: "Undo", action: undo } } : {}) },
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
    if (t.dataset?.filter) {
      this._filter[t.dataset.filter] = t.value;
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
    else if (key === "member") {
      d.entities = t.checked ? [...d.entities, t.value] : d.entities.filter((x) => x !== t.value);
      d.errMembers = "";
    } else d[key] = t.checked;
    this._renderForm();
  }

  async _onClick(e) {
    const target = e.target.closest("[data-action]");
    if (!target) return;
    const group = (this._data?.groups || []).find((g) => g.id === target.dataset.id);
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
        history.pushState(null, "", target.getAttribute("href"));
        window.dispatchEvent(new CustomEvent("location-changed"));
        break;
      case "show":
        this._guard(() => {
          this._filter.show = target.dataset.value;
          this._from = null;
          this._show(this._sel, false);
        });
        break;
      case "suggestion":
        this._guard(() => {
          this._selSuggestion = target.dataset.id;
          this._show(this._sel, true);
        });
        break;
      case "show-group":
        // from a button of a remote, Back goes to the remote
        this._from = this._filter.show === "remotes" ? { show: "remotes", sel: this._sel } : null;
        this._filter.show = "";
        this._show(target.dataset.id, true);
        break;
      case "light":
        this._guard(() => {
          // from the list, Back goes to the list; from a member, to what it is a member of
          this._from = target.classList.contains("member") ? { show: this._filter.show, sel: this._sel } : null;
          this._filter.show = "lights";
          this._selLight = target.dataset.id;
          this._show(this._sel, true);
        });
        break;
      case "remote":
        this._guard(() => {
          this._selRemote = target.dataset.id;
          this._show(this._sel, true);
        });
        break;
      case "old-too":
        this._oldToo = !this._oldToo;
        this._renderLive();
        break;
      case "read-bindings":
        await this._readBindings();
        break;
      case "create-suggested": {
        const s = this._data.suggestions.find((x) => x.id === target.dataset.id);
        if (s) this._edit(null, { domain: s.domain, name: s.name, entities: s.members.map((m) => m.entity_id) });
        break;
      }
      case "dismiss": {
        const s = this._data.suggestions.find((x) => x.id === target.dataset.id);
        if (s) await this._dismiss(s, !s.dismissed);
        break;
      }
      case "dismissed-too":
        this._dismissedToo = !this._dismissedToo;
        this._renderLive();
        break;
      case "select":
        this._guard(() => this._show(target.dataset.id, true));
        break;
      case "back":
        this._guard(() => {
          const from = this._from;
          this._from = null;
          if (from) this._filter.show = from.show;
          this._show(from ? from.sel : this._sel, !!from);
        });
        break;
      case "new":
        this._guard(() => this._edit(null));
        break;
      case "edit":
        if (group) this._edit(group);
        break;
      case "swap":
        if (group) await this._swap(group);
        break;
      case "delete":
        if (group)
          this._ask(
            {
              title: "Delete group?",
              text: `${group.name} will be permanently deleted from Home Assistant. Its members are not deleted.`,
              label: "Delete",
            },
            () => this._delete(group),
          );
        break;
      case "domain":
        if (this._draft && this._draft.domain !== target.dataset.domain) {
          Object.assign(this._draft, { domain: target.dataset.domain, entities: [], order: [] });
          this._renderPicker();
          this._renderForm();
        }
        break;
      case "cancel":
        this._draft = null;
        this._renderEditor();
        this._renderLive();
        break;
      case "save":
        await this._save();
        break;
    }
  }

  _show(id, open) {
    this._sel = id;
    this._open = open;
    this._draft = null;
    this._renderEditor();
    this._renderLive();
    if (this._narrow) window.scrollTo(0, 0);
  }

  _content(d) {
    return JSON.stringify([d.domain, d.name, [...d.entities].sort(), d.hide_members, d.all]);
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
    const entities = group ? group.members.map((m) => m.entity_id) : start.entities || [];
    this._draft = {
      mode: group ? "edit" : "create",
      entryId: group?.entry_id,
      ownEntity: group?.entity_id,
      domain: group?.domain || start.domain || "light",
      name: group?.name || start.name || "",
      entities,
      order: entities, // these stay on top while the form is open
      hide_members: !!group?.options?.hide_members,
      all: !!group?.options?.all,
      search: "",
    };
    this._draft.saved = this._content(this._draft);
    if (group) this._sel = group.id;
    this._renderLive();
    this._renderEditor();
    this.shadowRoot.querySelector('[data-form="name"]')?.focus();
  }

  _saveMessage(d) {
    const base = { name: d.name, entities: d.entities, hide_members: d.hide_members, all: d.all };
    return d.mode === "create"
      ? { type: "group_manager/helper/create", domain: d.domain, ...base }
      : { type: "group_manager/helper/update", entry_id: d.entryId, ...base };
  }

  async _save() {
    const d = this._draft;
    if (!d || d.saving) return;
    d.errName = d.name.trim() ? "" : "Enter a name for the group.";
    d.errMembers = d.entities.length ? "" : "Select at least one member.";
    d.error = null;
    if (d.errName || d.errMembers) {
      this._renderForm();
      this.shadowRoot.querySelector(`[data-form="${d.errName ? "name" : "search"}"]`)?.focus();
      return;
    }
    d.saving = true;
    this._renderForm();
    try {
      const result = await this._hass.connection.sendMessagePromise(this._saveMessage(d));
      if (d.mode === "create" && result?.entry_id) {
        this._sel = `helper:${result.entry_id}`;
        if (!(this._data?.groups || []).some((g) => g.id === this._sel)) this._pending = this._sel;
      }
      this._toast("Successfully saved");
      // the form can be closed, or another one opened, while the save ran
      if (this._draft !== d) return;
      this._draft = null;
      this._open = true;
      this._renderEditor();
      this._renderLive();
    } catch (err) {
      d.saving = false;
      d.error = err?.message || String(err);
      if (this._draft === d) this._renderForm();
    }
  }

  // The members with the suggested native group in place of the ones it has.
  _swapped(group, advice) {
    const gone = new Set(advice.replaced);
    return [advice.ready.entity_id, ...group.members.map((m) => m.entity_id).filter((id) => !gone.has(id))];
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
    const before = group.members.map((m) => m.entity_id);
    await send(this._swapped(group, advice), () =>
      this._toast(`${group.name} now uses ${advice.ready.name}`, () => send(before, () => this._toast("Change undone"))),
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
    if (dismissed) this._show(this._sel, false);
    this._toast(dismissed ? "Suggestion dismissed" : "Suggestion restored", () => send(!dismissed));
  }

  async _delete(group) {
    try {
      await this._hass.connection.sendMessagePromise({ type: "group_manager/helper/delete", entry_id: group.entry_id });
      this._show(null, false);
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
.title { flex: 1; font-size: ${fs("xl")}; font-weight: 400; margin-left: ${sp(1)}; }
.toolbar button { background: none; border: none; border-radius: ${br("pill")}; }
.toolbar button:hover { background: rgba(127, 127, 127, 0.15); }
.toolbar button:focus-visible { outline-color: currentColor; outline-offset: -2px; }
.icon-btn { display: grid; place-items: center; width: 48px; height: 48px; margin-left: calc(-1 * ${sp(2)}); }
.tb-btn { display: inline-flex; align-items: center; gap: ${sp(1)}; height: 40px; padding: 0 ${sp(4)} 0 ${sp(2)}; font-weight: ${MEDIUM}; }
.content { max-width: calc(var(--ha-content-width-wide, 1280px) + 2 * var(--ha-content-gutter, 16px)); margin: 0 auto;
  padding: ${sp(5)} var(--ha-content-gutter, 16px) ${sp(8)}; }
.cols { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1.35fr); gap: ${sp(6)}; align-items: start; }
.cols.narrow { grid-template-columns: minmax(0, 1fr); }
.cols.narrow:not(.inside) .right, .cols.narrow.inside .left { display: none; }
.right { background: var(--gm-card); border: 1px solid var(--ha-card-border-color, var(--gm-line));
  border-radius: var(--ha-card-border-radius, 12px); padding: ${sp(6)}; }
.right.empty { visibility: hidden; }
.cols:not(.narrow) .right { position: sticky; top: calc(var(--header-height, 56px) + ${sp(5)});
  max-height: calc(100vh - var(--header-height, 56px) - ${sp(10)}); overflow: auto; }
.cols.narrow .right { padding: ${sp(4)}; }
.card { background: var(--gm-card); border: 1px solid var(--ha-card-border-color, var(--gm-line));
  border-radius: var(--ha-card-border-radius, 12px); overflow: hidden; }
.filters { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: ${sp(2)}; }
.search, .filters .seg { grid-column: 1 / -1; }
input[type="search"], input[type="text"], select {
  width: 100%; height: ${sp(11)}; padding: 0 ${sp(3)}; font-size: ${fs("l")};
  background: var(--gm-card); border: 1px solid var(--gm-edge); border-radius: ${br("md")}; }
select { font-size: ${fs("m")}; }
input[aria-invalid="true"] { border-color: var(--error-color, #db4437); }
.seg { display: flex; gap: ${sp(1)}; padding: ${sp(1)}; border-radius: ${br("lg")}; background: var(--gm-quiet); }
.seg button { flex: 1; min-height: 40px; border: none; border-radius: ${br("md")}; background: none; }
.seg button.on { background: var(--gm-card); font-weight: ${MEDIUM}; box-shadow: 0 1px 3px rgba(0, 0, 0, 0.25); }
h2.section { margin: ${sp(5)} ${sp(1)} ${sp(2)}; font-size: ${fs("m")}; color: var(--secondary-text-color); }
.row { display: flex; align-items: center; gap: ${sp(4)}; padding-right: ${sp(4)}; }
.row + .row { border-top: 1px solid var(--gm-line); }
.row:hover, .member:hover, .pick:hover { background: color-mix(in srgb, var(--primary-text-color) 4%, transparent); }
.row.sel { background: var(--gm-soft); }
.row-main { flex: 1; min-width: 0; padding: ${sp(3)} 0 ${sp(3)} ${sp(4)}; border: none; background: none; text-align: start; }
.row-main:focus-visible, .member:focus-visible { outline-offset: -2px; }
.name { display: block; font-weight: ${MEDIUM}; overflow-wrap: anywhere; }
.row .sub { display: flex; flex-wrap: wrap; align-items: center; gap: ${sp(1)} ${sp(2)}; margin-top: ${sp(1)}; }
.kind { padding: 2px ${sp(2)}; border-radius: ${br("pill")}; font-weight: ${MEDIUM}; color: var(--primary-text-color); white-space: nowrap; }
.kind-box { padding: ${sp(3)} ${sp(4)}; border-radius: ${br("lg")}; }
.native { background: var(--gm-soft); }
.hybrid { box-shadow: inset 0 0 0 1px var(--primary-color); }
.software { background: var(--gm-quiet); }
.row.sel .native, .row.sel .software { background: var(--gm-card); }
.tip { display: flex; align-items: center; gap: ${sp(1)}; margin-top: ${sp(1)}; font-size: ${fs("s")}; font-weight: ${MEDIUM}; }
.card.zha { display: flex; flex-direction: column; gap: ${sp(3)}; padding: ${sp(4)}; }
.card.zha select { display: block; margin-top: ${sp(2)}; font-weight: 400; }
.tip svg { width: 16px; height: 16px; color: var(--info-color, #039be5); }
.member > svg { color: var(--secondary-text-color); }
.alert { display: flex; gap: ${sp(2)}; padding: ${sp(2)}; border-radius: ${br("sm")}; overflow-wrap: anywhere;
  --gm-type: var(--info-color, #039be5); background: color-mix(in srgb, var(--gm-type) 12%, transparent); }
.alert.warning { --gm-type: var(--warning-color, #ffa600); }
.alert.error { --gm-type: var(--error-color, #db4437); }
.alert > svg { color: var(--gm-type); }
.alert > div { flex: 1; min-width: 0; padding: 2px 0; }
.alert-title { font-weight: ${BOLD}; }
.alert .btn { margin-top: ${sp(3)}; }
.notice-slot .alert, .list .alert { margin-bottom: ${sp(3)}; }
.list > .alert:first-child { margin-top: ${sp(3)}; }
.list > p { padding: ${sp(6)} ${sp(1)}; }
.detail, .editor { display: flex; flex-direction: column; gap: ${sp(3)}; }
.detail:empty, .editor:empty { display: none; }
.detail h2, .editor h2 { font-size: ${fs("2xl")}; overflow-wrap: anywhere; }
.detail h3 { margin-top: ${sp(3)}; font-size: ${fs("m")}; }
.d-head { display: flex; align-items: flex-start; gap: ${sp(4)}; }
.d-title { flex: 1; min-width: 0; }
.d-title .muted { margin-top: ${sp(1)}; overflow-wrap: anywhere; }
.link { padding: 0; border: none; background: none; color: inherit; text-decoration: underline; text-align: start; }
.member { display: flex; align-items: center; gap: ${sp(4)}; width: 100%; min-height: 48px; padding: ${sp(2)} 0;
  border: none; border-bottom: 1px solid var(--gm-line); background: none; text-align: start; }
a.member { color: inherit; text-decoration: none; }
.m-name { flex: 1; min-width: 0; overflow-wrap: anywhere; }
.m-name .sub, .m-state .sub { display: block; }
.m-state { text-align: end; }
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
.field-title .muted { font-weight: 400; }
.field-error { font-size: ${fs("s")}; color: color-mix(in srgb, var(--error-color, #db4437) 80%, var(--primary-text-color)); }
.field-error:empty, .error-slot:empty { display: none; }
.facts-slot { display: flex; flex-direction: column; gap: ${sp(2)}; }
.picker { max-height: 320px; overflow: auto; border: 1px solid var(--gm-line); border-radius: ${br("md")}; }
.picker > p { padding: ${sp(4)}; }
.pick { display: flex; align-items: center; gap: ${sp(4)}; min-height: 48px; padding: ${sp(2)} ${sp(4)}; cursor: pointer; }
.pick + .pick { border-top: 1px solid var(--gm-line); }
.pick:has(input:checked) { background: var(--gm-soft); }
input[type="checkbox"] { flex: none; width: 20px; height: 20px; margin: 0; accent-color: var(--primary-color); }
.check { display: flex; align-items: center; gap: ${sp(3)}; min-height: 40px; cursor: pointer; }
.empty-state { max-width: 500px; margin: 0 auto; padding: ${sp(12)} ${sp(4)}; text-align: center; }
.empty-state svg { width: 64px; height: 64px; color: var(--secondary-text-color); }
.empty-state h2 { margin: ${sp(3)} 0 ${sp(2)}; font-size: ${fs("xl")}; }
.empty-state p { color: var(--secondary-text-color); }
.footer { text-align: center; font-size: ${fs("s")}; margin-top: ${sp(6)}; }
dialog { width: min(var(--ha-dialog-width-sm, 320px), calc(100vw - 32px)); padding: ${sp(6)} ${sp(6)} ${sp(4)}; border: none;
  border-radius: ${br("3xl")}; background: var(--card-background-color, #fff); color: inherit; }
dialog::backdrop { background: rgba(0, 0, 0, 0.5); }
dialog h2 { font-size: ${fs("xl")}; font-weight: ${MEDIUM}; }
dialog p { margin: ${sp(3)} 0 ${sp(4)}; overflow-wrap: anywhere; }
@media (prefers-reduced-motion: reduce) { * { transition: none !important; } }
`;

if (!customElements.get("group-manager-panel")) customElements.define("group-manager-panel", GroupManagerPanel);
