// Group Manager sidebar panel: every light and switch group, its members and
// how it switches them. Plain web component, no build step; the groups come
// from the integration's WebSocket commands (group_manager/*), admins only.
// Live states come from the hass object.

// The version this code was loaded as (panel.py adds ?v=<version>). After an
// update the old code keeps running until the page is reloaded; it says so.
const LOADED_VERSION = (/[?&]v=([^&#]+)/.exec(import.meta.url) || [])[1] || null;
const versionOf = (v) => String(v).replace(/-[0-9a-f]{10}$/, "");

const ICONS = {
  menu: "M3,6H21V8H3V6M3,11H21V13H3V11M3,16H21V18H3V16Z",
  plus: "M19,13H13V19H11V13H5V11H11V5H13V11H19V13Z",
  pencil:
    "M20.71,7.04C21.1,6.65 21.1,6 20.71,5.63L18.37,3.29C18,2.9 17.35,2.9 16.96,3.29L15.12,5.12L18.87,8.87M3,17.25V21H6.75L17.81,9.93L14.06,6.18L3,17.25Z",
  delete: "M19,4H15.5L14.5,3H9.5L8.5,4H5V6H19M6,19A2,2 0 0,0 8,21H16A2,2 0 0,0 18,19V7H6V19Z",
  open: "M14,3V5H17.59L7.76,14.83L9.17,16.24L19,6.41V10H21V3M19,19H5V5H12V3H5C3.89,3 3,3.9 3,5V19A2,2 0 0,0 5,21H19A2,2 0 0,0 21,19V12H19V19Z",
  close:
    "M19,6.41L17.59,5L12,10.59L6.41,5L5,6.41L10.59,12L5,17.59L6.41,19L12,13.41L17.59,19L19,17.59L13.41,12L19,6.41Z",
  bulbs:
    "M12,2A7,7 0 0,0 5,9C5,11.38 6.19,13.47 8,14.74V17A1,1 0 0,0 9,18H15A1,1 0 0,0 16,17V14.74C17.81,13.47 19,11.38 19,9A7,7 0 0,0 12,2M9,21A1,1 0 0,0 10,22H14A1,1 0 0,0 15,21V20H9V21Z",
};

const SOURCES = {
  helper: { label: "HA group", where: "" },
  yaml_group: { label: "YAML group", where: "configuration.yaml" },
  deconz: { label: "deCONZ", where: "deCONZ (Phoscon)" },
  zha: { label: "ZHA", where: "ZHA" },
  z2m: { label: "Zigbee2MQTT", where: "the Zigbee2MQTT frontend" },
  matter_helper: { label: "Matter Binding Helper", where: "Matter Binding Helper" },
};

const PROTOCOLS = { zigbee: "Zigbee", matter: "Matter", group: "Group", unknown: "Unknown", mqtt: "MQTT", esphome: "ESPHome", hue: "Hue" };

const MECHANISMS = {
  native_multicast: {
    label: "At once",
    cls: "ok",
    tip: "A native group: one message on the network, so all members switch at the same moment.",
  },
  per_member: {
    label: "One by one",
    cls: "warn",
    tip: "Home Assistant sends one command to each member. On Zigbee and Thread the members can switch one after another (the popcorn effect).",
  },
};

const WARNINGS = {
  no_entity: "This group has no entity in Home Assistant (for example, it has no members yet).",
};

// the members a Group helper can have: a platform's protocol, for the picker
const PLATFORM_PROTOCOL = { zha: "zigbee", deconz: "zigbee", matter: "matter", group: "group" };

const esc = (s) =>
  String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const icon = (path) => `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="${path}"></path></svg>`;

class GroupManagerPanel extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._data = null; // {groups, errors}
    this._error = null;
    this._unsub = null;
    this._subscribing = false;
    this._filter = { search: "", source: "", domain: "", perMember: false, by: "area" };
    this._dialog = null; // the open edit dialog: {mode, entryId, domain, name, entities, hide_members, all, search, error, saving}
    this._confirm = null; // the group waiting for a delete confirmation
    this._shown = ""; // the list as last rendered, so a state update without changes renders nothing
  }

  set hass(hass) {
    this._hass = hass;
    if (!this._unsub && !this._subscribing) this._subscribe();
    this._renderList();
  }

  set narrow(narrow) {
    this._narrow = narrow;
    this._render();
  }

  set panel(panel) {
    this._panel = panel;
  }

  connectedCallback() {
    if (this._hass && !this._unsub && !this._subscribing) this._subscribe();
    this._render();
  }

  disconnectedCallback() {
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

  _filtered() {
    const f = this._filter;
    const q = f.search.trim().toLowerCase();
    return (this._data?.groups || []).filter((g) => {
      if (f.source && g.source !== f.source) return false;
      if (f.domain && g.domain !== f.domain) return false;
      if (f.perMember && g.mechanism !== "per_member") return false;
      if (!q) return true;
      const hay = [g.name, g.entity_id, this._areaName(g.area_id), ...g.members.flatMap((m) => [m.name, m.entity_id])]
        .join(" ")
        .toLowerCase();
      return hay.includes(q);
    });
  }

  _sections(groups) {
    const by = this._filter.by;
    const sections = new Map();
    for (const g of groups) {
      const key = by === "source" ? SOURCES[g.source]?.label || g.source : this._areaName(g.area_id) || "No area";
      if (!sections.has(key)) sections.set(key, []);
      sections.get(key).push(g);
    }
    const last = by === "source" ? null : "No area";
    return [...sections.entries()].sort(([a], [b]) => (a === last) - (b === last) || a.localeCompare(b));
  }

  _protocolLabel(protocol) {
    return PROTOCOLS[protocol] || protocol;
  }

  _pickerEntities(domain, search, selected) {
    const q = (search || "").trim().toLowerCase();
    const chosen = new Set(selected);
    const own = this._dialog?.ownEntity;
    return Object.values(this._hass?.states || {})
      .filter((s) => s.entity_id.startsWith(`${domain}.`) && s.entity_id !== own)
      .map((s) => {
        const reg = this._hass?.entities?.[s.entity_id];
        const device = reg?.device_id ? this._hass?.devices?.[reg.device_id] : undefined;
        const areaId = reg?.area_id || device?.area_id;
        return {
          entity_id: s.entity_id,
          name: s.attributes.friendly_name || s.entity_id,
          protocol: PLATFORM_PROTOCOL[reg?.platform] || reg?.platform || "unknown",
          area: this._areaName(areaId),
          chosen: chosen.has(s.entity_id),
        };
      })
      .filter((e) => !q || `${e.name} ${e.entity_id} ${e.area}`.toLowerCase().includes(q))
      .sort((a, b) => b.chosen - a.chosen || a.name.localeCompare(b.name));
  }

  // ---- rendering ----

  _render() {
    if (!this.shadowRoot) return;
    if (!this.shadowRoot.querySelector(".content")) {
      this.shadowRoot.innerHTML = `<style>${STYLE}</style>
        <div class="toolbar">
          ${this._narrow ? `<button class="icon-btn" data-action="menu" aria-label="Menu">${icon(ICONS.menu)}</button>` : ""}
          <div class="title">Groups</div>
          <button class="tb-btn" data-action="new">${icon(ICONS.plus)}New group</button>
        </div>
        <div class="content">
          <div class="notice-slot"></div>
          <div class="filters"></div>
          <div class="list"></div>
          <div class="footer muted"></div>
        </div>
        <div class="dialog-slot"></div>`;
      this.shadowRoot.addEventListener("click", (e) => this._onClick(e));
      this.shadowRoot.addEventListener("input", (e) => this._onInput(e));
      this.shadowRoot.addEventListener("change", (e) => this._onInput(e));
    }
    const version = this._panel?.config?.version;
    this.shadowRoot.querySelector(".notice-slot").innerHTML =
      version && LOADED_VERSION && version !== LOADED_VERSION
        ? `<div class="notice">Group Manager was updated to ${esc(versionOf(version))}; this page still runs ${esc(versionOf(LOADED_VERSION))}. <button class="btn primary" data-action="reload">Reload this page</button></div>`
        : "";
    this.shadowRoot.querySelector(".footer").textContent = `Group Manager${version ? ` ${versionOf(version)}` : ""}`;
    this._renderFilters();
    this._shown = "";
    this._renderList();
    this._renderDialog();
  }

  _renderFilters() {
    const el = this.shadowRoot?.querySelector(".filters");
    if (!el || el.dataset.ready) return;
    el.dataset.ready = "1";
    const opt = (v, label) => `<option value="${esc(v)}">${esc(label)}</option>`;
    el.innerHTML = `
      <input class="search" type="search" placeholder="Search groups, members, areas" data-filter="search" aria-label="Search">
      <select data-filter="source" aria-label="Source">${opt("", "All sources")}${Object.entries(SOURCES).map(([k, v]) => opt(k, v.label)).join("")}</select>
      <select data-filter="domain" aria-label="Type">${opt("", "Lights and switches")}${opt("light", "Lights")}${opt("switch", "Switches")}</select>
      <select data-filter="by" aria-label="Group by">${opt("area", "By area")}${opt("source", "By source")}</select>
      <label class="check"><input type="checkbox" data-filter="perMember"> Only one by one</label>`;
  }

  _summary(groups) {
    const all = this._data?.groups || [];
    const atOnce = all.filter((g) => g.mechanism === "native_multicast").length;
    const parts = [`${all.length} group${all.length === 1 ? "" : "s"}`, `${atOnce} at once`, `${all.length - atOnce} one by one`];
    if (groups.length !== all.length) parts.push(`${groups.length} shown`);
    return parts.map(esc).join('<span class="dot">·</span>');
  }

  _renderList() {
    const el = this.shadowRoot?.querySelector(".list");
    if (!el) return;
    let html;
    if (this._error) html = `<div class="card empty"><p class="bad">${esc(this._error)}</p></div>`;
    else if (!this._data) html = `<div class="card empty"><p class="muted">Loading the groups…</p></div>`;
    else html = this._listHtml();
    if (html === this._shown) return;
    this._shown = html;
    el.innerHTML = html;
  }

  _listHtml() {
    const groups = this._filtered();
    const errors = (this._data.errors || [])
      .map((e) => `<div class="notice">Could not read the ${esc(SOURCES[e.source]?.label || e.source)} groups: ${esc(e.error)}</div>`)
      .join("");
    if (!(this._data.groups || []).length)
      return `${errors}<div class="card empty"><div class="big-icon">${icon(ICONS.bulbs)}</div>
        <p>No light or switch groups yet.</p>
        <p class="muted">Group Manager shows Group helpers, YAML groups, deCONZ, ZHA and Zigbee2MQTT groups, and Matter groups from the Matter Binding Helper.</p>
        <p><button class="btn primary" data-action="new">New group</button></p></div>`;
    const sections = this._sections(groups)
      .map(([title, list]) => `<h2 class="section">${esc(title)}</h2><div class="grid">${list.map((g) => this._groupCard(g)).join("")}</div>`)
      .join("");
    return `${errors}<div class="summary">${this._summary(groups)}</div>${sections || '<div class="card empty"><p class="muted">No group matches the filter.</p></div>'}`;
  }

  _groupCard(g) {
    const st = this._state(g.entity_id);
    const on = st?.state === "on";
    const unavailable = !st || st.state === "unavailable";
    const mech = MECHANISMS[g.mechanism] || { label: g.mechanism, cls: "", tip: "" };
    const src = SOURCES[g.source] || { label: g.source, where: "" };
    const protocols = g.protocols || [];
    const mixed = protocols.filter((p) => p !== "group").length > 1;
    const members = g.members.length
      ? g.members.map((m) => this._memberChip(m)).join("")
      : '<span class="muted">No members</span>';
    const warnings = (g.warnings || []).map((w) => `<div class="warn-text small">${esc(WARNINGS[w] || w)}</div>`).join("");
    let actions = "";
    if (g.editable)
      actions = `<button class="btn text icon-text" data-action="edit" data-id="${esc(g.id)}">${icon(ICONS.pencil)}Edit</button>
        <button class="btn text icon-text" data-action="delete" data-id="${esc(g.id)}">${icon(ICONS.delete)}Delete</button>`;
    else if (g.edit_url)
      actions = `<button class="btn text icon-text" data-action="navigate" data-path="${esc(g.edit_url)}">${icon(ICONS.open)}Edit in ${esc(src.where || src.label)}</button>`;
    else if (src.where) actions = `<span class="muted small">Edit in ${esc(src.where)}</span>`;
    const confirm =
      this._confirm === g.id
        ? `<div class="confirm">Delete the group “${esc(g.name)}”? Its members stay.
            <button class="btn" data-action="cancel-delete">Cancel</button>
            <button class="btn danger" data-action="confirm-delete" data-id="${esc(g.id)}">Delete</button></div>`
        : "";
    return `<div class="card group">
      <div class="g-head">
        <div class="g-title">
          <div class="name">${esc(g.name)}</div>
          <div class="sub">${g.entity_id ? `<button class="link" data-action="more-info" data-entity="${esc(g.entity_id)}">${esc(g.entity_id)}</button>` : "no entity"}</div>
        </div>
        ${
          g.entity_id
            ? `<button class="toggle${on ? " on" : ""}" data-action="toggle" data-entity="${esc(g.entity_id)}" ${unavailable ? "disabled" : ""} aria-pressed="${on}" aria-label="Turn ${esc(g.name)} ${on ? "off" : "on"}"><span></span></button>`
            : ""
        }
      </div>
      <div class="badges">
        <span class="badge">${esc(src.label)}</span>
        <span class="badge ${mech.cls}" title="${esc(mech.tip)}">${esc(mech.label)}</span>
        ${protocols.map((p) => `<span class="badge plain">${esc(this._protocolLabel(p))}</span>`).join("")}
        ${mixed ? `<span class="badge warn" title="The members use different protocols; they cannot be one native group.">Mixed</span>` : ""}
      </div>
      <div class="members">${members}</div>
      ${warnings}
      <div class="g-actions">${actions}</div>
      ${confirm}
    </div>`;
  }

  _memberChip(m) {
    const st = this._state(m.entity_id);
    const off = !st || st.state === "unavailable";
    const on = st?.state === "on";
    return `<button class="chip${on ? " on" : ""}${off ? " off" : ""}" data-action="more-info" data-entity="${esc(m.entity_id)}" title="${esc(m.entity_id)}${off ? " (unavailable)" : ""}">
      <span class="dot-state"></span>${esc(st?.attributes?.friendly_name || m.name)}<span class="proto">${esc(this._protocolLabel(m.protocol))}</span></button>`;
  }

  _renderDialog() {
    const slot = this.shadowRoot?.querySelector(".dialog-slot");
    if (!slot) return;
    const d = this._dialog;
    if (!d) {
      slot.innerHTML = "";
      return;
    }
    const keepSearch = slot.querySelector('[data-dlg="search"]');
    const hadFocus = keepSearch && this.shadowRoot.activeElement === keepSearch;
    const picker = this._pickerEntities(d.domain, d.search, d.entities)
      .map(
        (e) => `<label class="pick${e.chosen ? " chosen" : ""}">
          <input type="checkbox" data-dlg="member" value="${esc(e.entity_id)}" ${e.chosen ? "checked" : ""}>
          <span class="pick-name">${esc(e.name)}<span class="sub">${esc(e.entity_id)}${e.area ? ` · ${esc(e.area)}` : ""}</span></span>
          <span class="proto">${esc(this._protocolLabel(e.protocol))}</span></label>`,
      )
      .join("");
    slot.innerHTML = `<div class="backdrop" data-action="dlg-cancel"></div>
      <div class="dialog" role="dialog" aria-modal="true" aria-label="${d.mode === "create" ? "New group" : "Edit group"}">
        <div class="dlg-head"><h2>${d.mode === "create" ? "New group" : "Edit group"}</h2>
          <button class="icon-btn" data-action="dlg-cancel" aria-label="Close">${icon(ICONS.close)}</button></div>
        <label class="field">Name<input type="text" data-dlg="name" value="${esc(d.name)}"></label>
        ${
          d.mode === "create"
            ? `<div class="field">Type
                <div class="seg">
                  <button class="${d.domain === "light" ? "on" : ""}" data-action="dlg-domain" data-domain="light">Light group</button>
                  <button class="${d.domain === "switch" ? "on" : ""}" data-action="dlg-domain" data-domain="switch">Switch group</button>
                </div></div>`
            : ""
        }
        <div class="field">Members <span class="muted">(${d.entities.length} chosen)</span>
          <input type="search" data-dlg="search" placeholder="Search ${d.domain === "light" ? "lights" : "switches"}" value="${esc(d.search)}">
          <div class="picker">${picker || '<p class="muted">Nothing matches.</p>'}</div>
        </div>
        <label class="check"><input type="checkbox" data-dlg="hide_members" ${d.hide_members ? "checked" : ""}> Hide the members</label>
        <label class="check"><input type="checkbox" data-dlg="all" ${d.all ? "checked" : ""}> On only when all members are on</label>
        <p class="muted small">This is a Home Assistant group: it sends one command to each member.</p>
        ${d.error ? `<p class="bad">${esc(d.error)}</p>` : ""}
        <div class="dlg-actions">
          <button class="btn" data-action="dlg-cancel">Cancel</button>
          <button class="btn primary" data-action="dlg-save" ${d.saving ? "disabled" : ""}>${d.saving ? "Saving…" : d.mode === "create" ? "Create" : "Save"}</button>
        </div>
      </div>`;
    if (hadFocus) {
      const input = slot.querySelector('[data-dlg="search"]');
      input.focus();
      input.setSelectionRange(input.value.length, input.value.length);
    }
  }

  // ---- events ----

  _onInput(e) {
    const t = e.target;
    if (t.dataset?.filter) {
      const key = t.dataset.filter;
      this._filter[key] = t.type === "checkbox" ? t.checked : t.value;
      this._renderList();
      return;
    }
    const d = this._dialog;
    if (!d || !t.dataset?.dlg) return;
    const key = t.dataset.dlg;
    if (key === "name") d.name = t.value;
    else if (key === "search") {
      d.search = t.value;
      this._renderDialog();
    } else if (key === "member" && e.type === "change") {
      d.entities = t.checked ? [...d.entities, t.value] : d.entities.filter((x) => x !== t.value);
      this._renderDialog();
    } else if ((key === "hide_members" || key === "all") && e.type === "change") d[key] = t.checked;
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
        history.pushState(null, "", target.dataset.path);
        window.dispatchEvent(new CustomEvent("location-changed"));
        break;
      case "new":
        this._openDialog(null);
        break;
      case "edit":
        if (group) this._openDialog(group);
        break;
      case "delete":
        this._confirm = target.dataset.id;
        this._shown = "";
        this._renderList();
        break;
      case "cancel-delete":
        this._confirm = null;
        this._shown = "";
        this._renderList();
        break;
      case "confirm-delete":
        if (group) await this._delete(group);
        break;
      case "dlg-domain":
        if (this._dialog && this._dialog.domain !== target.dataset.domain) {
          this._dialog.domain = target.dataset.domain;
          this._dialog.entities = [];
          this._renderDialog();
        }
        break;
      case "dlg-cancel":
        this._dialog = null;
        this._renderDialog();
        break;
      case "dlg-save":
        await this._save();
        break;
    }
  }

  _openDialog(group) {
    this._dialog = group
      ? {
          mode: "edit",
          entryId: group.entry_id,
          ownEntity: group.entity_id,
          domain: group.domain,
          name: group.name,
          entities: group.members.map((m) => m.entity_id),
          hide_members: !!group.options?.hide_members,
          all: !!group.options?.all,
          search: "",
          error: null,
          saving: false,
        }
      : { mode: "create", domain: "light", name: "", entities: [], hide_members: false, all: false, search: "", error: null, saving: false };
    this._renderDialog();
    this.shadowRoot.querySelector('[data-dlg="name"]')?.focus();
  }

  _saveMessage(d) {
    const base = { entities: d.entities, hide_members: d.hide_members, all: d.all };
    return d.mode === "create"
      ? { type: "group_manager/helper/create", domain: d.domain, name: d.name, ...base }
      : { type: "group_manager/helper/update", entry_id: d.entryId, name: d.name, ...base };
  }

  async _save() {
    const d = this._dialog;
    if (!d || d.saving) return;
    const problem = !d.name.trim() ? "Give the group a name." : !d.entities.length ? "Choose at least one member." : null;
    if (problem) {
      d.error = problem;
      this._renderDialog();
      return;
    }
    d.saving = true;
    d.error = null;
    this._renderDialog();
    try {
      await this._hass.connection.sendMessagePromise(this._saveMessage(d));
      this._dialog = null;
    } catch (err) {
      d.saving = false;
      d.error = err?.message || String(err);
    }
    this._renderDialog();
  }

  async _delete(group) {
    try {
      await this._hass.connection.sendMessagePromise({ type: "group_manager/helper/delete", entry_id: group.entry_id });
      this._confirm = null;
    } catch (err) {
      this._error = err?.message || String(err);
    }
    this._shown = "";
    this._renderList();
  }
}

const STYLE = `
:host {
  display: block; min-height: 100vh;
  background: var(--primary-background-color); color: var(--primary-text-color);
  font-family: var(--ha-font-family-body, Roboto, sans-serif);
  -webkit-font-smoothing: antialiased;
  --gm-accent-text: color-mix(in srgb, var(--primary-color) 72%, var(--primary-text-color));
  --gm-ok: var(--success-color, #43a047);
  --gm-warn: var(--warning-color, #ffa600);
}
svg { width: 20px; height: 20px; fill: currentColor; flex: none; }
.muted { color: var(--secondary-text-color); }
.small { font-size: 12px; }
.bad { color: var(--error-color, #db4437); }
.warn-text { color: var(--gm-warn); }
.toolbar {
  display: flex; align-items: center; gap: 4px; height: var(--header-height, 56px); padding: 0 8px 0 16px;
  background: var(--app-header-background-color, var(--primary-color));
  color: var(--app-header-text-color, var(--text-primary-color, #fff));
  border-bottom: var(--app-header-border-bottom, none);
  box-sizing: border-box; position: sticky; top: 0; z-index: 2;
}
.toolbar .title { flex: 1; font-size: 20px; margin-left: 8px; }
.icon-btn, .tb-btn { display: inline-flex; align-items: center; justify-content: center; gap: 6px;
  background: none; border: none; color: inherit; cursor: pointer; font: inherit; border-radius: 20px; height: 40px; }
.icon-btn { width: 40px; }
.tb-btn { padding: 0 12px; font-size: 14px; font-weight: 500; }
.icon-btn:hover, .tb-btn:hover { background: rgba(127, 127, 127, 0.15); }
.content { max-width: 1400px; margin: 0 auto; padding: 16px; box-sizing: border-box; }
.filters { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; margin-bottom: 12px; }
.search { flex: 1 1 260px; }
input[type="search"], input[type="text"], select {
  font: inherit; font-size: 14px; color: var(--primary-text-color);
  background: var(--input-fill-color, var(--secondary-background-color, transparent));
  border: 1px solid var(--divider-color); border-radius: 8px; padding: 8px 10px; box-sizing: border-box;
}
.check { display: inline-flex; align-items: center; gap: 6px; font-size: 14px; cursor: pointer; }
.summary { margin: 4px 4px 4px; font-size: 14px; color: var(--secondary-text-color); }
.summary .dot { margin: 0 8px; }
h2.section { font-size: 14px; font-weight: 500; letter-spacing: 0.5px; text-transform: uppercase;
  color: var(--secondary-text-color); margin: 20px 4px 8px; }
.grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(340px, 1fr)); gap: 12px; }
.card { background: var(--ha-card-background, var(--card-background-color, #fff));
  border-radius: var(--ha-card-border-radius, 12px);
  border: 1px solid var(--ha-card-border-color, var(--divider-color, #e0e0e0)); overflow: hidden; }
.empty { padding: 32px 24px; text-align: center; }
.big-icon svg { width: 48px; height: 48px; color: var(--secondary-text-color); }
.group { padding: 14px 16px 10px; display: flex; flex-direction: column; gap: 10px; }
.g-head { display: flex; align-items: flex-start; gap: 12px; }
.g-title { flex: 1; min-width: 0; }
.name { font-size: 16px; font-weight: 500; }
.sub { font-size: 12px; color: var(--secondary-text-color); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.link { background: none; border: none; padding: 0; font: inherit; color: inherit; cursor: pointer; }
.link:hover { color: var(--primary-color); text-decoration: underline; }
.badges { display: flex; flex-wrap: wrap; gap: 6px; }
.badge { font-size: 12px; font-weight: 500; padding: 2px 8px; border-radius: 10px;
  background: color-mix(in srgb, var(--primary-color) 14%, transparent); color: var(--gm-accent-text); }
.badge.plain { background: var(--secondary-background-color, rgba(127,127,127,.12)); color: var(--secondary-text-color); }
.badge.ok { background: color-mix(in srgb, var(--gm-ok) 18%, transparent); color: color-mix(in srgb, var(--gm-ok) 75%, var(--primary-text-color)); cursor: help; }
.badge.warn { background: color-mix(in srgb, var(--gm-warn) 20%, transparent); color: color-mix(in srgb, var(--gm-warn) 60%, var(--primary-text-color)); cursor: help; }
.members { display: flex; flex-wrap: wrap; gap: 6px; }
.chip { display: inline-flex; align-items: center; gap: 6px; font: inherit; font-size: 13px; cursor: pointer;
  border: 1px solid var(--divider-color); border-radius: 16px; padding: 4px 10px; background: none; color: inherit; }
.chip:hover { border-color: var(--primary-color); }
.chip .dot-state { width: 8px; height: 8px; border-radius: 50%; background: var(--disabled-text-color, #bdbdbd); }
.chip.on .dot-state { background: var(--state-light-on-color, #ffc107); }
.chip.off { opacity: 0.55; text-decoration: line-through; }
.proto { font-size: 11px; color: var(--secondary-text-color); }
.g-actions { display: flex; flex-wrap: wrap; gap: 4px; justify-content: flex-end; min-height: 8px; }
.btn { font: inherit; font-size: 14px; font-weight: 500; cursor: pointer; border-radius: 18px; padding: 6px 14px;
  background: none; color: var(--primary-color); border: 1px solid var(--divider-color); }
.btn:hover { background: rgba(127, 127, 127, 0.1); }
.btn.primary { background: var(--primary-color); color: var(--text-primary-color, #fff); border-color: var(--primary-color); }
.btn.danger { background: var(--error-color, #db4437); color: #fff; border-color: var(--error-color, #db4437); }
.btn.text { border-color: transparent; color: var(--gm-accent-text); }
.btn.icon-text { display: inline-flex; align-items: center; gap: 6px; }
.btn:disabled { opacity: 0.5; cursor: default; }
.toggle { flex: none; width: 44px; height: 24px; border-radius: 12px; border: none; cursor: pointer; padding: 0; position: relative;
  background: var(--switch-unchecked-track-color, rgba(127,127,127,.4)); }
.toggle span { position: absolute; top: 3px; left: 3px; width: 18px; height: 18px; border-radius: 50%; background: #fff; transition: left .15s; }
.toggle.on { background: var(--switch-checked-track-color, var(--primary-color)); }
.toggle.on span { left: 23px; }
.toggle:disabled { opacity: 0.4; cursor: default; }
.confirm { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; font-size: 14px; padding-top: 8px; border-top: 1px solid var(--divider-color); }
.notice { padding: 10px 14px; margin-bottom: 12px; border-radius: 10px; font-size: 14px;
  background: color-mix(in srgb, var(--gm-warn) 16%, transparent); }
.footer { text-align: center; font-size: 12px; margin: 24px 0 8px; }
.backdrop { position: fixed; inset: 0; background: rgba(0,0,0,.45); z-index: 10; }
.dialog { position: fixed; z-index: 11; top: 50%; left: 50%; transform: translate(-50%, -50%);
  width: min(560px, calc(100vw - 24px)); max-height: calc(100vh - 32px); overflow: auto; box-sizing: border-box;
  background: var(--card-background-color, #fff); border-radius: 16px; padding: 16px 20px; display: flex; flex-direction: column; gap: 12px; }
.dlg-head { display: flex; align-items: center; justify-content: space-between; }
.dlg-head h2 { margin: 0; font-size: 20px; font-weight: 400; }
.field { display: flex; flex-direction: column; gap: 6px; font-size: 14px; }
.seg { display: flex; gap: 6px; }
.seg button { font: inherit; font-size: 14px; flex: 1; padding: 8px; border-radius: 8px; cursor: pointer;
  border: 1px solid var(--divider-color); background: none; color: inherit; }
.seg button.on { border-color: var(--primary-color); background: color-mix(in srgb, var(--primary-color) 14%, transparent); }
.picker { max-height: 280px; overflow: auto; border: 1px solid var(--divider-color); border-radius: 8px; }
.pick { display: flex; align-items: center; gap: 10px; padding: 8px 10px; cursor: pointer; border-bottom: 1px solid var(--divider-color); }
.pick:last-child { border-bottom: none; }
.pick.chosen { background: color-mix(in srgb, var(--primary-color) 8%, transparent); }
.pick-name { flex: 1; min-width: 0; display: flex; flex-direction: column; }
.dlg-actions { display: flex; justify-content: flex-end; gap: 8px; }
`;

if (!customElements.get("group-manager-panel")) customElements.define("group-manager-panel", GroupManagerPanel);
