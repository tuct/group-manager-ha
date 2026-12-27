// The panel's logic without a browser: filters, sections, badges, the member picker, save messages.
import assert from "node:assert/strict";
import { test } from "node:test";

let Panel;
globalThis.HTMLElement = class {};
globalThis.customElements = { get: () => null, define: (_name, value) => { Panel = value; } };
await import("../custom_components/group_manager/frontend/group-manager-panel.js");

const HELPER = {
  id: "helper:e1",
  source: "helper",
  name: "Living room",
  domain: "light",
  mechanism: "per_member",
  entity_id: "light.living_room",
  area_id: "living",
  editable: true,
  edit_url: null,
  entry_id: "e1",
  options: { hide_members: true, all: false },
  members: [
    { entity_id: "light.sofa", name: "Sofa", protocol: "zigbee", integration: "zha", area_id: "living", device_id: null },
    { entity_id: "light.desk", name: "Desk", protocol: "matter", integration: "matter", area_id: "office", device_id: null },
  ],
  warnings: [],
  protocols: ["matter", "zigbee"],
};
const ZHA = {
  ...HELPER,
  id: "zha:2:light",
  source: "zha",
  name: "Kitchen",
  mechanism: "native_multicast",
  entity_id: "light.kitchen",
  area_id: null,
  editable: false,
  edit_url: "/config/zha/group/2",
  entry_id: null,
  options: {},
  members: [{ entity_id: "light.spot", name: "Spot", protocol: "zigbee", integration: "zha", area_id: null, device_id: null }],
  protocols: ["zigbee"],
};
const SWITCHES = { ...HELPER, id: "helper:e2", name: "Plugs", domain: "switch", entity_id: "switch.plugs", area_id: null, members: [], protocols: [] };

function panel(groups = [HELPER, ZHA, SWITCHES], states = {}) {
  const p = Object.create(Panel.prototype);
  p._data = { groups, errors: [] };
  p._filter = { search: "", source: "", domain: "", perMember: false, by: "area" };
  p._confirm = null;
  p._dialog = null;
  p._hass = {
    areas: { living: { name: "Living room" }, office: { name: "Office" } },
    entities: {
      "light.sofa": { platform: "zha", area_id: "living" },
      "light.desk": { platform: "matter", device_id: "d1" },
      "light.living_room": { platform: "group" },
    },
    devices: { d1: { area_id: "office" } },
    states: {},
  };
  for (const [id, [state, attributes = {}]] of Object.entries(states))
    p._hass.states[id] = { entity_id: id, state, attributes };
  return p;
}

test("filters: source, type, one by one, search in members and areas", () => {
  const p = panel();
  assert.equal(p._filtered().length, 3);
  p._filter.source = "zha";
  assert.deepEqual(p._filtered().map((g) => g.name), ["Kitchen"]);
  p._filter = { ...p._filter, source: "", domain: "switch" };
  assert.deepEqual(p._filtered().map((g) => g.name), ["Plugs"]);
  p._filter = { ...p._filter, domain: "", perMember: true };
  assert.deepEqual(p._filtered().map((g) => g.name), ["Living room", "Plugs"]);
  p._filter = { ...p._filter, perMember: false, search: "desk" };
  assert.deepEqual(p._filtered().map((g) => g.name), ["Living room"]);
  p._filter.search = "living";
  assert.deepEqual(p._filtered().map((g) => g.name), ["Living room"]);
});

test("sections: by area with 'No area' last, or by source", () => {
  const p = panel();
  assert.deepEqual(p._sections(p._filtered()).map(([t, l]) => [t, l.length]), [["Living room", 1], ["No area", 2]]);
  p._filter.by = "source";
  assert.deepEqual(p._sections(p._filtered()).map(([t]) => t), ["HA group", "ZHA"]);
});

test("a helper card: badges, members with protocol, edit and delete", () => {
  const html = panel([HELPER], { "light.living_room": ["on"], "light.sofa": ["on"], "light.desk": ["unavailable"] })._groupCard(HELPER);
  assert.match(html, /HA group/);
  assert.match(html, /One by one/);
  assert.match(html, /popcorn effect/);
  assert.match(html, />Mixed</);
  assert.match(html, /class="toggle on"/);
  assert.match(html, /chip on[^>]*data-entity="light\.sofa"/);
  assert.match(html, /chip off[^>]*data-entity="light\.desk"/);
  assert.match(html, /data-action="edit"/);
  assert.match(html, /data-action="delete"/);
});

test("a native card: at once, read-only, a link to where it is edited", () => {
  const html = panel([ZHA], { "light.kitchen": ["off"] })._groupCard(ZHA);
  assert.match(html, /At once/);
  assert.doesNotMatch(html, /Mixed/);
  assert.doesNotMatch(html, /data-action="edit"/);
  assert.match(html, /data-path="\/config\/zha\/group\/2"[^>]*>.*Edit in ZHA/s);
});

test("a group without entity: no toggle, the warning", () => {
  const g = { ...ZHA, entity_id: null, warnings: ["no_entity"] };
  const html = panel([g])._groupCard(g);
  assert.doesNotMatch(html, /class="toggle/);
  assert.match(html, /no entity in Home Assistant/);
});

test("the picker: only the group's domain, not the group itself, chosen first, protocol and area", () => {
  const p = panel([HELPER], {
    "light.sofa": ["on", { friendly_name: "Sofa" }],
    "light.desk": ["off", { friendly_name: "Desk" }],
    "light.living_room": ["on", { friendly_name: "Living room" }],
    "switch.plug": ["off", { friendly_name: "Plug" }],
  });
  p._dialog = { ownEntity: "light.living_room" };
  const list = p._pickerEntities("light", "", ["light.sofa"]);
  assert.deepEqual(list.map((e) => [e.entity_id, e.chosen, e.protocol, e.area]), [
    ["light.sofa", true, "zigbee", "Living room"],
    ["light.desk", false, "matter", "Office"],
  ]);
  assert.deepEqual(p._pickerEntities("light", "office", []).map((e) => e.entity_id), ["light.desk"]);
  assert.deepEqual(p._pickerEntities("switch", "", []).map((e) => e.entity_id), ["switch.plug"]);
});

test("save messages: create and update", () => {
  const p = panel();
  const base = { name: "Hall", entities: ["light.sofa"], hide_members: false, all: true };
  assert.deepEqual(p._saveMessage({ ...base, mode: "create", domain: "light" }), {
    type: "group_manager/helper/create", domain: "light", name: "Hall", entities: ["light.sofa"], hide_members: false, all: true,
  });
  assert.deepEqual(p._saveMessage({ ...base, mode: "edit", entryId: "e1" }), {
    type: "group_manager/helper/update", entry_id: "e1", name: "Hall", entities: ["light.sofa"], hide_members: false, all: true,
  });
});

test("names are escaped", () => {
  const g = { ...ZHA, name: "<b>x</b>" };
  assert.match(panel([g])._groupCard(g), /&lt;b&gt;x&lt;\/b&gt;/);
});
