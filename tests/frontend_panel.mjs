// The panel's logic without a browser: commands, advice, the start page and its lines, the pages of one item, the form.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

let Panel;
globalThis.HTMLElement = class {};
globalThis.customElements = { get: () => null, define: (_name, value) => { Panel = value; } };
const { groupId, learn, leftHidden, linePaths, nearOrder, settingWords } = await import("../custom_components/group_manager/frontend/group-manager-panel.js");

// what the backend sends; test_integrations.py checks that this file is the same
learn(JSON.parse(readFileSync(new URL("integrations.json", import.meta.url), "utf8")));

const PLATFORMS = {
  "light.a": "deconz", "light.b": "deconz", "light.c": "deconz", "light.sofa": "zha", "light.floor": "zha",
  "light.desk": "matter", "light.shelf": "matter", "light.z1": "mqtt", "light.z2": "mqtt", "light.y1": "mqtt", "light.plain": "mqtt",
  "switch.p1": "deconz", "switch.p2": "deconz", "switch.q1": "zha", "switch.q2": "zha",
};
const z2m = (via) => ({ identifiers: [["mqtt", "zigbee2mqtt_0x1"]], via_device_id: via });
const DEVICES = {
  "light.desk": { area_id: "office" }, "light.z1": z2m("bridge1"), "light.z2": z2m("bridge1"), "light.y1": z2m("bridge2"),
  "light.plain": { identifiers: [["mqtt", "other"]] },
};
const member = (entity_id) => ({ entity_id, name: entity_id.split(".")[1], protocol: "x", integration: null, area_id: null, device_id: null });
const helper = (name, ids, extra = {}) => ({
  id: `helper:${name}`, source: "helper", name, domain: "light", mechanism: "per_member", entity_id: `light.${name.toLowerCase()}`,
  area_id: null, editable: true, edit_url: null, entry_id: name, options: { hide_members: true, all: false },
  members: ids.map(member), warnings: [], ...extra,
});
const native = (name, ids, extra = {}) =>
  helper(name, ids, { id: `deconz:${name}`, source: "deconz", mechanism: "native_multicast", editable: false, edit_url: "/config/x", entry_id: null, options: {}, ...extra });

const COUNTER = native("Counter", ["light.a", "light.b", "light.c"]);
const KITCHEN = helper("Kitchen", ["light.a", "light.b", "light.c", "light.desk"], { area_id: "kitchen" });
const LIVING = helper("Living", ["light.sofa", "light.floor", "light.desk"]);
const MATTER = helper("Matter", ["light.desk", "light.shelf"]);
const PLUGS = helper("Plugs", ["switch.p1", "switch.p2"], { domain: "switch", entity_id: "switch.plugs" });

function panel(groups = [COUNTER, KITCHEN, LIVING, MATTER, PLUGS], states = {}) {
  const p = Object.create(Panel.prototype);
  p._data = { groups, suggestions: [], controls: [], networks: {}, errors: [] };
  Object.assign(p, { _search: "", _othersToo: [], _oldToo: false, _dismissedToo: false, _viewed: "all", _hiddenLeft: [], _listScroll: 0, _draft: null, _sel: null, _page: null, _entry: null, _form: null });
  p._zha = { device: "", reading: false, result: null };
  p._dismissedToo = false;
  p._pending = null;
  p._hass = {
    areas: { kitchen: { name: "Kitchen" }, office: { name: "Office" } },
    entities: Object.fromEntries(Object.entries(PLATFORMS).map(([id, platform]) => [id, { platform, device_id: id }])),
    devices: DEVICES,
    states: {},
  };
  for (const [id, [state, attributes = {}]] of Object.entries(states)) p._hass.states[id] = { entity_id: id, state, attributes };
  return p;
}
const names = (nodes) => nodes.map((n) => n.name);
// the start page without a page: the panel does not draw, but it still moves
function moving(p) {
  p._renderLive = p._renderEditor = () => {};
  Object.defineProperty(p, "shadowRoot", { value: { querySelector: () => null } });
  globalThis.window = { scrollY: 120, scrollTo: (_x, y) => (p.scrolled = y) };
  // the history of a browser, but at once
  const entries = [null];
  let at = 0;
  globalThis.history = {
    get state() { return entries[at]; },
    get length() { return entries.length; },
    replaceState: (state) => (entries[at] = structuredClone(state)),
    pushState: (state) => entries.splice(++at, Infinity, structuredClone(state)),
    go: (n) => {
      if (!entries[at + n]) return;
      at += n;
      p._popped(entries[at].groupManager);
    },
  };
  p._enter();
  return p;
}

test("kinds: a native group is one command, a software group one per member", () => {
  const p = panel();
  assert.equal(p._factsOf(COUNTER).label, "Native · 1 command");
  assert.equal(p._factsOf(KITCHEN).label, "Software · 4 commands");
  assert.deepEqual(p._factsOf(KITCHEN).protocols, ["Matter", "Zigbee"]);
});

test("a group with a native group in it is hybrid, also through another group", () => {
  const hybrid = helper("Mix", ["light.counter", "light.desk"]);
  const outer = helper("Outer", ["light.mix", "light.shelf"]);
  const p = panel([COUNTER, hybrid, outer]);
  assert.equal(p._factsOf(hybrid).label, "Hybrid · 2 commands");
  assert.deepEqual(p._factsOf(hybrid).protocols, ["Matter", "Zigbee"]);
  assert.equal(p._factsOf(outer).label, "Hybrid · 3 commands");
});

test("groups that contain each other do not hang", () => {
  const p = panel([helper("One", ["light.two", "light.a"]), helper("Two", ["light.one", "light.b"])]);
  assert.equal(p._facts(["light.one"], "light").commands, 2);
});

test("advice: an existing native group in place of its members, and the swap", () => {
  const p = panel();
  const { advice } = p._factsOf(KITCHEN);
  assert.equal(advice.ready, COUNTER);
  assert.equal(advice.title, "Can be hybrid: 2 commands");
  assert.match(advice.text, /Counter already contains a, b, and c\./);
  assert.deepEqual(p._swapped(KITCHEN, advice), ["light.counter", "light.desk"]);
  const html = p._detailHtml(KITCHEN.id);
  assert.match(html, /data-action="swap"[^>]*>Use Counter</);
});

test("advice: the same members as a native group: use that one, no swap", () => {
  const same = helper("Same", ["light.a", "light.b", "light.c"]);
  const p = panel([COUNTER, same]);
  assert.equal(p._factsOf(same).advice.title, "Can be native: 1 command");
  assert.doesNotMatch(p._detailHtml(same.id), /data-action="swap"/);
});

test("advice: a native group that controls more than its members is not suggested", () => {
  const more = { ...COUNTER, warnings: ["other_members"] };
  const p = panel([more, KITCHEN]);
  assert.equal(p._factsOf(KITCHEN).advice.ready, null);
  const bigger = native("Counter", ["light.a", "light.b", "light.z1"]);
  assert.equal(panel([bigger, KITCHEN])._factsOf(KITCHEN).advice.ready, null);
});

test("advice: a new native group, only for members on one Zigbee network", () => {
  const p = panel();
  const { advice } = p._factsOf(LIVING);
  assert.equal(advice.title, "Can be hybrid: 2 commands");
  assert.equal(advice.text, "Create a native group in ZHA with sofa and floor. Then use it here in place of these members.");
  assert.equal(p._facts(["light.sofa", "light.a"], "light").advice, null);
  assert.equal(p._facts(["light.z1", "light.y1"], "light").advice, null);
  assert.match(p._facts(["light.z1", "light.z2"], "light").advice.text, /in Zigbee2MQTT with/);
  assert.equal(p._talks("light.plain").network, null);
});

test("no advice, with the reason: Matter lights, and switches on deCONZ but not on ZHA", () => {
  const p = panel();
  assert.equal(p._factsOf(MATTER).advice, null);
  assert.match(p._factsOf(MATTER).text, /no native Matter groups yet/);
  assert.equal(p._factsOf(PLUGS).advice, null);
  assert.match(p._factsOf(PLUGS).text, /deCONZ has no native groups for switches/);
  assert.equal(p._facts(["switch.q1", "switch.q2"], "switch").advice.title, "Can be native: 1 command");
});

test("the start page: search in names, areas, kinds, sources, connections, and hints", () => {
  const p = panel();
  const found = (search) => {
    p._search = search;
    return names(p._shown(p._map(), "group"));
  };
  assert.deepEqual(found(""), ["Kitchen", "Counter", "Living", "Matter", "Plugs"]); // by area, "No area" last
  assert.deepEqual(found("decONZ"), ["Counter"]);
  assert.deepEqual(found("native"), ["Counter"]);
  assert.deepEqual(found("can be faster"), ["Kitchen", "Living"]);
  assert.deepEqual(found("matter"), ["Kitchen", "Living", "Matter"]);
  assert.deepEqual(found("nothing like this"), []);
  assert.match(p._colsHtml(p._map()), /No results found/);
});
test("a card: what it is, kind, counts, hint, connection; no toggle", () => {
  const p = panel(undefined, { "light.a": ["on"], "light.desk": ["unavailable"], "switch.p1": ["on"] });
  p._data.networks = { "light.desk": "thread" };
  p._data.controls = [control("Cook", ["light.kitchen"])];
  const html = p._colsHtml(p._map());
  assert.match(html, /data-key="helper:Kitchen">[\s\S]*?class="types many" role="group" aria-label="Group"[\s\S]*?title="Matter over Thread"[\s\S]*?title="Zigbee"[\s\S]*?>Software<\/span><span>4 lights · 1 control<[\s\S]*?Can be faster/);
  assert.match(html, /data-key="light.desk">[\s\S]*?<span>Unavailable</);
  assert.doesNotMatch(html, /Cook<\/span><span class="sub">|No groups|1 group · /); // the lines show what is connected
  assert.match(html, /data-key="switch.p1">[\s\S]*?class="kinds"><span class="what" role="img" aria-label="Switch"[\s\S]*?<\/span><span class="conns">[\s\S]*?class="name" title="p1">p1<\/span><\/span><\/span><\/button>/);
  assert.match(html, /<span>2 switches<\/span><\/span><span class="tip unused">[\s\S]*?No remote or automation</);
  assert.doesNotMatch(html, /role="switch"/);
  assert.match(p._toggle(LIVING), /disabled/);
  assert.equal(p._toggle({ ...COUNTER, entity_id: null }), "");
});

test("connections: Matter with its network, other integrations with their own name", () => {
  const p = panel();
  p._data.networks = { "light.desk": "wifi" };
  assert.deepEqual(["light.desk", "light.shelf", "light.z1", "light.a"].map((id) => p._connectionOf(p._connection(id)).label), ["Matter over Wi-Fi", "Matter", "Zigbee", "Zigbee"]);
  p._hass.localize = (key) => (key === "component.shelly.title" ? "Shelly" : "");
  assert.deepEqual(["shelly", "xyz"].map((c) => p._connectionOf(c)), [{ label: "Shelly", shape: "puzzle" }, { label: "xyz", shape: "puzzle" }]);
  assert.deepEqual(["matter_thread", "matter_wifi", "matter"].map((c) => p._connectionOf(c).shape), ["thread", "matter", "matter"]);
});
test("the detail: members with state and protocol; edit and delete only for helpers", () => {
  const p = panel(undefined, { "light.a": ["on", { friendly_name: "Left" }], "light.b": ["off"] });
  let html = p._detailHtml(KITCHEN.id);
  assert.match(html, /data-kind="light" data-id="light\.a"><span class="m-name"><span class="which"><span class="sub">Light<\/span> › <span class="name">Left</);
  assert.match(html, />On</);
  assert.match(html, />Unavailable</);
  assert.match(html, /data-action="edit"/);
  assert.match(html, /data-action="delete"/);
  html = p._detailHtml(COUNTER.id);
  assert.doesNotMatch(html, /data-action="(edit|delete)"/);
  assert.match(html, /href="\/config\/x" data-action="navigate">Edit in deCONZ \(Phoscon\)</);
});

test("warnings of a native group", () => {
  const g = native("Garage", [], { entity_id: null, warnings: ["no_entity"] });
  assert.match(panel([g])._detailHtml(g.id), /no entity in Home Assistant/);
});

test("no groups, no data, and an item that is gone have their own text", () => {
  const p = panel([]);
  assert.match(p._colsHtml(p._map()), /No groups yet[\s\S]*No lights or switches yet/);
  assert.match(p._detailHtml("helper:gone"), /not in Home Assistant any more/);
  p._pending = "helper:gone";
  assert.match(p._detailHtml("helper:gone"), /Loading the group/);
});
test("the picker: the group's domain, not the group itself, its members first, then native groups; a light group also has switches", () => {
  const p = panel(undefined, {
    "light.sofa": ["on", { friendly_name: "Sofa" }],
    "light.desk": ["off", { friendly_name: "Desk" }],
    "light.counter": ["on", { friendly_name: "Counter" }],
    "light.living": ["on", { friendly_name: "Living" }],
    "switch.p1": ["off"],
  });
  p._draft = { ownEntity: "light.living" };
  assert.deepEqual(p._pickerEntities("light", "", ["light.sofa"]).map((e) => [e.entity_id, e.type, e.area]), [
    ["light.sofa", "Zigbee", ""],
    ["light.counter", "Native group", ""],
    ["light.desk", "Matter", "Office"],
    ["switch.p1", "Switch · Zigbee", ""],
  ]);
  assert.deepEqual(p._pickerEntities("light", "office", []).map((e) => e.entity_id), ["light.desk"]);
  assert.deepEqual(p._pickerEntities("switch", "", []).map((e) => e.entity_id), ["switch.p1"]);
  // not a setting of a device, a switch group, or a switch that is a light already
  p._hass.states["switch.plugs"] = { entity_id: "switch.plugs", state: "on", attributes: {} };
  p._hass.states["switch.q1"] = { entity_id: "switch.q1", state: "on", attributes: {} };
  p._hass.entities["switch.q1"].entity_category = "config";
  p._data = { ...p._data, show_as: { switches: [], lights: [{ switch: "switch.p1", entity_id: "light.p1", record: null }] } };
  assert.deepEqual(p._pickerEntities("light", "", []).filter((e) => e.entity_id.startsWith("switch.")), []);
});

test("Zigbee2MQTT lights count as Zigbee in the picker, other MQTT lights do not", () => {
  const p = panel([], { "light.z1": ["on"], "light.plain": ["on"] });
  assert.deepEqual(p._pickerEntities("light", "", []).map((e) => e.type), ["MQTT", "Zigbee"]);
});

test("save messages: create and update", () => {
  const p = panel();
  const base = { name: "Hall", entities: ["light.sofa"], hide_members: false, all: true };
  assert.deepEqual(p._saveMessage({ ...base, mode: "create", domain: "light" }), { type: "group_manager/helper/create", domain: "light", ...base });
  assert.deepEqual(p._saveMessage({ ...base, mode: "edit", entryId: "e1" }), { type: "group_manager/helper/update", entry_id: "e1", ...base });
});

test("a new group gets the area of most of its lights, else of what controls them", async () => {
  const p = panel([COUNTER], { "light.a": ON, "light.floor": ON, "light.desk": ON });
  p._hass.areas = { kitchen: { name: "Kitchen" }, office: { name: "Office" } };
  const at = (areas) => {
    for (const [id, area_id] of Object.entries(areas)) p._hass.entities[id] = { ...p._hass.entities[id], area_id };
  };
  at({ "light.floor": "office", "light.desk": "office", "light.sofa": "kitchen" });
  assert.equal(p._newArea(["light.floor", "light.desk", "light.sofa"]), "office");
  assert.equal(p._newArea(["light.desk", "light.sofa"]), ""); // not clear
  p._data.controls = [{ ...control("Evening", ["light.desk", "light.sofa"]) }];
  at({ "automation.evening": "kitchen" });
  assert.equal(p._newArea(["light.desk", "light.sofa"]), "kitchen");
  // a native group without an area is where its lights are
  at({ "light.a": "kitchen", "light.b": "kitchen", "light.c": "kitchen" });
  assert.equal(p._newArea(["light.counter", "light.desk"]), "kitchen");

  // the form: automatic until the user selects one, and in the preview and the message
  const sent = [];
  p._renderPicker = () => {};
  p._hass.connection = { sendMessagePromise: async (m) => (sent.push(m), { entry_id: "n", id: "own:n" }) };
  p._renderForm = () => {};
  moving(p);
  p._edit(null, { name: "Work", entities: ["light.floor", "light.desk"] });
  assert.equal(p._dirty(), false);
  assert.match(p._savePreview(p._draft).lines[0].html, /Area: Office/);
  p._draft.area = "";
  assert.match(p._savePreview(p._draft).lines[0].html, /Area: No area/);
  p._draft.area = undefined;
  p._toast = () => {};
  await p._save(true);
  assert.equal(sent.find((m) => m.type.endsWith("helper/create")).area_id, "office");
});

test("the swap keeps the options, and Undo puts the members back", async () => {
  const p = panel();
  const sent = [];
  const toasts = [];
  p._hass.connection = { sendMessagePromise: async (m) => sent.push(m) };
  p._renderLive = () => {};
  p._toast = (message, undo) => toasts.push({ message, undo });
  await p._swap(KITCHEN);
  assert.deepEqual(sent[0], {
    type: "group_manager/helper/update", entry_id: "Kitchen", name: "Kitchen", entities: ["light.counter", "light.desk"], hide_members: true, all: false,
  });
  assert.equal(toasts[0].message, "Kitchen now uses Counter");
  await toasts[0].undo();
  assert.deepEqual(sent[1].entities, ["light.a", "light.b", "light.c", "light.desk"]);
  p._ask = (q) => (p.asked = q);
  p._askSwap(KITCHEN);
  assert.match(p.asked.lines[0].html, /Commands: .* → [\s\S]*<del>- [^<]*light\.a[\s\S]*<ins>\+ [^<]*light\.counter/);
  assert.equal(sent.length, 2);
});

test("a form is changed only when its content is", () => {
  const p = panel();
  p._draft = { domain: "light", name: "Hall", entities: ["light.a", "light.b"], hide_members: false, all: false };
  p._draft.saved = p._content(p._draft);
  p._draft.search = "x";
  p._draft.entities = ["light.b", "light.a"];
  assert.equal(p._dirty(), false);
  p._draft.name = "Hallway";
  assert.equal(p._dirty(), true);
});

test("names are escaped", () => {
  const g = native("Bad", ["light.a"], { name: "<b>x</b>" });
  const p = panel([g]);
  assert.match(p._colsHtml(p._map()), /&lt;b&gt;x&lt;\/b&gt;/);
  assert.doesNotMatch(p._colsHtml(p._map()) + p._detailHtml(g.id), /<b>x/);
});

const suggestion = (name, ids, uses, extra = {}) => ({
  id: `x:${ids}`, domain: ids[0].split(".")[0], name, members: ids.map(member), existing: null, dismissed: false,
  uses: uses.map((id) => ({ entity_id: id, name: id.split(".")[1], edit_url: id.startsWith("automation.") ? `/config/automation/edit/${id}` : null })), ...extra,
});
const OUTDOOR = suggestion("Outdoor", ["switch.p1", "switch.p2"], ["automation.on", "automation.off"]);
const NAMELESS = suggestion("", ["light.sofa", "light.floor"], ["automation.tv", "script.film"]);
function suggesting(suggestions, groups = [COUNTER]) {
  const p = panel(groups);
  p._data.suggestions = suggestions;
  return p;
}

test("suggestions: with the groups, with who uses them", () => {
  const p = suggesting([OUTDOOR, NAMELESS]);
  const html = p._colsHtml(p._map());
  assert.match(html, /Outdoor<\/span>\s*<span class="sub">Suggested group · switched together by 2 automations<[\s\S]*create-suggested/);
  assert.match(html, /sofa and floor<\/span>\s*<span class="sub">Suggested group · switched together by 1 automation and 1 script</);
  assert.equal(suggesting([])._dismissedHtml(), "");
});
test("a suggestion's detail: links to the automations, the commands, create and dismiss", () => {
  const p = suggesting([OUTDOOR, NAMELESS]);
  let html = p._suggestionHtml(OUTDOOR.id);
  assert.match(html, /2 automations switch these switches together/);
  assert.match(html, /href="\/config\/automation\/edit\/automation\.on" data-action="navigate"/);
  assert.match(html, /Software · 2 commands/);
  assert.match(html, /data-action="create-suggested"/);
  assert.match(html, />Dismiss</);
  html = p._suggestionHtml(NAMELESS.id);
  assert.match(html, /data-action="more-info" data-entity="script\.film"/);
});

test("a suggestion with a group that has the same members: use that group", () => {
  const p = suggesting([{ ...OUTDOOR, existing: PLUGS.id }], [PLUGS]);
  const html = p._suggestionHtml(OUTDOOR.id);
  assert.match(html, /Use Plugs in 2 automations in place of the separate switches/);
  assert.match(html, /data-action="open" data-kind="group" data-id="helper:Plugs"/);
  assert.doesNotMatch(html, /create-suggested/);
  assert.match(p._colsHtml(p._map()), /Plugs has the same members/);
});

test("dismissed suggestions show on request", () => {
  const p = suggesting([{ ...OUTDOOR, dismissed: true }]);
  assert.match(p._dismissedHtml(), /^<button[\s\S]*Show dismissed suggestions \(1\)/);
  assert.doesNotMatch(p._colsHtml(p._map()), /Outdoor/);
  p._dismissedToo = true;
  assert.match(p._colsHtml(p._map()), /Outdoor/);
  assert.match(p._suggestionHtml(OUTDOOR.id), />Restore</);
});

test("dismiss sends the id, and Undo brings it back", async () => {
  const p = suggesting([OUTDOOR]);
  const sent = [];
  let undo;
  p._hass.connection = { sendMessagePromise: async (m) => sent.push(m) };
  p._back = () => {};
  p._toast = (_message, act) => (undo = act);
  await p._dismiss(OUTDOOR, true);
  await undo();
  assert.deepEqual(sent.map((m) => [m.type, m.suggestion_id, m.dismissed]), [
    ["group_manager/suggestion/dismiss", OUTDOOR.id, true],
    ["group_manager/suggestion/dismiss", OUTDOOR.id, false],
  ]);
});

test("the form for a suggestion starts filled in, and unchanged", () => {
  const p = panel();
  moving(p);
  p._edit(null, { domain: "switch", name: "Outdoor", entities: ["switch.p1", "switch.p2"] });
  assert.equal(p._dirty(), false);
  assert.deepEqual(p._saveMessage(p._draft), {
    type: "group_manager/helper/create", domain: "switch", name: "Outdoor", entities: ["switch.p1", "switch.p2"], hide_members: false, all: false,
  });
});

const control = (name, targets, extra = {}) => ({
  id: `c:${name}`, kind: "automation", name, does: Object.fromEntries(targets.map((t) => [t, [{ part: "", press: "", does: ["on"] }]])), triggers: [], buttons: [], certain: true, warning: null,
  entity_id: `automation.${name.toLowerCase()}`, edit_url: null, read_at: null, ...extra,
});
const ON = ["on"];
const WHEEL = { name: "Wheel", part: "", press: "", remote: true, device_id: "wheel" };
function controlled(controls, groups = [COUNTER, KITCHEN, helper("House", ["light.kitchen", "light.floor"])]) {
  const p = panel(groups, { "light.a": ON, "light.floor": ON, "light.desk": ON, "switch.p1": ON, "light.kitchen": ON, "switch.led": ON });
  p._data.controls = controls;
  p._hass.entities["switch.led"] = { platform: "x", entity_category: "config" };
  return p;
}

test("a light: what controls it directly and through groups, also groups in groups", () => {
  const p = controlled([control("Own", ["light.a"]), control("Cook", ["light.kitchen"]), control("Leave", ["light.house"])]);
  const { direct, through, names: who } = p._controlsOf("light.a");
  assert.deepEqual(direct.map((c) => c.name), ["Own"]);
  assert.deepEqual(through.map((t) => [t.group.name, t.controls.map((c) => c.name)]), [["Counter", []], ["Kitchen", ["Cook"]], ["House", ["Leave"]]]);
  assert.deepEqual(who, ["Own", "Cook", "Leave"]);
  const html = p._lightHtml("light.a");
  assert.match(html, /Controlled by[\s\S]*Own[\s\S]*Together with <button[^>]*data-id="helper:Kitchen"[\s\S]*Cook[\s\S]*In 3 groups/);
  assert.match(html, /role="switch"/);
});

test("groups that contain each other do not hang the controls", () => {
  const p = controlled([control("X", ["light.two"])], [helper("One", ["light.two"]), helper("Two", ["light.one"])]);
  assert.equal(p._controlsOf("light.one").names.length, 1);
});

test("the lights: no groups, no settings of a device unless something controls them", () => {
  const p = controlled([control("Hall", ["light.floor"], { triggers: [WHEEL] })]);
  assert.deepEqual(p._lights().map((l) => l.entity_id), ["light.a", "light.floor", "light.desk", "switch.p1"]);
  assert.match(p._lightHtml("light.desk"), /No remote or automation found for this light/);
  assert.deepEqual(controlled([control("Led", ["switch.led"])])._lights().filter((l) => l.extra).length, 1);
});
test("a group's detail says what controls it, or that nothing was found", () => {
  const p = controlled([control("Cook", ["light.kitchen"]), control("Leave", ["light.house"])]);
  assert.match(p._detailHtml(KITCHEN.id), /Controlled by<\/h3>[\s\S]*Cook[\s\S]*Together with[\s\S]*House[\s\S]*Leave/);
  assert.match(p._detailHtml(COUNTER.id), /No remote or automation found for this group/);
});

test("a control's row: what it does on the left, which one on the right", () => {
  const p = panel();
  const row = (extra) => p._controlRow(control("A<b>", ["light.a"], extra), "light.a");
  assert.match(row({ certain: false }), /data-kind="control" data-id="automation.a<b>|data-id="automation.a&lt;b&gt;"/);
  assert.match(row({ certain: false }), />Turn on<\/span><span class="line">Can also control other lights<[\s\S]*>Automation<\/span> › <span class="name">A&lt;b&gt;</);
  assert.match(row({ kind: "bilresa" }), /data-id="c:A&lt;b&gt;"[\s\S]*>Remote<\/span> ›/);
});

test("an automation's page: what starts it, what it does, templates, and what it reaches", () => {
  const p = controlled([
    control("Cook", ["light.kitchen"], { triggers: [{ ...WHEEL, part: "Button 1", press: "hold" }, { name: "Door", part: "", press: "", remote: false, device_id: "d" }], edit_url: "/config/automation/edit/1" }),
    control("Cook", ["light.floor"], { id: "c:template", certain: false }),
  ]);
  const node = p._controlNodes().find((n) => n.key === "automation.cook");
  const html = p._automationHtml(node);
  assert.match(html, /Can also control other lights[\s\S]*Started by[\s\S]*Button 1, hold[\s\S]*>Remote<\/span> › <span class="name">Wheel[\s\S]*>Device<\/span> › <span class="name">Door/);
  assert.match(html, /What it does[\s\S]*Turn on[\s\S]*>Group<\/span> › <span class="name">Kitchen[\s\S]*>Light<\/span> › <span class="name">floor[\s\S]*Reaches 5 lights/);
  assert.match(html, /href="\/config\/automation\/edit\/1"[^>]*>Edit automation/);
});
test("what a remote does, in plain words: a line for each button", () => {
  const p = panel();
  const one = (...does) => p._does([{ part: "", press: "", does }]);
  assert.deepEqual(one("toggle", "on", "off", "dim"), ["Toggle, turn on and off, dim up and down"]);
  assert.deepEqual(one("off", "color"), ["Turn off, change color"]);
  assert.deepEqual(one(), []);
  assert.deepEqual(
    p._does([
      { part: "Button 1", press: "press", does: ["on"] },
      { part: "Button 1", press: "hold", does: ["brighter"] },
      { part: "Channel 3", press: "turn", does: ["white"] },
      { part: "Channel 3", press: "double", does: ["next_scene"] },
    ]),
    ["Button 1 · Press: turn on · Hold: brighten", "Channel 3 · Turn: change color temperature · Double press: next scene"],
  );
});

test("the remotes: every button with what it does, also automations and buttons with no use", () => {
  const does = { "light.kitchen": [{ part: "Button 1", press: "press", does: ["toggle"] }, { part: "Button 1", press: "hold", does: ["dim"] }], "light.floor": [{ part: "Button 2", press: "press", does: ["off"] }] };
  const remote = (id, name, extra) => ({ ...control(name, []), id, kind: "deconz", entity_id: null, does: {}, buttons: ["Button 1", "Button 2", "Button 3", "Button 4"], ...extra });
  const start = (name, part, press) => ({ name, part, press, remote: true });
  const p = controlled([
    remote("r1", "Hall", { does }),
    remote("r2", "Old", { does, warning: "remote_missing" }),
    remote("r3", "Motion", { buttons: [], does: { "light.floor": [{ part: "", press: "", does: ["on"] }] } }),
    control("Cook", ["light.desk"], { triggers: [start("Hall", "Button 3", "double"), start("Cube", "", ""), { ...start("Door", "", ""), remote: false }] }),
  ]);
  assert.deepEqual(p._remotes().map((x) => x.name), ["Cube", "Hall", "Old"]);
  const nodes = p._controlNodes();
  assert.deepEqual(nodes.map((n) => [n.what, n.name, n.old]), [["Remote", "Cube", false], ["Remote", "Hall", false], ["Remote", "Old", true], ["Automation", "Cook", false], ["deCONZ rule", "Motion", false]]);
  const html = p._remoteHtml(nodes[1]);
  assert.match(html, /<h3>Button 1<\/h3>[\s\S]*helper:Kitchen"[\s\S]*>Press<\/span><span>toggle<[\s\S]*>Hold<\/span><span>dim up and down<[\s\S]*>Group<\/span> › <span class="name">Kitchen<[\s\S]*<h3>Button 2<\/h3>[\s\S]*data-id="light.floor"/);
  assert.match(html, /<h3>Button 3<\/h3>[\s\S]*>Double press<\/span><span>starts this automation<[\s\S]*>Automation<\/span> › <span class="name">Cook<[\s\S]*<h3>Button 4<\/h3><p class="muted">No use found/);
  assert.match(html, /Works without Home Assistant[\s\S]*Only Cook needs Home Assistant/);
  assert.match(p._remoteHtml(nodes[0]), /Needs Home Assistant/);
  assert.match(p._remoteHtml(nodes[2]), /This remote is gone/);
  assert.doesNotMatch(p._colsHtml(p._map()), /name">Old</);
  p._oldToo = true;
  assert.match(p._colsHtml(p._map()), /Hide 1 old remote[\s\S]*name">Old</);
});

test("remotes that are gone: not counted, folded away, shown on request", () => {
  const gone = { kind: "bilresa", warning: "remote_missing" };
  const p = controlled([control("Cook", ["light.kitchen"]), control("Lost", ["light.kitchen"], gone)]);
  assert.deepEqual(p._controlsOf("light.kitchen").names, ["Cook"]);
  assert.match(p._detailHtml(KITCHEN.id), /Show 1 old remote</);
  assert.doesNotMatch(p._detailHtml(KITCHEN.id), /Lost/);
  p._oldToo = true;
  assert.match(p._detailHtml(KITCHEN.id), /Hide 1 old remote<[\s\S]*Lost/);
});

test("automations that are off: no card, line, or count, folded away, shown on request", () => {
  const p = controlled([control("Cook", ["light.kitchen", "light.desk"]), control("Clean", ["light.kitchen"])]);
  const lines = () => p._map().edges.filter((e) => e.a === "automation.cook").length;
  assert.equal(lines(), 2);
  p._hass.states["automation.cook"] = { entity_id: "automation.cook", state: "off", attributes: {} };
  assert.equal(lines(), 0);
  assert.equal(p._map().groups.find((n) => n.key === KITCHEN.id).count, 1);
  assert.deepEqual(p._controlsOf("light.kitchen").names, ["Clean"]);
  assert.match(p._colsHtml(p._map()), />Clean<[\s\S]*Show 1 automation that is off</);
  assert.doesNotMatch(p._colsHtml(p._map()) + p._detailHtml(KITCHEN.id), />Cook</);
  assert.match(p._detailHtml(KITCHEN.id), /Show 1 automation that is off</);
  p._offToo = true;
  assert.match(p._colsHtml(p._map()), /Hide 1 automation that is off<[\s\S]*data-id="automation.cook"[\s\S]*Off</);
  assert.match(p._detailHtml(KITCHEN.id), /control nothing until you turn them on[\s\S]*Cook/);
  assert.match(p._automationHtml(p._controlNodes().find((n) => n.key === "automation.cook")), /This automation is off/);
});

test("a use in a template says what changes", () => {
  const p = panel();
  const x = { mode: "template", lights: ["Tree"], extra: ["Door"], notes: ["ids", "toggle"], places: 1, actions: 1 };
  assert.deepEqual(p._choiceText(x, { kind: "automation" }, KITCHEN), [
    "Where its template selects Tree",
    "The template then selects the group. Its device IDs become entity IDs, because a group has no device ID.",
    "Then it also controls Door.",
    "The group toggles all lights to the same state.",
  ]);
});

test("many names: two, and the number of the others", () => {
  const p = panel();
  assert.equal(p._short(["A", "B", "C"]), "A, B, and C");
  assert.equal(p._short(["Left, front", "B"]), "Left, front and B");
  assert.equal(p._short(["A", "B", "C", "D"]), "A, B, and 2 more");
});
test("members open on the page: a light, a group; one that is not there, in the dialog", () => {
  const p = controlled([], [COUNTER, helper("Mix", ["light.counter", "light.a", "light.gone"])]);
  assert.match(p._memberRow(member("light.counter")), /data-kind="group" data-id="deconz:Counter"/);
  assert.match(p._memberRow(member("light.a")), /data-kind="light" data-id="light.a"/);
  assert.match(p._memberRow(member("light.gone")), /data-action="more-info" data-entity="light.gone"/);
});

test("ZHA remotes: only with ZHA; reading shows the result or the error", async () => {
  const p = panel();
  assert.equal(p._zhaHtml(), "");
  p._hass.devices = { r: { id: "r", name: "Remote", identifiers: [["zha", "00:11"]] } };
  assert.equal(p._zhaHtml(), ""); // ZHA is not set up
  p._hass.config = { ...p._hass.config, components: ["zha"] };
  assert.match(p._zhaHtml(), /data-action="read-bindings" disabled/);
  p._renderLive = () => {};
  p._zha.device = "r";
  let answer = async () => ({ targets: 2 });
  p._hass.connection = { sendMessagePromise: (m) => { assert.deepEqual(m, { type: "group_manager/zha/read_bindings", device_id: "r" }); return answer(); } };
  const reading = p._readBindings();
  assert.match(p._zhaHtml(), /Press a button on the remote now/);
  await reading;
  assert.match(p._zhaHtml(), /controls 2 entities without Home Assistant/);
  answer = async () => { throw new Error("No answer."); };
  await p._readBindings();
  assert.match(p._zhaHtml(), /role="alert"[\s\S]*Could not read the bindings\. No answer\./);
});

test("errors name what could not be read", () => {
  const p = panel();
  p._data.errors = [{ source: "controls_deconz", error: "x" }, { source: "zha", error: "y" }];
  assert.match(p._errorsHtml(), /the deCONZ rules: x[\s\S]*the ZHA groups: y/);
});

const HOUSE = helper("House", ["light.kitchen", "light.floor"]);
function connected() {
  const button = { part: "Button 1", press: "press", does: ["toggle"] };
  return controlled(
    [
      control("Hall", [], { id: "r1", kind: "deconz", entity_id: null, buttons: ["Button 1"], does: { "light.counter": [button] } }),
      control("Leave", ["light.house"], { triggers: [{ name: "Hall", part: "Button 1", press: "hold", remote: true, device_id: null }] }),
    ],
    [COUNTER, KITCHEN, HOUSE],
  );
}

test("the lines: every connection; thick where the devices do it", () => {
  const p = connected();
  const edges = p._map().edges.map((e) => `${e.a} ${e.dev ? "=" : "-"} ${e.b}`).sort();
  assert.deepEqual(edges, [
    "automation.leave - helper:House", "deconz:Counter = light.a", "helper:House - helper:Kitchen", "helper:House - light.floor",
    "helper:Kitchen - light.a", "helper:Kitchen - light.desk", "r1 - automation.leave", "r1 = deconz:Counter",
  ]);
});

test("a selected item: what leads to it and what comes from it, the rest is only dimmed", () => {
  const p = connected();
  p._sel = "helper:Kitchen";
  const map = p._map();
  const { near } = p._path(map.edges, p._sel);
  assert.deepEqual([...near].sort(), ["automation.leave", "helper:House", "light.a", "light.desk", "r1"]);
  const html = p._colsHtml(map);
  assert.match(html, /item sel[^"]*" data-key="helper:Kitchen"/);
  assert.match(html, /item near[^"]*" data-key="light.desk"/);
  assert.match(html, /item dim[^"]*" data-key="deconz:Counter"/);
  assert.deepEqual(p._shownEdges(map).map((e) => e.state).sort(), ["dim", "dim", "dim", "lit", "lit", "lit", "lit", "lit"]);
  assert.match(p._barHtml(map), /Connected to 2 controls, 1 group, and 2 lights\./);
});

test("a phone: areas with all types; a selected item shows what is connected, and how", () => {
  const p = connected();
  p._narrow = true;
  assert.match(p._colsHtml(p._map()), /<h2>Kitchen<[\s\S]*<h3 class="section">Groups<[\s\S]*<h2>No area<[\s\S]*Remotes and automations/);
  p._sel = "r1";
  const html = p._colsHtml(p._map());
  assert.doesNotMatch(html, /switch\.p1|Remotes and automations/);
  assert.match(html, /data-key="deconz:Counter"[\s\S]*Button 1 · Press: toggle/);
  assert.match(html, /data-key="light.a"[\s\S]*Through Counter/);
});

test("Back: to the page before, past a deleted group, and to the place on the start page", () => {
  const p = moving(connected());
  p._visit("group", "helper:House");
  p._visit("light", "light.a");
  assert.equal(p.scrolled, 0);
  p._back();
  assert.deepEqual(p._page, { kind: "group", id: "helper:House" });
  p._visit("light", "light.a");
  p._data = { ...p._data, groups: [COUNTER] };
  p._back();
  assert.equal(p._page, null);
  assert.equal(p.scrolled, 120);
});

test("each click is one step for the back button of the browser, and forward again", () => {
  const p = moving(connected());
  const click = (data) => p._onClick({ target: { closest: () => ({ dataset: data }) } });
  click({ action: "pick", id: "helper:Kitchen" });
  click({ action: "pick", id: "r1" });
  click({ action: "view", value: "only" });
  click({ action: "open", kind: "group", id: "helper:Kitchen" });
  click({ action: "old-too" });
  const now = () => [p._sel, p._viewed, p._page?.id, p._oldToo];
  const seen = [now()];
  for (let i = 0; i < 5; i++) history.go(-1), seen.push(now());
  assert.deepEqual(seen, [
    ["r1", "only", "helper:Kitchen", true], ["r1", "only", "helper:Kitchen", false], ["r1", "only", undefined, false],
    ["r1", "all", undefined, false], ["helper:Kitchen", "all", undefined, false], [null, "all", undefined, false],
  ]);
  for (let i = 0; i < 5; i++) history.go(1);
  assert.deepEqual(now(), seen[0]);
  p._back(); // Back in the toolbar goes out of the page in one go
  assert.deepEqual(now(), ["r1", "only", undefined, false]);
  // the same again is not a step
  const { length } = history;
  click({ action: "view", value: "only" });
  assert.equal(history.length, length);
});

test("the back button of the browser asks before it closes a changed form", () => {
  const p = moving(connected());
  let discard;
  p._ask = (_text, act) => (discard = act);
  p._visit("group", "helper:Kitchen");
  p._edit(KITCHEN);
  p._draft.name = "Other";
  history.go(-1);
  assert.equal(p._draft.name, "Other");
  assert.ok(history.state.groupManager.form);
  discard();
  assert.deepEqual([p._draft, p._page.id], [null, "helper:Kitchen"]);
  history.go(1); // the form again, with what is saved
  assert.equal(p._draft.name, "Kitchen");
  p._back();
  assert.equal(p._draft, null);
});

test("after a return from another page, the same item shows", () => {
  const p = moving(connected());
  p._visit("group", "helper:Kitchen");
  const again = Object.assign(connected(), { _renderLive() {}, _renderEditor() {} });
  again._enter();
  assert.deepEqual(again._page, { kind: "group", id: "helper:Kitchen" });
});

test("the title is the path to the item", () => {
  const p = connected();
  const title = (page, draft = null) => Object.assign(p, { _page: page, _draft: draft }) && p._title().join(" › ");
  assert.equal(title(null), "Group Manager");
  assert.equal(title({ kind: "group", id: "helper:House" }), "Group › House");
  assert.equal(title({ kind: "group", id: "helper:House" }, { mode: "edit" }), "Group › House › Edit");
  assert.equal(title(null, { mode: "create" }), "Group › New");
  assert.equal(title({ kind: "control", id: "r1" }), "Remote › Hall");
  assert.equal(title({ kind: "light", id: "switch.p1" }), "Switch › switch.p1");
});

// answers a preview with yes, and keeps it
const agree = (p) => (p._ask = (q, act) => ((p.asked = q), act({})));
const words = (q) => q.lines.map((l) => `${l.title} | ${l.sub} | ${l.html.replace(/<[^>]*>/g, " ")}`).join("\n");

test("deleting a group: a preview says what stays and what stops working", () => {
  const p = connected();
  p._ask = (q) => (p.asked = q);
  p._askDelete(HOUSE);
  assert.equal(p.asked.title, "Delete group?");
  assert.equal(p.asked.note, "You cannot undo this.");
  assert.match(words(p.asked), /Delete House \| Its \d+ members? stays?[\s\S]*1 place will stop working \| Leave/);
  assert.equal(p.asked.lines.at(-1).tone, "warn");
  p._askDelete(KITCHEN);
  assert.doesNotMatch(words(p.asked), /stop working/);
});

test("a preview that is not true any more shows again, and nothing happens", () => {
  const p = panel();
  const asked = [];
  let now = { title: "A", lines: [] };
  let done = 0;
  p._ask = (q, act) => asked.push({ q, act });
  p._preview(() => now, () => done++);
  now = { title: "B", lines: [] };
  asked[0].act({});
  assert.deepEqual([done, asked.length, asked[1].q.title], [0, 2, "B"]);
  assert.match(asked[1].q.notice, /Something changed/);
  asked[1].act({});
  assert.equal(done, 1);
  p._preview(() => null, () => done++);
  assert.deepEqual([done, asked.length], [1, 2]);
});

test("Undo in a toast first shows what goes back", () => {
  const p = panel();
  const seen = [];
  p.dispatchEvent = (e) => seen.push(e.detail);
  p._ask = (q, act) => Object.assign(p, { asked: q, act });
  let undone = 0;
  p._toast("Saved", () => undone++, () => [p._line("group", "Change X", "", "")]);
  seen[0].action.action();
  assert.deepEqual([undone, p.asked.title, p.asked.lines[0].title], [0, "Undo this change?", "Change X"]);
  p.act({});
  assert.equal(undone, 1);
});

test("the preview of a saved group: members, name, options and what is hidden; no change, no preview", async () => {
  const p = moving(connected());
  const sent = [];
  const toasts = [];
  p._toast = (message, undo, back) => toasts.push({ message, undo, back });
  p._renderForm = p._renderPicker = () => {};
  p._hass.connection = { sendMessagePromise: async (m) => (sent.push(m), { entry_id: "Kitchen", id: "helper:Kitchen" }) };
  agree(p);
  p._visit("group", KITCHEN.id);
  p._edit(KITCHEN);
  p._draft.separate = true;
  await p._save();
  assert.deepEqual([sent.length, p.asked, p._page.kind], [0, undefined, "group"]);
  p._edit(KITCHEN);
  Object.assign(p._draft, { separate: true, name: "Cooking", all: true, entities: p._draft.entities.slice(1) });
  await p._save();
  assert.equal(p.asked.title, "Save group?");
  assert.match(words(p.asked), /Change Kitchen \| 1 removed|Change Kitchen \| 1 member removed, new name, new option/);
  assert.match(words(p.asked), /Name: Kitchen → Cooking\. The entity ID stays the same\.[\s\S]*- .*light\.a/);
  assert.equal(sent.length, 1);
  assert.match(toasts[0].back()[0].html, /<ins>\+ [^<]*light\.a/);
  await toasts[0].undo();
  assert.deepEqual([sent[1].name, sent[1].entities, sent[1].all], ["Kitchen", KITCHEN.members.map((m) => m.entity_id), false]);
});

test("a new group opens its own page; Back goes to the start page", async () => {
  const p = moving(connected());
  agree(p);
  p._toast = () => {};
  p._renderForm = () => {};
  p._hass.connection = { sendMessagePromise: async () => ({ entry_id: "n1", id: "helper:n1" }) };
  p._edit(null, { name: "New", entities: ["light.a"] });
  await p._save();
  assert.deepEqual([p._page, p._pending, p._draft], [{ kind: "group", id: "helper:n1" }, "helper:n1", null]);
  p._back();
  assert.equal(p._page, null);
});

test("lights and switches that nothing uses are behind a button; a search finds them", () => {
  const p = panel([KITCHEN], { "light.a": ["on"], "light.lonely": ["on"], "switch.schedule": ["off"] });
  const shown = () => p._shown(p._map(), "light").map((n) => n.key);
  assert.deepEqual(shown().filter((k) => /lonely|schedule/.test(k)), []);
  assert.ok(shown().includes("light.a"));
  assert.match(p._colsHtml(p._map()), /data-id="No area" aria-expanded="false"[^>]*>Show \d+ others</);
  assert.doesNotMatch(p._colsHtml(p._map()), /data-key="light.lonely"/);
  p._othersToo = ["No area"];
  assert.match(p._colsHtml(p._map()), />Hide \d+ others<[\s\S]*data-key="light.lonely"/);
  p._othersToo = [];
  p._search = "lonely";
  assert.deepEqual(shown(), ["light.lonely"]);
  assert.doesNotMatch(p._colsHtml(p._map()), /others-too/);
  // nothing is connected yet: show everything
  const fresh = panel([], { "light.lonely": ["on"] });
  assert.ok(fresh._shown(fresh._map(), "light").some((n) => n.key === "light.lonely"));
});

test("a selection can show only what is connected, with the selected item in its list", () => {
  const p = moving(connected());
  p._sel = "helper:Kitchen";
  const keys = () => ["control", "group", "light"].flatMap((c) => p._shown(p._map(), c).map((n) => n.key)).sort();
  const all = keys();
  assert.match(p._viewHtml(), /aria-pressed="true">Highlight<[\s\S]*aria-pressed="false">Related<[\s\S]*aria-pressed="false">Only connected<[\s\S]*data-action="clear"/);
  assert.doesNotMatch(p._barHtml(p._map()), /data-action="(only|clear)"/); // the bar is for the item, not for the view
  p._setView("only");
  assert.deepEqual(keys(), ["automation.leave", "helper:House", "helper:Kitchen", "light.a", "light.desk", "r1"]);
  assert.ok(all.length > keys().length);
  assert.equal(p._shownEdges(p._map()).filter((e) => e.state === "lit").length, 5);
  assert.doesNotMatch(p._colsHtml(p._map()), /others-too|item dim/);
  p._search = "desk"; // the search is in the connected items; the selected one stays
  assert.deepEqual(keys(), ["helper:Kitchen", "light.desk"]);
  p._search = "";
  window.scrollY = 0;
  p._select(null);
  assert.deepEqual(keys().includes("deconz:Counter"), true);
  window.scrollY = 300;
  p._select("light.a");
  assert.equal(p.scrolled, 0);
  p._select(null);
  assert.equal(p.scrolled, 300);
  p._setView("all");
  p._sel = "helper:Kitchen";
  assert.deepEqual(keys(), all);
});

test("Related also shows what the connected items are connected to, but not highlighted", () => {
  const p = moving(areas());
  p._sel = "light.a";
  const keys = () => ["control", "group", "light"].flatMap((c) => p._shown(p._map(), c).map((n) => n.key)).sort();
  const all = keys();
  p._setView("only");
  const only = keys();
  p._setView("related");
  const related = keys();
  assert.ok(only.every((k) => related.includes(k)));
  assert.ok(related.length > only.length && related.length < all.length);
  const html = p._colsHtml(p._map());
  // highlighted: the same items as in the other views; the rest is dim
  const marked = (mark) => [...html.matchAll(/class="item([^"]*)"[^>]*data-key="([^"]+)"/g)].filter(([, c]) => c.split(" ").includes(mark)).map(([, , k]) => k).sort();
  assert.deepEqual(marked("near"), only.filter((k) => k !== p._sel));
  assert.deepEqual(marked("dim"), related.filter((k) => !only.includes(k)));
  assert.ok(p._shownEdges(p._map()).some((e) => e.state === "dim"));
  assert.doesNotMatch(html, /others-too/);
  p._narrow = true; // a phone has one list for each type, with only what is connected
  assert.deepEqual(keys(), only.filter((k) => k !== p._sel));
  p._narrow = false;
  p._select(null);
  assert.deepEqual(keys(), all);
  assert.match(p._barHtml(p._map()), /not related are hidden/);
});

test("unavailable lights and switches are last in their area, with a crossed-out icon; a search finds their area", () => {
  const p = panel(undefined, { "light.a": ["unavailable"], "light.desk": ["on"], "switch.p1": ["on"], "switch.p2": ["unavailable"] });
  const lights = p._map().lights;
  assert.deepEqual(lights.map((n) => [n.key, n.section]), [["light.desk", "Office"], ["switch.p1", "No area"], ["light.a", "No area"], ["switch.p2", "No area"]]);
  const html = p._colsHtml(p._map());
  assert.match(html, /data-key="light.a"[\s\S]*?class="what gone" role="img" aria-label="Light, unavailable"[\s\S]*?class="slash"/);
  assert.equal(html.match(/class="what gone"/g).length, 2);
});

test("in each area, groups that nothing controls are last, with a mark", () => {
  const p = panel();
  const before = p._map().groups.map((n) => [n.section, n.name]);
  assert.deepEqual(before.slice(0, 2).map(([, name]) => name), ["Kitchen", "Counter"]);
  // Counter is after Kitchen by area; Plugs is the last one of "No area" by name
  p._data.controls = [control("Cook", ["switch.plugs"])];
  const groups = p._map().groups;
  const sections = groups.map((n) => n.section);
  assert.deepEqual([...new Set(sections)], [...new Set(before.map(([section]) => section))]);
  const own = groups.filter((n) => n.section === groups.find((g) => g.name === "Plugs").section);
  assert.equal(own[0].name, "Plugs");
  assert.ok(own.length > 1);
  assert.equal(p._colsHtml(p._map()).match(/tip unused/g).length, groups.length - 1);
});

test("a remote that is out of reach is last, with a crossed-out icon and a warning on its page", () => {
  const remote = (name) => control(name, ["light.a"], { id: name, kind: "bilresa", entity_id: null, buttons: ["Button 1"], device_id: name });
  const p = controlled([remote("A"), remote("B")]);
  const set = (a, b) => {
    p._hass.entities = { ...p._hass.entities, "sensor.a": { device_id: "A" }, "sensor.a2": { device_id: "A" }, "sensor.b": { device_id: "B" } };
    Object.assign(p._hass.states, { "sensor.a": { state: a, attributes: {} }, "sensor.a2": { state: "unavailable", attributes: {} }, "sensor.b": { state: b, attributes: {} } });
  };
  set("unavailable", "40");
  assert.deepEqual(p._controlNodes().map((n) => [n.name, n.gone]), [["B", false], ["A", true]]);
  assert.match(p._colsHtml(p._map()), /data-key="A"[\s\S]*?class="what gone" role="img" aria-label="Remote, unavailable"[\s\S]*?<span>Unavailable</);
  assert.match(p._remoteHtml(p._controlNodes()[1]), /This remote is unavailable/);
  set("30", "40"); // one entity is there: the remote is there
  assert.deepEqual(p._controlNodes().map((n) => [n.name, n.gone]), [["A", false], ["B", false]]);
});

const DASHBOARD = { id: "dashboard:lovelace", kind: "dashboard", name: "Overview", url: "/lovelace", entity_id: null,
  places: [{ name: "Home", url: "/lovelace/0", entities: ["light.counter"] }, { name: "Kitchen", url: "/lovelace/kitchen", entities: ["light.counter", "light.plain"] }] };
const tessera = (name, entities) => ({ id: `tessera:text.${name}`, kind: "tessera", name, url: "/x_esp_screen_manager", entity_id: `text.${name}`, places: [{ name: "Page 1", url: null, entities }] });
function screened(states = {}) {
  const p = panel([COUNTER, KITCHEN], { "light.a": ["on"], "light.plain": ["on"], "light.counter": ["on"], "text.Hall": ["Synced"], "text.Desk": ["unavailable"], ...states });
  p._data.screens = [DASHBOARD, tessera("Hall", ["light.counter"]), tessera("Desk", ["light.a", "light.counter"])];
  return p;
}

test("dashboards and Tessera screens: an icon for each kind on the card, with the names", () => {
  const p = screened();
  const map = p._map();
  const card = (key) => p._cardHtml(map.all.get(key), null, null);
  assert.match(card(COUNTER.id), /aria-label="Dashboard: Overview \(Home, Kitchen\)"/);
  assert.match(card(COUNTER.id), /aria-label="Tessera: Hall, Desk \(unavailable\)"/);
  assert.doesNotMatch(card(COUNTER.id).split("screens")[1], /class="slash"/);
  assert.match(card("light.a"), /Tessera: Desk \(unavailable\)[^>]*>.*class="slash"/);
  assert.doesNotMatch(card(KITCHEN.id), /Dashboard|Tessera/);
  // they are no controls
  assert.equal(map.all.get(COUNTER.id).count, 0);
});

const left = (p) => p._shown(p._map(), "control").map((n) => n.key);
const linesOf = (p, key) => p._shownEdges(p._map()).filter((e) => e.a === key).map((e) => e.b);

test("views and screens are on the left, with lines; a view has a card in each area", () => {
  const p = screened();
  p._hass.entities["text.Hall"] = { platform: "esphome", device_id: "hall" };
  p._hass.devices = { ...p._hass.devices, hall: { area_id: "office" } };
  const map = p._map();
  const boards = map.controls.filter((n) => n.board);
  const cards = boards.filter((n) => n.board.kind === "dashboard");
  assert.ok(cards.length);
  // the name of the view, and its dashboard below it
  assert.deepEqual([...new Set(names(cards))].sort(), ["Home", "Kitchen"]);
  assert.match(p._cardHtml(cards[0], null, null), /title="View"[\s\S]*Home[\s\S]*Overview/);
  for (const n of cards) {
    assert.equal(n.key, `${n.board.id}|${n.section}`);
    for (const e of map.edges.filter((x) => x.a === n.key)) assert.equal(map.all.get(e.b).section, n.section);
  }
  assert.deepEqual(boards.filter((n) => n.board.kind === "tessera").map((n) => [n.name, n.section, n.gone]).sort(), [["Desk", "No area", true], ["Hall", "Office", false]]);
  const hall = boards.find((n) => n.name === "Hall").key;
  assert.deepEqual(linesOf(p, hall), [COUNTER.id]);
  assert.ok(p._shownEdges(map).filter((e) => e.a === hall).every((e) => !e.direct && !e.dev));
  assert.match(p._colsHtml(map), /<h3 class="section">Dashboards and screens<[\s\S]*Hall/);
  // the bar: what it is, where it is, and a link in place of a page
  p._sel = hall;
  assert.match(p._barHtml(map), /Tessera screen[\s\S]*Connected to 1 group[\s\S]*data-action="area"[\s\S]*Open screen editor/);
  assert.doesNotMatch(p._barHtml(map), /Open details/);
  p._sel = cards[0].key;
  assert.match(p._barHtml(map), /Home[\s\S]*View · Dashboard Overview[\s\S]*href="\/lovelace\/0"[\s\S]*Open view/);
  assert.doesNotMatch(p._barHtml(map), /data-action="area"/);
  p._sel = COUNTER.id;
  assert.match(p._barHtml(map), /2 views, 2 screens/);
});

test("the card of a view is only about its own area, also through a group", () => {
  const p = screened();
  p._hass.entities["light.counter"] = { ...p._hass.entities["light.counter"], platform: "deconz", area_id: "kitchen" };
  p._hass.entities["light.b"] = { ...p._hass.entities["light.b"], area_id: "office" };
  p._hass.states["light.b"] = { entity_id: "light.b", state: "on", attributes: {} };
  const map = p._map();
  const card = `${DASHBOARD.id}/0|Kitchen`;
  assert.ok(map.edges.some((e) => e.a === card && e.b === COUNTER.id) && map.edges.some((e) => e.a === COUNTER.id && e.b === "light.b"));
  assert.ok(!p._path(map.edges, card).near.has("light.b"));
  assert.ok(!p._path(map.edges, "light.b").near.has(card));
  assert.ok(p._path(map.edges, COUNTER.id).near.has(card));
});

test("the user can hide each type on the left; the facts of the groups stay", () => {
  // from the start: remotes and automations
  assert.deepEqual(leftHidden(null), ["dashboard", "tessera"]);
  assert.deepEqual([leftHidden([]), leftHidden(["remote", "gone"]), leftHidden("x")], [[], ["remote"], ["dashboard", "tessera"]]);
  const p = moving(connected());
  p._data.screens = [DASHBOARD, tessera("Hall", ["light.a"])];
  const click = (value) => p._onClick({ target: { closest: () => ({ dataset: { action: "left", value } }) }, preventDefault() {}, composedPath: () => [] });
  const has = () => [left(p).includes("r1"), left(p).includes("automation.leave"), left(p).some((k) => k.startsWith("dashboard:")), left(p).some((k) => k.startsWith("tessera:"))];
  const counts = () => p._map().groups.map((n) => n.count);
  const before = counts();
  assert.deepEqual(has(), [true, true, true, true]);
  p._sel = "r1";
  click("remote");
  assert.equal(p._sel, null); // a hidden item is not selected
  assert.deepEqual(has(), [false, true, true, true]);
  click("automation");
  assert.deepEqual(has(), [false, false, true, true]);
  assert.deepEqual(counts(), before);
  assert.ok(p._shownEdges(p._map()).every((e) => e.a !== "r1"));
  assert.match(p._leftHtml(), /data-value="remote" aria-pressed="false"[\s\S]*data-value="dashboard" aria-pressed="true"/);
  p._hiddenLeft = ["remote", "automation", "dashboard", "tessera"];
  assert.doesNotMatch(p._colsHtml(p._map()), /No remote or automation found/); // they are only hidden
  click("remote");
  assert.deepEqual(has(), [true, false, false, false]);
});

test("a suggested group goes away with the remotes and automations that it is for", () => {
  const p = suggesting([OUTDOOR]);
  const now = () => p._ideasNow(p._map()).map((s) => s.id);
  p._data.controls = [{ id: "automation.on", entity_id: "automation.on", kind: "automation", name: "On", certain: true, triggers: [], does: Object.fromEntries(OUTDOOR.members.map((m) => [m.entity_id, []])) }];
  assert.ok(now().includes(OUTDOOR.id));
  p._hiddenLeft = ["remote"];
  assert.ok(now().includes(OUTDOOR.id));
  p._hiddenLeft = ["automation"];
  assert.deepEqual(now(), []);
});

const STEP = { place: "Page 1", old: "light.a", new: "light.office" };
const HALL = { kind: "tessera", key: "text.hall", name: "Hall", url: "/t", manual: true, notes: [], left: ["by_hand"], choices: [], steps: [STEP] };

test("a remote or a screen: the steps, a link, why to select a group, and the check", async () => {
  const p = panel([COUNTER], { "light.a": ON });
  let answer = [["open"], ["done", "unknown"]];
  const sent = [];
  p._hass.connection = { sendMessagePromise: async (m) => (sent.push(m), answer) };
  p._renderLive = () => {};
  const wheel = { ...HALL, kind: "bilresa", key: "s1", name: "Wheel", url: null, steps: [{ ...STEP, place: "hold_target" }, { ...STEP, place: "click_target" }] };
  const c = (p._change = { kind: "replace-light", ids: [], phase: "done", items: [HALL, wheel, { kind: "automation", key: "x", name: "X" }] });
  let html = p._leftRows([HALL, wheel], c, () => []) + p._handFoot(c);
  assert.match(html, /Hall[\s\S]*href="\/t" target="_blank"[\s\S]*Open Tessera<[\s\S]*Page 1: change [^<]*light\.a[^<]* to a group with light\.office[\s\S]*Open the IKEA BILRESA app[\s\S]*Hold: change/);
  assert.match(html, /Then you change it only one time\.[\s\S]*data-action="create-for" data-id="light\.office">Create group<[\s\S]*data-action="check-hand"/);
  await p._checkHand(c);
  assert.deepEqual(sent, [{ type: "group_manager/by_hand/check", places: [HALL, wheel].map(({ kind, key, steps }) => ({ kind, key, steps })) }]);
  html = p._leftRows([HALL, wheel], c, () => []) + p._handFoot(c);
  assert.match(html, /Not changed yet[\s\S]*Done<[\s\S]*Could not check<[\s\S]*1 change not done yet/);
  answer = [["done"], ["done", "done"]];
  await p._checkHand(c);
  assert.match(p._handFoot(c), /All of these changes are done/);
  p._hass.connection = { sendMessagePromise: async () => Promise.reject(new Error("offline")) };
  await p._checkHand(c);
  assert.match(p._handFoot(c), /Could not verify the changes[\s\S]*offline/);
  // with the way back there is no advice, and with no such place there is nothing
  assert.doesNotMatch(p._handFoot(c, false), /only one time|Create group/);
  assert.match(p._leftRows([HALL], c, () => [], false), / to light\.office/);
  assert.equal(p._handFoot({ kind: "use-group", review: { items: [] } }), "");
  // the light is in a group already: its name
  p._data.groups = [{ ...COUNTER, members: [member("light.office")] }];
  assert.match(p._handFoot(c), /light\.office is in Counter\.</);
  assert.doesNotMatch(p._handFoot(c), /Create group/);
});

test("undo: a new group stays while a remote has it", async () => {
  const p = panel([COUNTER], { "light.a": ON });
  p._toast = () => {};
  p._renderLive = () => {};
  const sent = [];
  let state = "done";
  p._hass.connection = { sendMessagePromise: async (m) => (sent.push(m.type), m.type.endsWith("check") ? [[state]] : {}) };
  const c = { kind: "add-to", id: "x", phase: "done", ids: [], off: new Set(), steps: { group: true }, entry: "e", made: "own:n", use: { items: [HALL] }, progress: {} };
  await p._undoAdd(c);
  assert.match(c.error, /You changed Hall to the group, so the group stays/);
  assert.deepEqual(sent, ["group_manager/by_hand/check"]);
  state = "open";
  Object.assign(c, { undone: false });
  await p._undoAdd(c);
  assert.deepEqual([c.error, sent.at(-1)], ["", "group_manager/helper/delete"]);
});

test("a suggested group for separate tiles on a screen", () => {
  const s = { id: "light:light.a,light.b", domain: "light", name: "Office", members: [member("light.a"), member("light.b")], uses: [], existing: null, dismissed: false, screens: [{ name: "Hall", page: "Page 1", url: "/t" }, { name: "Hall", page: "Climate", url: "/t" }] };
  const p = suggesting([s]);
  assert.match(p._ideaHtml(s), /Suggested group · separate tiles on Hall<[\s\S]*Create group/);
  const html = p._suggestionHtml(s.id);
  assert.match(html, /These lights have separate tiles on the screen Hall<[\s\S]*Tiles on<[\s\S]*Hall[\s\S]*Page 1[\s\S]*Climate/);
  assert.doesNotMatch(html, /Used by/);
  // the user can hide the remotes and automations: this suggestion is not for them
  p._hiddenLeft = ["remote", "automation"];
  assert.ok(p._ideasNow(p._map()).some((x) => x.id === s.id));
  // it does not take the place of the suggestion for a light that a remote controls directly
  p._hass.states["light.a"] = { entity_id: "light.a", state: "on", attributes: {} };
  p._data.controls = [control("Evening", ["light.a"])];
  p._indexed = null;
  assert.ok(p._directIdeas().some((x) => x.members.some((m) => m.entity_id === "light.a")));
});

test("a screen without an area: the area with its name, or the one of its lights", () => {
  const p = screened();
  p._data.screens = [tessera("Kitchen", ["light.desk"]), tessera("Desk", ["light.desk"]), DASHBOARD];
  for (const name of ["Kitchen", "Desk"]) {
    p._hass.entities[`text.${name}`] = { platform: "esphome", device_id: `screen${name}` };
    p._hass.devices = { ...p._hass.devices, [`screen${name}`]: { area_id: null } };
  }
  const items = p._areaItems().filter((x) => x.what === "Screen");
  assert.deepEqual(items.map((x) => [x.name, p._areaName(x.suggested[0]?.area), x.suggested[0]?.why]), [["Desk", "Office", `It controls ${p._name("light.desk")}`], ["Kitchen", "Kitchen", "It has the name of this area"]]);
});

test("a light on a dashboard shows, unless it is unavailable; the search finds dashboards", () => {
  const p = screened();
  assert.deepEqual(names(p._others(p._map())), []);
  p._hiddenLeft = ["dashboard", "tessera"];
  assert.deepEqual(names(p._others(p._map())), ["light.plain"]);
  p._hiddenLeft = [];
  p._hass = { ...p._hass, states: { ...p._hass.states, "light.plain": { entity_id: "light.plain", state: "unavailable", attributes: {} } } };
  assert.deepEqual(names(p._others(p._map())), ["light.plain"]);
  p._search = "overview";
  assert.deepEqual(names(p._shown(p._map(), "light")), ["light.plain"]);
  assert.deepEqual(names(p._shown(p._map(), "group")), ["Counter"]);
});

test("also on: links to the first view and to Tessera, the offline screen last, and through a group", () => {
  const p = screened();
  let html = p._detailHtml(COUNTER.id);
  assert.match(html, /Also on<[\s\S]*href="\/lovelace\/0"[\s\S]*Overview[\s\S]*Home and Kitchen[\s\S]*href="\/x_esp_screen_manager"[\s\S]*Hall[\s\S]*Desk[\s\S]*Unavailable/);
  html = p._lightHtml("light.a");
  assert.match(html, /Group Counter: Home and Kitchen/);
  assert.match(html, /Desk[\s\S]*<span class="sub">Page 1<\/span><span class="sub">Group Counter: Page 1</);
  assert.doesNotMatch(p._detailHtml(KITCHEN.id), /Also on/);
});

test("a suggestion says what the same automations also control, but a group cannot contain", () => {
  const p = suggesting([OUTDOOR]);
  const control = (id, does) => ({ id, entity_id: id, kind: "automation", name: id, certain: true, does: Object.fromEntries(does.map((e) => [e, []])) });
  p._data.controls = [control("automation.on", ["light.a", "light.b", "switch.p1"]), control("automation.off", ["light.a", "switch.p1"])];
  const html = p._suggestionHtml(OUTDOOR.id);
  assert.match(html, /These automations also control 1 light</);
  assert.match(html, /<div>a\. You can have all of them in one light group\./);
  p._data.controls.pop();
  assert.doesNotMatch(p._suggestionHtml(OUTDOOR.id), /also control/);
});

test("a light that a remote controls without a group: a mark on the card, and advice on its page", () => {
  const remote = control("Wheel", ["light.a", "light.counter"], { kind: "bilresa", buttons: ["Button 1"] });
  const auto = control("Evening", ["light.b", "light.kitchen"], { triggers: [{ name: "Dial", part: "Button 1", press: "press", remote: true, device_id: null }] });
  const template = control("Template", ["light.c"], { certain: false, triggers: auto.triggers });
  const old = control("Old", ["light.c"], { kind: "bilresa", buttons: ["Button 1"], warning: "remote_missing" });
  const alone = control("Night", ["light.c"]);
  const p = controlled([remote, auto, template, old, alone]);
  for (const id of ["light.a", "light.b", "light.c"]) p._hass.states[id] = { entity_id: id, state: "on", attributes: {} };
  assert.deepEqual([...p._directs()], [["light.b", ["Dial"]], ["light.c", ["Dial"]], ["light.a", ["Wheel"]]]);
  const map = p._map();
  const card = (key) => p._cardHtml(map.all.get(key), null, null);
  assert.match(card("light.a"), /Direct remote/);
  assert.doesNotMatch(card(COUNTER.id), /Direct remote/);
  assert.match(p._lightHtml("light.a"), /Wheel controls this light without a group<[\s\S]*data-action="create-for" data-id="light\.a"/);
  assert.doesNotMatch(p._lightHtml("light.a"), /template/);
  assert.match(p._lightHtml("light.c"), /We recommend a group[\s\S]*Template selects the light with a template/);
  p._search = "direct remote";
  assert.deepEqual(names(p._shown(map, "light")).sort(), ["a", "b", "c"]);
});

test("a light that an automation controls without a group: a mark on the card, and softer advice on its page", () => {
  const p = controlled([
    control("Sunset", ["light.a", "light.counter"]),
    control("Sunrise", ["light.a"]),
    control("Dialed", ["light.b"], { triggers: [WHEEL] }),
    control("Other", ["light.b"]),
    control("Template", ["light.d"], { certain: false }),
    control("Script", ["light.c"], { kind: "script" }),
    control("Broken", ["light.c"]),
  ]);
  for (const id of ["light.a", "light.b", "light.c", "light.d"]) p._hass.states[id] = { entity_id: id, state: "on", attributes: {} };
  p._hass.states["automation.broken"] = { entity_id: "automation.broken", state: "unavailable", attributes: {} };
  assert.deepEqual([...p._automated()], [["light.a", ["Sunset", "Sunrise"]], ["light.b", ["Other"]], ["light.d", ["Template"]]]);
  const map = p._map();
  const card = (key) => p._cardHtml(map.all.get(key), null, null);
  assert.match(card("light.a"), /Direct automation/);
  assert.doesNotMatch(card("light.c") + card(COUNTER.id), /Direct /);
  // a remote too: only the mark of the remote
  assert.match(card("light.b"), /Direct remote/);
  assert.doesNotMatch(card("light.b"), /Direct automation/);
  assert.match(p._lightHtml("light.a"), /Sunset and Sunrise control this light without a group<[\s\S]*not each automation[\s\S]*data-action="create-for" data-id="light\.a"/);
  assert.match(p._lightHtml("light.b"), /Wheel controls this light without a group<[\s\S]*We recommend a group/);
  // a template that selects the light is direct too, but the user must change it
  assert.match(card("light.d"), /Direct automation/);
  assert.match(p._lightHtml("light.d"), /Template selects the light with a template/);
  // only lines past the groups are direct
  assert.deepEqual(p._shownEdges(map).filter((e) => e.direct).map((e) => e.b).sort(), ["light.a", "light.a", "light.b", "light.b", "light.c", "light.c", "light.d"]);
  p._search = "direct automation";
  assert.deepEqual(p._shown(map, "light").map((n) => n.key).sort(), ["light.a", "light.d"]);
});

test("a connection with its own icon: Tasmota", () => {
  const p = panel([]);
  assert.match(p._connectionHtml("tasmota"), /aria-label="Tasmota"[^>]*><svg[^>]*><path d="M12 0L0 12/);
});

test("a member that Home Assistant does not have any more: named on the card, with no connection", () => {
  const g = helper("Shelf", ["light.a", "light.deleted"]);
  const p = panel([g], { "light.a": ["on"] });
  const node = p._map().all.get(g.id);
  assert.deepEqual([node.connections, node.missing], [["zigbee"], 1]);
  assert.match(p._cardHtml(node, null, null), />1 member not found</);
  const row = (id) => p._memberRow(g.members.find((m) => m.entity_id === id));
  assert.match(row("light.deleted"), /Not found/);
  assert.doesNotMatch(row("light.a"), /Not found/);
});

test("a light that is controlled without a group: a suggested group, that can be dismissed", () => {
  const wheel = control("Wheel", ["light.a", "light.b"], { kind: "bilresa", buttons: ["Button 1"] });
  const p = controlled([wheel, control("Night", ["light.c", "light.d", "light.sofa", "light.gone"])]);
  for (const id of ["light.a", "light.b", "light.c", "light.d", "light.sofa"]) p._hass.states[id] = { entity_id: id, state: "on", attributes: {} };
  p._hass.states["light.gone"] = { entity_id: "light.gone", state: "unavailable", attributes: {} };
  p._data.suggestions = [suggestion("", ["light.sofa", "light.floor"], ["automation.tv"])];
  const ids = () => p._directIdeas().map((s) => s.id);
  // one button for two lights is one group; an automation can use its lights at different times
  assert.deepEqual(ids(), ["direct:light.a,light.b", "direct:light.c", "direct:light.d"]);
  let html = p._colsHtml(p._map());
  assert.match(html, /a and b<\/span>\s*<span class="sub">Suggested group · direct control by Wheel</);
  assert.match(html, /data-action="dismiss" data-id="direct:light\.c" aria-label="Dismiss the suggestion for c"/);
  html = p._suggestionHtml("direct:light.a,light.b");
  assert.match(html, /Wheel controls these lights without a group<[\s\S]*We recommend a group[\s\S]*Controlled by[\s\S]*create-suggested/);
  assert.match(p._lightHtml("light.c"), /without a group<[\s\S]*data-action="dismiss" data-id="direct:light\.c"/);
  const red = () => p._shownEdges(p._map()).filter((e) => e.direct).map((e) => e.b);
  assert.ok(red().includes("light.c"));
  // dismissed: behind the button, no advice on the page of the light, and the line is not red
  p._data.dismissed = ["direct:light.c"];
  assert.ok(!red().includes("light.c") && red().includes("light.d"));
  assert.doesNotMatch(p._lightHtml("light.c"), /without a group</);
  assert.doesNotMatch(p._colsHtml(p._map()), /data-id="direct:light\.c"/);
  assert.match(p._dismissedHtml(), /Show dismissed suggestions \(1\)/);
  assert.match(p._suggestionHtml("direct:light.c"), />Restore</);
  // other buttons do not switch the lights together
  wheel.does["light.b"] = wheel.does["light.b"].map((x) => ({ ...x, part: "Button 2" }));
  p._data = { ...p._data };
  assert.deepEqual(ids(), ["direct:light.a", "direct:light.b", "direct:light.c", "direct:light.d"]);
});

// ---- a switch as a light ----

const SWITCHES = { "switch.p1": ["on", { friendly_name: "Desk lamp" }], "switch.p2": ["off", { friendly_name: "Pump" }], "switch.q1": ["off", { friendly_name: "Fan" }] };
const candidate = (entity_id, with_lights, dismissed = false) => ({ entity_id, with_lights, dismissed });
const item = (kind, key, extra = {}) => ({ kind, key, name: key, url: kind === "automation" ? `/config/automation/edit/${key}` : null, manual: false, change: false, notes: [], ...extra });
const EVENING = item("automation", "evening", { change: true });
const review = (items, groups = [], switches = [{ entity_id: "switch.p1", name: "Desk lamp" }]) => ({ switches, groups, items });
// answers: what each command returns, or a function of its message
function changing(answers, api = {}) {
  const p = panel([PLUGS], SWITCHES);
  p._data.show_as = { switches: [candidate("switch.p1", true), candidate("switch.q1", false), candidate("switch.p2", false, true)], lights: [] };
  moving(p);
  const sent = [];
  const toasts = [];
  p._toast = (message, undo) => toasts.push({ message, undo });
  p._hass.connection = {
    sendMessagePromise: async (m) => {
      sent.push(m);
      const answer = answers[m.type.replace("group_manager/show_as/", "")];
      return structuredClone(typeof answer === "function" ? answer(m) : answer);
    },
  };
  p._hass.callApi = async (method, path, body) => {
    sent.push([method, path, body]);
    if (method === "GET") return structuredClone(api[path]);
    if (api.fail === path) throw { body: { message: "Message malformed" } };
  };
  return { p, sent, toasts };
}
const settled = () => new Promise((done) => setTimeout(done));

test("can be a light: a mark on the card; the dismissed ones are behind a button", () => {
  const { p } = changing({});
  assert.match(p._notLightsHtml(), /Show dismissed switches \(1\)/);
  assert.doesNotMatch(p._notLightsHtml(), /Pump/);
  p._noLightsToo = true;
  assert.match(p._notLightsHtml(), /Pump/);
  assert.doesNotMatch(p._notLightsHtml(), /Desk lamp|Fan/); // they are in their area
  const map = p._map();
  assert.match(p._cardHtml(map.all.get("switch.p1"), null, null), /Can be a light/);
  assert.doesNotMatch(p._cardHtml(map.all.get("switch.p2"), null, null), /Can be a light/);
  p._search = "can be a light";
  assert.deepEqual(names(p._shown(map, "light")).sort(), ["Desk lamp", "Fan"]);
});

test("the page of a switch: suggested, dismissed, and shown as a light with and without a record", () => {
  const { p } = changing({});
  assert.match(p._lightHtml("switch.p1"), /Is a lamp connected[\s\S]*data-kind="as-light"[\s\S]*data-action="dismiss-light"/);
  assert.match(p._lightHtml("switch.p2"), /Suggest as a light again/);
  p._data.show_as = { switches: [], lights: [{ switch: "switch.p1", entity_id: "light.a", record: "r1" }] };
  p._hass.states["light.a"] = { entity_id: "light.a", state: "on", attributes: {} };
  assert.match(p._lightHtml("switch.p1"), /This switch is shown as a light/);
  assert.match(p._lightHtml("light.a"), /data-kind="as-switch" data-id="r1"/);
  p._data.show_as.lights[0].record = null;
  assert.match(p._lightHtml("light.a"), /data-kind="as-light" data-id="switch\.p1">Find uses/);
});

test("the review: a whole group is selected, and each place is in its section", async () => {
  const group = { entry_id: "g1", name: "Plugs", members: ["Desk lamp", "Pump"], nested: false };
  const items = [
    { ...EVENING, notes: ["template"] },
    item("automation", "area", { notes: ["indirect"] }),
    item("automation", "all", { notes: ["reached"] }),
    item("automation", "blue", { notes: ["blueprint"] }),
    item("tessera", "Hall", { manual: true }),
  ];
  const { p, sent } = changing({ preview: review(items, [group, { ...group, entry_id: "g2", name: "House", nested: true }]) });
  p._visit("as-light", "switch.p1");
  assert.match(p._pageHtml(), /Looking for each use/);
  await settled();
  assert.deepEqual(sent.map((m) => m.groups), [[], ["g1"]]);
  const html = p._pageHtml();
  assert.match(html, /data-as-group="g1" checked/);
  assert.match(html, /data-as-group="g2"\s+disabled[\s\S]*Not possible: it contains another group/);
  assert.match(html, /Will use the light<[\s\S]*evening[\s\S]*Check this: it has a template[\s\S]*Change these yourself<[\s\S]*blue[\s\S]*blueprint[\s\S]*Hall[\s\S]*Will not control it any more<[\s\S]*area[\s\S]*Will also control it<[\s\S]*all/);
  assert.deepEqual(p._title(), ["Show as light", "Desk lamp"]);
  await p._selectGroup("g1", false);
  assert.deepEqual(sent.at(-1).groups, []);
});

const OLD = { id: "evening", actions: [{ action: "switch.turn_on" }] };
const NEW = { id: "evening", actions: [{ action: "light.turn_on" }] };
const PATH = "config/automation/config/evening";
const BOARD = item("dashboard", "", { change: true, before: { views: [1] }, after: { views: [2] } });
const WHEEL_ITEM = item("bilresa", "sub1", { manual: true, steps: [{ place: "target", old: "switch.p1", new: "light.p1" }] });
const START = { record: "r1", items: [{ ...EVENING, before: OLD, after: NEW }, BOARD, WHEEL_ITEM] };
const ANSWERS = {
  preview: review([EVENING, item("dashboard", "", { change: true }), WHEEL_ITEM]),
  start: START, finish: { left: [], kept_groups: [] }, "lovelace/config": { views: [1] }, "lovelace/config/save": null,
};

test("each place is read again and saved through the editor, then Undo goes back", async () => {
  // the order of the keys does not matter
  const { p, sent, toasts } = changing({ ...ANSWERS }, { [PATH]: { actions: OLD.actions, id: OLD.id } });
  p._visit("as-light", "switch.p1");
  p._pageHtml();
  await settled();
  sent.length = 0;
  await p._runChange(true);
  assert.deepEqual(sent.map((m) => (Array.isArray(m) ? m.slice(0, 2).join(" ") : m.type)), [
    "group_manager/show_as/preview", "group_manager/show_as/start", `GET ${PATH}`, `POST ${PATH}`,
    "lovelace/config", "lovelace/config/save", "group_manager/show_as/finish",
  ]);
  assert.deepEqual(sent[3][2], NEW);
  assert.deepEqual([sent[5].url_path, sent[5].config], [null, { views: [2] }]);
  assert.match(p._pageHtml(), /Desk lamp is now a light[\s\S]*Changed[\s\S]*Change these yourself<[\s\S]*Turn or press: change[\s\S]*check-hand/);
  assert.equal(toasts[0].message, "Desk lamp is now a light");
  sent.length = 0;
  await toasts[0].undo();
  assert.equal(p._page.kind, "as-switch");
  assert.deepEqual([sent[0].type, sent[0].record], ["group_manager/show_as/start", "r1"]);
  assert.deepEqual([sent.at(-1).record, sent.at(-1).back], ["r1", true]);
  assert.equal(toasts[1].message, "Desk lamp is a switch again");
});

test("a place that changed or is refused is not saved, the others are, and it can try again", async () => {
  const { p, sent, toasts } = changing({ ...ANSWERS }, { [PATH]: { ...OLD, alias: "New name" } });
  p._visit("as-light", "switch.p1");
  p._pageHtml();
  await settled();
  await p._runChange(true);
  assert.equal(sent.some((m) => m[0] === "POST"), false);
  assert.equal(sent.some((m) => m.type === "lovelace/config/save"), true);
  assert.match(p._pageHtml(), /1 place did not change<[\s\S]*It changed a moment ago[\s\S]*Not changed[\s\S]*data-action="retry-change"/);
  assert.equal(toasts.length, 0);

  const refused = changing({ ...ANSWERS }, { [PATH]: OLD, fail: PATH });
  refused.p._visit("as-light", "switch.p1");
  refused.p._pageHtml();
  await settled();
  await refused.p._runChange(true);
  assert.match(refused.p._pageHtml(), /Message malformed/);
});

test("a review that is out of date changes nothing", async () => {
  const { p, sent } = changing({ ...ANSWERS });
  p._visit("as-light", "switch.p1");
  p._pageHtml();
  await settled();
  p._change.review.items.pop();
  await p._runChange(true);
  assert.equal(sent.some((m) => m.type?.endsWith("start")), false);
  assert.match(p._pageHtml(), /Something changed since you opened this page/);
});

test("back: the light stays while something uses it, and the page names it", async () => {
  const left = item("group", "g9", { name: "Evening lights", manual: true });
  const { p } = changing({ preview: review([left]), start: { record: "r1", items: [left] }, finish: { left: [left], kept_groups: [] } });
  p._visit("as-switch", "r1");
  p._pageHtml();
  await settled();
  assert.match(p._pageHtml(), /Do this first[\s\S]*Evening lights[\s\S]*Remove the light from this group/);
  await p._runChange(true);
  assert.match(p._pageHtml(), /The light is still in use[\s\S]*retry-change/);
});

test("a suggestion with lights and switches offers one group", () => {
  const p = suggesting([OUTDOOR]);
  p._data.controls = ["on", "off"].map((x) => ({ id: x, entity_id: `automation.${x}`, kind: "automation", name: x, certain: true, does: { "light.a": [], "switch.p1": [] } }));
  assert.match(p._suggestionHtml(OUTDOOR.id), /data-action="create-for" data-id="light\.a,switch\.p1,switch\.p2">Create one group</);
});

test("a light that is a switch: a bulb with a plug, and the protocol of the switch", () => {
  const p = panel([], { "light.relay": ["on", { friendly_name: "Relay" }], "switch.p1": ["on"], "light.a": ["on"], "light.b": ["on"] });
  p._hass.entities["light.relay"] = { platform: "switch_as_x", device_id: "switch.p1" };
  p._data.show_as = { switches: [], lights: [{ switch: "switch.p1", entity_id: "light.relay", record: "r" }] };
  const map = p._map();
  const card = p._cardHtml(map.all.get("light.relay"), null, null);
  assert.match(card, /class="what" role="img" aria-label="Switch as light"[\s\S]*scale\(\.62\)[\s\S]*aria-label="Zigbee"/);
  assert.doesNotMatch(card, /switch_as_x/);
  assert.doesNotMatch(p._cardHtml(map.all.get("light.a"), null, null), /scale\(/);
  assert.match(p._lightHtml("light.relay"), /Zigbee · Switch as light/);
  assert.match(p._memberRow({ ...member("light.relay"), protocol: "zigbee" }), /Zigbee · Switch as light/);
  // no native Zigbee group can contain it
  assert.equal(p._facts(["light.relay", "light.a"], "light").advice, null);
  p._search = "switch as light";
  assert.deepEqual(names(p._shown(map, "light")), ["Relay"]);
});

// ---- a group where its members are used now ----

const LAMPS = helper("Lamps", ["light.a", "light.b"]);
const lamps = (uses) => suggestion("Lamps", ["light.a", "light.b"], uses, { existing: LAMPS.id });
const pick = (id, extra = {}) => ({ id, selected: true, mode: "all", actions: 2, places: 1, notes: [], brightness: null, lights: ["a", "b"], extra: [], ...extra });
const use = (key, extra = {}) => ({ kind: "automation", key, name: key, url: `/config/automation/edit/${key}`, change: true, left: [], choices: [pick(`automation:${key}#all`)], before: { id: key, a: 1 }, after: { id: key, a: 2 }, ...extra });
// change follows the selection, as in the backend
function using(items, api, back = []) {
  const answer = ({ selected }) => ({
    items: items.map((i) => {
      const choices = i.choices.map((x) => ({ ...x, selected: selected ? selected.includes(x.id) : x.selected }));
      const change = choices.some((x) => x.selected);
      return { ...i, choices, change, before: change ? i.before : null, after: change ? i.after : null };
    }),
    back, names: {},
  });
  const x = changing({ "group_manager/use_group/preview": answer, "group_manager/use_group/start": answer, "lovelace/config": { views: [1] }, "lovelace/config/save": null }, api);
  x.p._data.groups = [LAMPS];
  x.p._data.suggestions = [lamps(["automation.on", "automation.off"])];
  return x;
}
const stored = () => ({ "config/automation/config/on": { a: 1, id: "on" }, "config/automation/config/off": { id: "off", a: 1 } });
const posts = (sent) => sent.filter((m) => m[0] === "POST").map((m) => m[2]);
async function opened(...args) {
  const x = using(...args);
  x.p._visit("use-group", LAMPS.id);
  x.p._pageHtml();
  await settled();
  return x;
}
const ONE = use("off", { choices: [pick("automation:off#some", { selected: false, mode: "some", lights: ["Tree"], extra: ["Door"] })] });
const TILES = { kind: "dashboard", key: "", name: "Home", url: "/lovelace", left: [], before: { views: [1] }, after: { views: [2] },
  choices: [0, 1].map((n) => ({ id: `dashboard:#${n}`, selected: false, card: "tile", title: n ? "" : "My lamp", view: "Hall", removed: !!n, lights: ["Tree"], extra: ["Door"] })) };
const WHEEL_USE = { kind: "bilresa", key: "s1", name: "Wheel · CH 1", url: "/ikea-bilresa", left: ["by_hand"], change: false, before: null, after: null, choices: [], steps: [{ place: "target", old: "light.a", new: "light.lamps" }] };

test("a brightness for only some of the lights: the suggestion says it", () => {
  const p = suggesting([OUTDOOR]);
  assert.doesNotMatch(p._suggestionHtml(OUTDOOR.id), /brightness/);
  p._data.suggestions = [{ ...OUTDOOR, uses: [{ ...OUTDOOR.uses[0], brightness: "45%" }, OUTDOOR.uses[1]] }];
  assert.match(p._suggestionHtml(OUTDOOR.id), /on turns on some of the lights with 45% brightness\. With a group, all lights get it/);
});

test("the page of a group offers to use it, until nothing switches the members separately", () => {
  const { p } = using([]);
  assert.match(p._detailHtml(LAMPS.id), /2 automations control these lights without this group[\s\S]*data-kind="use-group" data-id="helper:Lamps"/);
  p._data.suggestions[0].dismissed = true;
  const html = p._detailHtml(LAMPS.id);
  assert.doesNotMatch(html, /without this group/);
  assert.match(html, /data-kind="use-group" data-id="helper:Lamps">Change where it is used/);
});

test("a remote that controls the native group directly: nothing to change", async () => {
  const remote = { ...use("STYRBAR"), kind: "remote", key: "d", choices: [], left: ["device"] };
  const { p } = await opened([remote], stored());
  assert.match(p._pageHtml(), /Works without a change<[\s\S]*Keep this connection[\s\S]*STYRBAR/);
  assert.doesNotMatch(p._pageHtml(), /Change these yourself|only one time/);
  const { p: both } = await opened([remote, WHEEL_USE], stored());
  assert.match(both._pageHtml(), /Works without a change<[\s\S]*STYRBAR[\s\S]*Change these yourself<[\s\S]*Wheel · CH 1/);
  assert.equal(both._pageHtml().match(/class="member"[^>]*>(?:(?!class="member")[\s\S])*?STYRBAR</g).length, 1); // one row
});

test("the choices: only the safe ones are selected, and each says what then follows", async () => {
  const left = { ...use("odd"), choices: [], left: ["apart"] };
  const { p, sent } = await opened([use("on", { choices: [pick("automation:on#all", { notes: ["brightness"], brightness: "45%" })] }), ONE, TILES, WHEEL_USE, left], stored());
  assert.deepEqual(p._title(), ["Group", "Lamps", "Where it is used"]);
  let html = p._pageHtml();
  assert.match(html, /automation:on#all" checked[\s\S]*controls all lights of the group[\s\S]*1 action for the group replaces 2 actions[\s\S]*45% brightness/);
  assert.match(html, /automation:off#some" >[\s\S]*controls only Tree[\s\S]*Then it also controls Door/);
  assert.match(html, /Dashboards<[\s\S]*Hall › Tile card: Tree[\s\S]*all 2 lights[\s\S]*keeps its name, My lamp[\s\S]*This card goes away/);
  assert.match(html, /Change these yourself<[\s\S]*Wheel · CH 1[\s\S]*Turn or press: change[\s\S]*light\.lamps[\s\S]*odd[\s\S]*another action is between[\s\S]*only one time/);
  await p._pickUse(["dashboard:#0"], true);
  assert.deepEqual(sent.at(-1).selected, ["automation:on#all", "dashboard:#0"]);
  html = p._pageHtml();
  assert.match(html, /dashboard:#0" checked/);
  assert.match(html, /class="actions foot"><p>1 automation and 1 dashboard will change\. Some of them control only a part of the group now\. They will then control all 2 lights/);
  await p._pickUse(["automation:on#all", "dashboard:#0"], false);
  assert.match(p._pageHtml(), /data-action="run-use" disabled/);
});

test("only the last answer counts when the user selects fast", async () => {
  const { p } = await opened([use("on"), ONE], stored());
  const real = p._useSend.bind(p);
  let slow;
  p._useSend = (step, m) => (slow ? real(step, m) : new Promise((done) => (slow = () => done(real(step, { ...m, selected: [] })))));
  const first = p._pickUse(["automation:off#some"], true);
  await p._pickUse(["automation:on#all"], false);
  slow();
  await first;
  assert.deepEqual(p._change.review.items.map((i) => i.change), [false, true]);
});

test("the group is used: saved through the editor, then undo", async () => {
  const items = [use("on"), use("off"), TILES, WHEEL_USE];
  const api = stored();
  const { p, sent, toasts } = await opened(items, api);
  assert.equal(posts(sent).length, 0);
  await p._pickUse(["dashboard:#0"], true);
  await p._runUse(p._change);
  assert.deepEqual(posts(sent), [items[0].after, items[1].after]);
  assert.deepEqual(sent.find((m) => m.type === "lovelace/config/save").config, TILES.after);
  assert.equal(toasts[0].message, "Lamps is now used in 2 automations and 1 dashboard");
  assert.match(p._pageHtml(), /now used in 2 automations[\s\S]*Changed[\s\S]*data-action="undo-use"/);
  // somebody changed one of them since then: it stays
  api["config/automation/config/on"] = items[0].after;
  api["config/automation/config/off"] = { id: "off", a: 3 };
  sent.length = 0;
  await toasts[0].undo();
  assert.deepEqual(posts(sent), [items[0].before]);
  assert.match(p._pageHtml(), /Could not undo 2 changes[\s\S]*Undone[\s\S]*Not undone/);
});

test("the group is not used where something changed since the preview", async () => {
  const { p, sent } = await opened([use("on"), use("off")], { ...stored(), "config/automation/config/on": { id: "on", a: 9 } });
  await p._runUse(p._change);
  assert.deepEqual(posts(sent).map((x) => x.id), ["off"]);
  assert.match(p._pageHtml(), /1 place did not change[\s\S]*data-action="reload-use"/);

  const items = [use("on"), use("off")];
  const late = await opened(items, stored());
  items.pop();
  await late.p._runUse(late.p._change);
  assert.equal(posts(late.sent).length, 0);
  assert.equal(late.sent.some((m) => m.type?.endsWith("start")), false);
  assert.match(late.p._pageHtml(), /Something changed since you opened this page/);
});

test("one place goes back to the separate lights; a changed one only names the reason", async () => {
  const back = { kind: "automation", key: "on", name: "Evening", url: null, ready: true, before: { id: "on", a: 1 }, after: { id: "on", a: 0 } };
  const { p, sent, toasts } = await opened([], stored(), [back, { ...back, key: "x", name: "Night", ready: false, before: null, after: null }]);
  assert.match(p._pageHtml(), /Uses the group now<[\s\S]*Evening[\s\S]*data-action="use-back" data-id="automation:on"[\s\S]*Night[\s\S]*Change it yourself/);
  p._ask = (q, act) => Object.assign(p, { asked: q, act });
  p._askBack("automation:x");
  assert.equal(p.asked, undefined);
  p._askBack("automation:on");
  assert.equal(p.asked.title, "Change Evening back?");
  assert.match(p.asked.lines[0].html, /<del>- a: 1<\/del><ins>\+ a: 0<\/ins>/);
  await p.act();
  assert.deepEqual(posts(sent), [back.after]);
  assert.equal(toasts[0].message, "Evening uses the separate lights again");
});

test("Show changes: the lines before and after, with names in place of registry ids", async () => {
  const before = { id: "on", alias: "On", x: [1, 2, 3, 4, 5], actions: [{ type: "turn_on", entity_id: "f".repeat(32) }, { action: "light.turn_on", target: { entity_id: "light.b" }, data: {} }], mode: "single" };
  const after = { ...before, actions: [{ action: "light.turn_on", target: { entity_id: "light.lamps" } }] };
  const { p } = await opened([use("on", { before, after })], stored());
  p._change.review.names = { ["f".repeat(32)]: "light.a" };
  assert.match(p._pageHtml(), /aria-expanded="false">Show changes/);
  p._change.open.add("use:automation:on");
  const text = p._pageHtml().match(/<pre[\s\S]*<\/pre>/)[0].replace(/<\/(del|ins|span)>/g, "\n").replace(/<[^>]*>/g, "");
  assert.deepEqual(text.trimEnd().split("\n"), [
    "…", "    - 4", "    - 5", "  actions:", "-   - type: turn_on", "-     entity_id: light.a", "    - action: light.turn_on", "      target:",
    "-       entity_id: light.b", "-     data: {}", "+       entity_id: light.lamps", "  mode: single",
  ]);
});

test("Show changes is also there before a switch becomes a light", async () => {
  const { p } = changing({ ...ANSWERS, preview: { ...review([{ ...EVENING, before: OLD, after: NEW }]), names: {} } });
  p._visit("as-light", "switch.p1");
  p._pageHtml();
  await settled();
  p._change.open.add("use:automation:evening");
  assert.match(p._pageHtml(), /<del>- {3}- action: switch\.turn_on<\/del><ins>\+ {3}- action: light\.turn_on<\/ins>/);
});

test("after Create: the preview, then Back to the group; nothing uses the lights: only the group", async () => {
  const { p, sent } = using([use("on"), use("off")], stored());
  Object.assign(p._data, { groups: [], suggestions: [{ ...lamps(["automation.on", "automation.off"]), existing: null, dismissed: true }] });
  const answer = p._hass.connection.sendMessagePromise;
  p._hass.connection.sendMessagePromise = async (m) => (m.type.endsWith("helper/create") ? { entry_id: "Lamps", id: "helper:Lamps" } : answer(m));
  p._renderForm = () => {};
  agree(p);
  p._edit(null, { name: "Lamps", entities: ["light.a", "light.b"] });
  await p._save();
  assert.deepEqual(p._page, { kind: "use-group", id: LAMPS.id });
  assert.match(p._pageHtml(), /Loading the group/);
  p._data = { ...p._data, groups: [LAMPS] };
  p._pending = null;
  p._pageHtml();
  await settled();
  assert.match(p._pageHtml(), /Lamps is created[\s\S]*This is a preview[\s\S]*Not now/);
  assert.equal(posts(sent).length, 0);
  p._back();
  assert.deepEqual(p._page, { kind: "group", id: LAMPS.id });

  p._edit(null, { name: "Lamps", entities: ["light.sofa"] });
  await p._save();
  assert.equal(p._page.kind, "group");
  // one light that an automation controls: also a preview
  p._data = { ...p._data, controls: [{ id: "x", kind: "automation", name: "X", does: { "light.sofa": [] }, triggers: [], buttons: [], certain: true }] };
  p._edit(null, { name: "Lamps", entities: ["light.sofa"] });
  await p._save();
  assert.equal(p._page.kind, "use-group");
});

test("automations that can use a group: also for a part of what they switch, not for other members", () => {
  const { p } = using([]);
  p._data.suggestions = [suggestion("", ["light.a", "light.b", "light.c"], ["automation.on"])];
  assert.match(p._detailHtml(LAMPS.id), /1 automation controls these lights without this group/);
  assert.equal(p._separate(["light.a", "light.desk"]), null);
  assert.equal(p._separate(["light.a"]), null);
});

// ---- areas ----

// a remote, its group, the lights in it, and an automation; only some of them have an area
function areas() {
  const group = helper("Lamps", ["light.a", "light.b"]);
  const p = panel([group], { "light.a": ["on"], "light.b": ["on"], "light.lamps": ["on"], "light.sofa": ["on"], "light.floor": ["on"], "switch.p1": ["on"], "switch.p2": ["on"], "automation.evening": ["on"] });
  Object.assign(p._hass, {
    areas: { kitchen: { name: "Kitchen" }, office: { name: "Office" } },
    entities: { ...p._hass.entities, "light.lamps": { platform: "group" }, "automation.evening": { platform: "automation" }, "switch.p2": { platform: "deconz", device_id: "switch.p1" } },
    devices: Object.fromEntries(["light.a", "light.b", "light.sofa", "light.floor", "switch.p1", "wheel"].map((id) => [id, { area_id: null }])),
  });
  const remote = control("Wheel", ["light.lamps"], { id: "wheel", kind: "bilresa", entity_id: null, buttons: ["Button 1"], device_id: "wheel" });
  p._data.controls = [remote, control("Evening", ["light.sofa", "light.floor"], { entity_id: "automation.evening" })];
  p.sent = [];
  p.toasts = [];
  p._hass.connection = { sendMessagePromise: async (m) => { if (m.device_id === p.broken) throw { message: "No access" }; p.sent.push(m); } };
  p._toast = (message, undo) => p.toasts.push({ message, undo });
  p._renderLive = () => {};
  return p;
}
const suggested = (p, key) => p._areaItem(key).suggested.map((s) => [s.area, s.sure, s.why]);

test("areas: what is connected gives the suggestion", () => {
  const p = areas();
  assert.deepEqual(suggested(p, "device:wheel"), []);
  p._hass.entities["light.lamps"].area_id = "kitchen";
  assert.deepEqual(suggested(p, "device:wheel"), [["kitchen", true, "It controls Lamps"]]);
  assert.match(suggested(p, "device:light.a")[0][2], /^It is in the group /);
  p._hass.entities["light.lamps"].area_id = null;
  p._hass.devices.wheel.area_id = "office";
  assert.deepEqual(suggested(p, "entity:light.lamps"), [["office", true, "Wheel controls it"]]);
  assert.deepEqual(suggested(p, "device:light.a"), [["office", true, "Wheel controls it"]]); // through the group
});

test("areas: a remote is where most of its lights are, also those in a group without an area", () => {
  const p = areas();
  p._data.controls[0].does = control("", ["light.lamps", "light.sofa", "light.floor"]).does;
  p._hass.devices["light.a"].area_id = "kitchen";
  p._hass.devices["light.sofa"].area_id = "office";
  assert.deepEqual(suggested(p, "device:wheel").map(([a, sure]) => [a, sure]), [["kitchen", false], ["office", false]]);
  p._hass.devices["light.floor"].area_id = "office";
  assert.deepEqual(suggested(p, "device:wheel").map(([a, sure]) => [a, sure]), [["office", true], ["kitchen", false]]);
});

test("areas: an automation gets an area from its lights; its lights from it only as a guess", () => {
  const p = areas();
  p._hass.devices["light.sofa"].area_id = "office";
  assert.equal(suggested(p, "entity:automation.evening")[0][1], true);
  assert.deepEqual(suggested(p, "device:light.floor").map(([a, sure]) => [a, sure]), [["office", false]]);
  p._data.controls[1].certain = false; // a template can select other lights
  assert.equal(suggested(p, "entity:automation.evening")[0][1], false);
  // the first list: an area has remotes and automations together, the remotes first
  p._hass.entities["automation.evening"].area_id = "office";
  p._hass.devices.wheel.area_id = "office";
  assert.deepEqual(p._map().controls.map((n) => [n.section, n.name]), [["Office", "Wheel"], ["Office", "Evening"]]);
});

test("areas: the device has the area, but an entity with its own area keeps it there", () => {
  const p = areas();
  assert.equal(p._areaPlace("light.a").key, "device:light.a");
  assert.equal(p._areaPlace("light.lamps").key, "entity:light.lamps");
  assert.equal(p._areaPlace("switch.unknown"), null);
  p._hass.entities["light.a"].area_id = "office";
  assert.deepEqual([p._areaPlace("light.a").key, p._areaPlace("light.a").set], ["entity:light.a", "office"]);
  // two switches of one device are one item
  assert.deepEqual(p._areaItems().filter((x) => x.device_id === "switch.p1").map((x) => x.entities), [["switch.p1", "switch.p2"]]);
  // a ZHA group is in the device of the coordinator: never move that one
  p._data.groups[0].source = "zha";
  p._hass.entities["light.lamps"].device_id = "wheel";
  p._indexed = null;
  assert.equal(p._areaPlace("light.lamps").key, "entity:light.lamps");
});

test("areas: set one, and undo", async () => {
  const p = areas();
  await p._setAreas([{ ...p._areaItem("device:wheel"), to: "kitchen" }]);
  assert.deepEqual(p.sent, [{ type: "config/device_registry/update", device_id: "wheel", area_id: "kitchen" }]);
  assert.equal(p.toasts[0].message, "Wheel moved to Kitchen");
  await p.toasts[0].undo();
  assert.equal(p.sent[1].area_id, null);
  assert.equal(p.toasts[1].message, "Change undone");
});

test("the bar of a selected item has the same first line as its page, with the links", () => {
  const p = areas();
  p._hass.entities["light.lamps"].area_id = "kitchen";
  const line = (html) => html.match(/<div class="muted meta">[\s\S]*?<\/div>/)[0];
  const bar = (key) => ((p._sel = key), line(p._barHtml(p._map())));
  const group = bar("helper:Lamps");
  assert.match(group, /data-action="more-info" data-entity="light\.lamps">light\.lamps<\/button> · <button class="link" data-action="area"[^>]*>Kitchen<\/button> · Home Assistant group/);
  assert.equal(group, line(p._detailHtml("helper:Lamps")));
  assert.equal(bar("light.a"), line(p._lightHtml("light.a")));
  const wheel = p._controlNodes().find((n) => n.key === "wheel");
  assert.equal(bar("wheel"), line(p._remoteHtml(wheel)));
  const auto = p._controlNodes().find((n) => n.name === "Evening");
  assert.match(bar(auto.key), /data-entity="automation\.evening"[\s\S]*Automation</);
});

test("a group with groups in it links to them, in the bar and on its page", () => {
  const mix = helper("Mix", ["light.counter", "light.desk"]);
  const p = panel([COUNTER, mix], { "light.a": ON, "light.desk": ON, "light.counter": ON });
  const link = /· Contains <button class="link" data-action="open" data-kind="group" data-id="[^"]*">Counter<\/button><\/div>/;
  p._sel = mix.id;
  assert.match(p._barHtml(p._map()), link);
  assert.match(p._detailHtml(mix.id), link);
  assert.doesNotMatch(p._detailHtml(COUNTER.id), /Contains/);
});

test("an integration without a title shows a name that people can read", () => {
  const p = panel();
  assert.deepEqual([p._protocolLabel("room_climate"), p._connectionOf("room_climate").label, p._protocolLabel("zigbee")], ["Room climate", "Room climate", "Zigbee"]);
  p._hass.localize = (key) => (key === "component.room_climate.title" ? "Room Climate" : "");
  assert.equal(p._protocolLabel("room_climate"), "Room Climate");
});

test("areas: the full device, which is the default, or only this entity", () => {
  const p = areas();
  p._hass.devices["light.a"].name = "Power strip";
  p._hass.entities["light.a"].platform = "deconz";
  p._ask = (q) => (p.asked = q);
  p._askArea("device:light.a", "light.a");
  assert.doesNotMatch(p.asked.body, /data-scope/); // the device has only this entity
  p._hass.entities["sensor.power"] = { platform: "zha", device_id: "light.a" };
  p._askArea("device:light.a", "light.a");
  assert.match(p.asked.body, /class="on" data-scope="device" aria-pressed="true"><span>Device: Power strip<\/span>[^>]*>Zigbee · deCONZ<\/span>[^>]*>All entities of the device<[\s\S]*data-scope="entity" aria-pressed="false"><span>Entity: [^<]*<\/span>[^>]*>Light<\/span>[^>]*>Only this entity</);
  assert.match(p.asked.update({ area: "kitchen", only: false })[0].html, /Power strip: No area → Kitchen/);
  assert.doesNotMatch(p.asked.update({ area: "kitchen", only: true })[0].html, /Power strip/);
  assert.deepEqual(p.asked.update({ area: "", only: false }), []);
});

test("areas: the page of an item suggests an area, or lets the user select one", () => {
  const p = areas();
  assert.match(p._lightHtml("light.a"), /This item has no area\.[\s\S]*Set area/);
  p._hass.entities["light.lamps"].area_id = "kitchen";
  assert.match(p._lightHtml("light.a"), /Is this in Kitchen\?[\s\S]*data-action="set-area" data-id="device:light.a"[^>]*data-area="kitchen">Set Kitchen</);
  const wheel = p._controlNodes().find((n) => n.key === "wheel");
  assert.match(p._remoteHtml(wheel), /Is this in Kitchen\?/);
  p._hass.devices.wheel.area_id = "office";
  assert.doesNotMatch(p._remoteHtml(wheel), /Is this in/);
  assert.match(p._remoteHtml(wheel), /data-action="area" data-id="device:wheel"[^>]*aria-label="Change area, now Office">Office</);
});

test("areas: many at once; only sure suggestions are selected, and what fails stays", async () => {
  const p = areas();
  p._hass.entities["light.lamps"].area_id = "kitchen";
  let l = p._areaLists();
  assert.deepEqual(l.setSuggested.map((x) => x.name).sort(), ["Wheel", p._name("light.a"), p._name("light.b")].sort());
  assert.deepEqual(l.free.map((x) => x.key).sort(), ["device:light.floor", "device:light.sofa", "entity:automation.evening"]);
  assert.deepEqual(l.others.map((x) => x.key), ["device:switch.p1"]);
  assert.match(p._areasSlot(), /data-kind="lights"[\s\S]*>Lights and switches<[\s\S]*>Set areas \(6\)</); // without the ones that nothing uses
  assert.match(p._areasHtml(), /Set areas of 3 items/);
  p._areas.to.set("device:light.b", "office");
  p.broken = "light.a";
  p._ask = (q, act) => Object.assign(p, { asked: q, act });
  p._askAreas("suggested");
  assert.deepEqual(p.sent, []);
  assert.equal(p.asked.title, "Set areas of 3 items?");
  assert.match(words(p.asked), /items? moves? to Kitchen[\s\S]*: No area → Kitchen[\s\S]*1 item moves to Office/);
  await p.act();
  assert.deepEqual(p.sent.map((m) => [m.device_id, m.area_id]).sort(), [["light.b", "office"], ["wheel", "kitchen"]]);
  assert.match(p._areasHtml(), /Could not set the area of 1 item[\s\S]*No access/);
  // the others: one area for lights and an automation together
  p.sent = [];
  p._pickAreas(["device:light.sofa", "entity:automation.evening", "device:switch.p1"], true);
  p._areas.bulk = "office";
  await p._saveAreas("bulk"); // the plug is not shown, so it does not change
  assert.deepEqual(p.sent.map((m) => m.entity_id || m.device_id).sort(), ["automation.evening", "light.sofa"]);
});

test("the start page: one block for each area with all types, and lines to other areas without a selection", () => {
  const p = areas();
  p._hass.devices.wheel.area_id = "kitchen";
  p._hass.entities["light.lamps"].area_id = "office";
  p._hass.devices["light.a"].area_id = "office";
  assert.deepEqual(p._areaBlocks(p._map()).map(([name, b]) => [name, names(b.control), names(b.group), b.light.map((n) => n.key)]), [
    ["Kitchen", ["Wheel"], [], []],
    ["Office", [], ["Lamps"], ["light.a"]],
    ["No area", ["Evening"], [], ["light.b", "light.floor", "light.sofa"]],
  ]);
  const html = p._colsHtml(p._map());
  assert.match(html, /<h2>Kitchen<\/h2><span class="muted">1 remote<[\s\S]*<h2>Office<\/h2><span class="muted">1 group · 1 light<[\s\S]*<h2>No area<\/h2><span class="muted">1 automation · 3 lights</);
  assert.ok(p._shownEdges(p._map()).some((e) => e.a === "wheel" && e.b === "helper:Lamps" && e.state === ""));
  p._sel = "wheel";
  p._viewed = "only"; // only the areas that it reaches
  assert.deepEqual(p._areaBlocks(p._map()).map(([name, b]) => [name, b.light.map((n) => n.key)]), [["Kitchen", []], ["Office", ["light.a"]], ["No area", ["light.b"]]]);
});

test("the lines: past the groups of the same area, not through another area", () => {
  const box = (area, col, y) => ({ area, col, x: col * 500, y, w: 280, h: 60 });
  const boxes = new Map([["auto", box(0, 0, 300)], ["g1", box(0, 1, 0)], ["lamp", box(0, 2, 300)], ["g2", box(1, 1, 400)], ["far", box(1, 2, 460)]]);
  const [same, other] = linePaths([{ a: "auto", b: "lamp", state: "" }, { a: "auto", b: "far", state: "" }], boxes).map((l) => l.d);
  assert.match(same, / 500 64 H780/); // directly below g1, although g2 is nearer
  assert.match(other, / 500 396 H780/); // between the two areas
});

test("the lines: behind the suggested group that can take them over, the others past it", () => {
  const box = (col, y, extra = {}) => ({ area: 0, col, x: col * 500, y, w: 280, h: 60, ...extra });
  const takes = (l) => l.a === "on" && l.b !== "other";
  const boxes = new Map([["on", box(0, 0)], ["off", box(0, 100)], ["idea", box(1, 0, { takes })], ["l1", box(2, 0)], ["l2", box(2, 100)], ["other", box(2, 200)]]);
  const link = (a, b, state = "dim") => ({ a, b, state, direct: true });
  const lines = linePaths([link("on", "l1"), link("on", "l2", "lit"), link("on", "other"), link("off", "l1")], boxes);
  // one line to the group, one to each member; it is lit if one of its connections is
  assert.deepEqual(lines.map((l) => l.cls), ["e direct lit", "e direct dim", "e direct lit", "e direct dim", "e direct dim"]);
  assert.match(lines[0].d, / 500 30$/);
  assert.match(lines[1].d, /^M780 27 /);
  assert.match(lines[2].d, /^M780 33 /);
  assert.match(lines[3].d, / 500 64 H780/);
  assert.match(lines[4].d, / 500 64 H780/);
});

test("each area has its own button for the others, also an area with only others", () => {
  const p = moving(panel([KITCHEN], { "light.a": ["on"], "light.lonely": ["on"], "light.shed": ["on"] }));
  p._hass.areas.shed = { name: "Shed" };
  p._hass.entities["light.shed"] = { platform: "x", area_id: "shed" };
  let html = p._colsHtml(p._map());
  assert.match(html, /<h2>Shed<[\s\S]*data-id="Shed" aria-expanded="false"[^>]*>Show 1 other<[\s\S]*<h2>No area<[\s\S]*data-id="No area"/);
  p._go(() => (p._othersToo = ["Shed"]));
  html = p._colsHtml(p._map());
  assert.match(html, /Hide 1 other<[\s\S]*data-key="light.shed"/);
  assert.doesNotMatch(html, /data-key="light.lonely"/);
  p._show({ ...p._entry, others: true }); // an entry of an older version
  assert.deepEqual(p._othersToo, []);
});

test("the others are sorted: lights, switches, what belongs to a remote, and what is unavailable", () => {
  const p = panel([KITCHEN], { "light.a": ["on"], "light.lonely": ["on"], "switch.pump": ["off"], "switch.wheel_1": ["on"], "switch.wheel_2": ["unavailable"], "light.dead": ["unavailable"] });
  for (const id of ["switch.wheel_1", "switch.wheel_2"]) p._hass.entities[id] = { platform: "x", device_id: "wheel" };
  p._data.controls = [control("Wheel", ["light.a"], { id: "r1", kind: "bilresa", entity_id: null, device_id: "wheel", buttons: ["Press"] })];
  assert.deepEqual(p._sorted(p._others(p._map())).map(([title, nodes]) => [title, nodes.map((n) => n.key)]), [
    ["Lights", ["light.lonely"]],
    ["Switches", ["switch.pump"]],
    ["From remotes", ["switch.wheel_1"]],
    ["Unavailable", ["light.dead", "switch.wheel_2"]],
  ]);
  p._othersToo = ["No area"];
  const html = p._colsHtml(p._map());
  assert.match(html, /Lights \(1\)<[\s\S]*Switches \(1\)<[\s\S]*From remotes \(1\)<[\s\S]*Unavailable \(2\)</);
  p._hass.states["switch.pump"].state = "unavailable"; // no empty list
  assert.doesNotMatch(p._colsHtml(p._map()), /Switches \(/);
});

test("a selected light or switch: once on the page, with a button that adds it to a group", () => {
  const p = moving(panel([KITCHEN], { "light.a": ["on"], "light.lonely": ["on"], "switch.pump": ["off"] }));
  const times = (id) => p._colsHtml(p._map()).split(`data-key="${id}"`).length - 1;
  p._othersToo = ["No area"];
  p._sel = "switch.pump";
  assert.equal(times("switch.pump"), 1);
  assert.match(p._barHtml(p._map()), /Not connected to anything\.[\s\S]*data-kind="add-to" data-id="\|switch\.pump">Add to group</);
  p._othersToo = []; // hidden again: the selected one stays on the page
  assert.equal(times("switch.pump"), 1);
  p._viewed = "only";
  assert.equal(times("switch.pump"), 1);
  p._sel = "light.a";
  assert.match(p._barHtml(p._map()), />Add to group</);
  p._sel = KITCHEN.id;
  assert.doesNotMatch(p._barHtml(p._map()), />Add to group</);
});

test("areas with connections between them are near each other; the ones without are last, then No area", () => {
  const many = (a, b, n) => Array.from({ length: n }, () => [a, b]);
  const areas = ["No area", "Attic", "Bath", "Hall", "Kitchen", "Living", "Zoo"];
  // the living room is between the kitchen and the hall; the bath has no connection to another area
  const links = [...many("Kitchen", "Living", 6), ...many("Hall", "Living", 3), ...many("Bath", "Bath", 9), ...many("Bath", "No area", 2)];
  assert.deepEqual(nearOrder(areas, links), ["Hall", "Living", "Kitchen", "Attic", "Bath", "Zoo", "No area"]);
  // the same for each order of the input
  assert.deepEqual(nearOrder([...areas].reverse(), [...links].reverse()), nearOrder(areas, links));
  // two parts: the larger one first
  assert.deepEqual(nearOrder(areas, [...links, ["Attic", "Zoo"]]).slice(0, 5), ["Hall", "Living", "Kitchen", "Attic", "Zoo"]);
  assert.deepEqual(nearOrder([], []), []);
});

test("only connected: a type with nothing in it has no empty block", () => {
  const p = panel([], { "light.a": ON });
  p._sel = "light.a";
  p._viewed = "only";
  assert.doesNotMatch(p._colsHtml(p._map()), /No groups\.|No remote or automation found\./);
});

test("a selection does not move the areas", () => {
  const p = areas();
  Object.assign(p._hass.areas, { attic: { name: "Attic" }, hall: { name: "Hall" } });
  p._hass.devices.wheel.area_id = "office";
  p._hass.entities["light.lamps"].area_id = "attic";
  p._hass.devices["light.sofa"].area_id = "hall";
  const order = () => p._areaBlocks(p._map()).map(([name]) => name);
  assert.deepEqual(order(), ["Attic", "Office", "Hall", "No area"]);
  p._sel = "wheel";
  p._viewed = "only";
  assert.deepEqual(order(), ["Attic", "Office", "No area"]);
});

// ---- add lights to a group, and keep a hybrid group together ----

const FOLLOW = suggestion("", ["switch.p1", "switch.p2"], ["automation.on", "automation.off"], {
  id: "follow:light.counter:switch.p1,switch.p2",
  follow: { leader: "light.counter", name: "Counter", replaces: ["automation.off", "automation.on"], missing: ["light.gone"] },
});
const DIMMER = control("Dimmer", ["light.counter"], { id: "deconz:1", kind: "deconz", entity_id: null, buttons: ["On button"], does: { "light.counter": [{ part: "On button", press: "press", does: ["on"] }] } });
const PART_USE = use("cook", { choices: [pick("automation:cook#all", { lights: ["Counter"] })] });
const LEFT_USE = { ...use("Dimmer"), kind: "remote", key: "d", choices: [], left: ["device"], change: false };
const SHOW = item("automation", "evening", { change: true, before: { id: "evening", a: 1 }, after: { id: "evening", a: 2 } });
// answers of the backend for the whole way; fail: the type of a command that fails once
function adding({ groups = [COUNTER], links = {}, fail = "", api = {}, cards = () => [] } = {}) {
  // without a part: only the cards of the added lights
  const uses = ({ selected, part, add }) =>
    add && !part ? { items: cards(selected), back: [], names: {} } : { items: [{ ...PART_USE, change: !selected || selected.length > 0 }, LEFT_USE, ...cards(selected)], back: [], names: {} };
  const back = { ...SHOW, before: SHOW.after, after: SHOW.before };
  const x = changing(
    {
      preview: { ...review([SHOW]), names: {} },
      start: (m) => ({ record: "r", lights: { "switch.p1": "light.p1", "switch.p2": "light.p2" }, items: [m.record ? back : SHOW] }),
      finish: { left: [], kept_groups: [] },
      "group_manager/use_group/preview": uses,
      "group_manager/use_group/start": uses,
      "group_manager/helper/create": { entry_id: "new", id: "own:new" },
      "group_manager/helper/change": (m) => (m.entry_id === "n1" ? { entry_id: "h2", id: "helper:h2" } : { entry_id: "n1", id: "own:n1" }),
    },
    { "config/automation/config/evening": SHOW.before, "config/automation/config/cook": PART_USE.before, ...api },
  );
  const { p, sent } = x;
  p._data = { ...p._data, groups, links, controls: [DIMMER], suggestions: [FOLLOW] };
  p._hass.states["light.counter"] = { entity_id: "light.counter", state: "on", attributes: { friendly_name: "Counter" } };
  p._hass.callService = async (...args) => sent.push(["service", ...args]);
  const real = p._hass.connection.sendMessagePromise;
  p._hass.connection.sendMessagePromise = async (m) => {
    if (m.type !== fail) return real(m);
    fail = "";
    throw { message: "No connection" };
  };
  p._ask = (q, act) => Object.assign(p, { asked: q, act });
  return x;
}
async function added(id, options) {
  const x = adding(options);
  x.p._visit("add-to", id);
  x.p._pageHtml();
  await settled();
  return x;
}
const WHOLE = "light.counter|switch.p1,switch.p2";
const types = (sent) => sent.map((m) => (Array.isArray(m) ? m.slice(0, 3).join(" ") : m.type.replace("group_manager/", "")));

test("delete a hybrid group: its native group takes its place first, and the automations from before", async () => {
  const mix = helper("Mix", ["light.counter", "light.desk"]);
  const start = async (options = {}) => {
    const answer = (m) => ({ items: [{ ...PART_USE, change: !m.selected || m.selected.length > 0 }, LEFT_USE], back: [], off: ["automation.evening"], names: {} });
    const x = adding({
      groups: [COUNTER, mix],
      links: { [mix.id]: { enabled: true, leaders: ["light.counter"], chosen: false } },
      ...options,
    });
    x.p._useSend = async (step, m) => (x.sent.push({ type: `group_manager/use_group/${step}`, ...m }), answer(m));
    x.p._page = { kind: "group", id: mix.id };
    await x.p._onClick({ target: { closest: () => ({ dataset: { action: "delete", id: mix.id } }) }, preventDefault() {} });
    assert.deepEqual(x.p._page, { kind: "delete-group", id: mix.id });
    x.p._pageHtml();
    await settled();
    return x;
  };
  const { p, sent } = await start();
  assert.equal(sent.find((m) => m.type?.endsWith("use_group/preview")).to, "light.counter");
  const html = p._pageHtml();
  assert.match(html, /Delete Mix<[\s\S]*Will use Counter<[\s\S]*data-action="delete-use" data-id="automation:cook#all" checked[\s\S]*Where it controls Mix[\s\S]*data-action="delete-on" data-id="automation.evening" checked[\s\S]*Change these yourself<[\s\S]*Dimmer/);
  sent.length = 0;
  assert.match(html, /<p>Mix is deleted\. Its members stay\. 1 place will use Counter\. 1 automation will be turned on\. You cannot undo this\.</);
  await p._runDelete(p._change);
  const done = types(sent);
  const at = (what) => done.findIndex((t) => t.includes(what));
  assert.ok(at("use_group/start") >= 0 && at("use_group/start") < at("turn_on") && at("turn_on") < at("helper/delete"), done.join());

  // a place that fails: the group stays
  const bad = await start();
  bad.p._saveItem = async () => {
    throw { message: "No connection" };
  };
  await bad.p._runDelete(bad.p._change);
  assert.equal(types(bad.sent).some((t) => t.includes("helper/delete") || t.includes("turn_on")), false);
  assert.match(bad.p._pageHtml(), /1 place did not change, so the group stays[\s\S]*Delete group</);

  // no native group in it: only the question
  const { p: plain } = adding({ groups: [KITCHEN] });
  assert.equal(plain._nativePart(KITCHEN), null);
});

test("lights that follow a group: the suggestion is to add them to it", () => {
  const { p } = adding();
  const card = p._ideaHtml(FOLLOW);
  assert.match(card, /2 switches follow Counter<[\s\S]*Through 2 automations[\s\S]*data-kind="add-to" data-id="light\.counter\|switch\.p1,switch\.p2">Add to Counter</);
  assert.doesNotMatch(card, /create-suggested/);
  const html = p._suggestionHtml(FOLLOW.id);
  assert.match(html, /2 automations make these switches follow Counter[\s\S]*btn accent" data-action="open" data-kind="add-to"/);
  assert.doesNotMatch(html, /create-suggested/);
  // a hybrid group that Counter leads is there already: add them to that one
  const hybrid = helper("Mix", ["light.counter", "light.desk"]);
  p._data.groups = [COUNTER, hybrid];
  p._data.links = { [hybrid.id]: { enabled: true, leaders: ["light.counter"], chosen: false } };
  assert.equal(p._fits(FOLLOW).target, "light.mix");
});

test("other suggestions that fit a group: it is in the set, all its lights are, or it has the same buttons", () => {
  const fits = (ids, groups, extra = {}) => {
    const p = suggesting([], groups);
    return p._fits(suggestion("", ids, ["automation.on"], extra));
  };
  const pair = helper("Pair", ["light.a", "light.b"]);
  assert.deepEqual(fits(["light.counter", "light.desk"], [COUNTER]), { target: "light.counter", ids: ["light.desk"] });
  assert.deepEqual(fits(["light.a", "light.b", "light.desk"], [pair]), { target: "light.pair", ids: ["light.desk"] });
  assert.equal(fits(["light.a", "light.desk"], [pair]), null);
  assert.equal(fits(["light.counter", "light.pair", "light.desk"], [COUNTER, pair]), null); // two groups
  assert.equal(fits(["light.a", "light.b"], [pair], { existing: pair.id }), null);
  assert.equal(fits(["light.a", "light.b", "light.desk"], [{ ...pair, warnings: ["other_members"] }]), null);
  // the group that can be edited comes first
  const native2 = native("Two", ["light.a", "light.b"]);
  assert.equal(fits(["light.a", "light.b", "light.desk"], [native2, pair]).target, "light.pair");
  const p = suggesting([], [pair]);
  const does = [{ part: "On button", press: "press", does: ["on"] }];
  p._data.controls = [{ ...DIMMER, does: { "light.pair": does, "light.desk": does, "light.sofa": [{ ...does[0], press: "hold" }] } }];
  const direct = (id) => p._fits(suggestion("", [id], [], { remote: true, by: ["Dimmer"] }));
  assert.deepEqual(direct("light.desk"), { target: "light.pair", ids: ["light.desk"] });
  assert.equal(direct("light.sofa"), null);
  const html = p._suggestionHtml.call(Object.assign(p, { _suggestion: () => suggestion("Trio", ["light.a", "light.b", "light.desk"], ["automation.on"]) }), "x");
  assert.match(html, /Pair fits[\s\S]*btn outlined" data-action="create-suggested"[^>]*>Create new group[\s\S]*btn accent"[^>]*>Add to Pair</);
});

test("the preview: a new group around a native one, with each step, and nothing is changed", async () => {
  const { p, sent } = await added(WHOLE);
  assert.deepEqual(types(sent), ["use_group/preview"]);
  const asked = sent.find((m) => m.type.endsWith("use_group/preview"));
  assert.deepEqual([asked.group, asked.part, asked.name, asked.domain, asked.skip], ["", "light.counter", "Counter all", "light", FOLLOW.follow.replaces]);
  const html = p._pageHtml();
  assert.match(html, /Add 2 switches to Counter</);
  assert.match(html, /Counter is a native group, so it can contain only lights of its own Zigbee network\. Group Manager makes a new group with Counter and Desk lamp and Pump in it/);
  assert.match(html, /data-add="name" required value="Counter all"[\s\S]*Hybrid · 3 commands[\s\S]*Native part: one command[\s\S]*New: only on and off/);
  assert.match(html, /data-action="add-keep" data-id="" checked[\s\S]*Necessary for Dimmer[\s\S]*only while Group Manager is installed/);
  assert.match(html, /data-action="add-off" data-id="automation\.off" checked[\s\S]*light\.gone does not exist any more/);
  assert.match(html, /Will use the new group<[\s\S]*data-id="automation:cook#all" checked[\s\S]*Works without a change<[\s\S]*Dimmer/);
  assert.match(html, /<p>1 group will be created\. 1 place will change\. 2 automations will be turned off, not deleted\. You can undo this/);
  assert.doesNotMatch(html, /Change these yourself/);
  // a screen does not follow the link: the user changes it
  const items = p._change.use.items;
  p._change.use.items = [...items, { ...WHEEL_USE }];
  assert.match(p._pageHtml(), /Works without a change<[\s\S]*Dimmer[\s\S]*Change these yourself<[\s\S]*Wheel · CH 1[\s\S]*Turn or press: change/);
  p._change.use.items = items;
  // without the link, the automations are still necessary. The remote keeps its direct connection
  p._change.keep = false;
  p._change.off = new Set();
  const without = p._pageHtml();
  assert.match(without, /data-action="add-off" data-id="automation\.off"\s+disabled>[\s\S]*Only possible if/);
  assert.match(without, /Controls only Counter<[\s\S]*select Keep the lights together[\s\S]*Dimmer/);
  assert.doesNotMatch(without, /Change these yourself/);
  p._change.name = " ";
  sent.length = 0;
  await p._startAdd(p._change);
  assert.equal(sent.length, 0);
  assert.match(p._pageHtml(), /Enter a name for the group/);
});

test("the whole way, in order, and all of it back", async () => {
  const api = {};
  const { p, sent, toasts } = await added(WHOLE, { api });
  sent.length = 0;
  await p._runAdd(p._change);
  assert.equal(p._change.error, "");
  assert.deepEqual(types(sent), [
    "use_group/preview", "helper/create", "link/set", "use_group/start", "GET config/automation/config/cook ", "POST config/automation/config/cook [object Object]", "service automation turn_off",
  ]);
  const by = (type) => sent.find((m) => m.type === `group_manager/${type}`);
  assert.deepEqual([by("helper/create").entities, by("helper/create").domain], [["light.counter", "switch.p1", "switch.p2"], "light"]);
  assert.deepEqual(by("link/set"), { type: "group_manager/link/set", group: "own:new", enabled: true });
  assert.deepEqual([by("use_group/start").group, by("use_group/start").part, by("use_group/start").selected], ["own:new", "light.counter", ["automation:cook#all"]]);
  assert.equal(toasts[0].message, "2 switches added to Counter all");
  assert.match(p._pageHtml(), /Counter all now controls all of them[\s\S]*data-action="undo-add"/);

  sent.length = 0;
  p._hass.callApi = async (method, path, body) => (method === "GET" ? structuredClone(PART_USE.after) : sent.push([method, path, body]));
  await toasts[0].undo();
  assert.equal(p._change.error, "");
  assert.deepEqual(types(sent), ["service automation turn_on", "POST config/automation/config/cook [object Object]", "helper/delete"]);
  assert.deepEqual(posts(sent), [PART_USE.before]);
  assert.match(p._pageHtml(), /Change undone[\s\S]*Everything is as before/);
});

test("a hybrid group with only a native group in it: one entity ID for all, also after the lights change", async () => {
  const { p, sent, toasts } = await added("light.counter|only");
  assert.match(p._detailHtml(COUNTER.id), /data-kind="add-to" data-id="light\.counter\|only">Create hybrid group</);
  const html = p._pageHtml();
  assert.match(html, /Create a hybrid group for Counter<[\s\S]*you change only the group[\s\S]*value="Counter"[\s\S]*light\.group_counter[\s\S]*Hybrid · 1 command/);
  assert.match(html, /Works without a change<[\s\S]*Keep this connection[\s\S]*Dimmer/);
  assert.doesNotMatch(html, /add-keep|add-off|Change these yourself/);
  assert.deepEqual(p._title(), ["Group", "Counter", "Create hybrid group"]);
  sent.length = 0;
  await p._runAdd(p._change);
  assert.equal(p._change.error, "");
  const create = sent.find((m) => m.type === "group_manager/helper/create");
  assert.deepEqual([create.name, create.entities], ["Counter", ["light.counter"]]);
  assert.ok(types(sent).includes("use_group/start") && !types(sent).includes("link/set"));
  assert.equal(toasts[0].message, "Counter created");
  assert.match(p._pageHtml(), /Counter is ready[\s\S]*data-action="undo-add"/);
});

test("a screen still uses the native part of a hybrid group: the page of the hybrid group tells it", () => {
  const whole = { ...COUNTER, id: "own:whole", source: "own", name: "Counter", entity_id: "light.group_counter", editable: true, mechanism: "per_member", members: [{ entity_id: "light.counter", name: "Counter", protocol: "zigbee" }] };
  const p = panel([COUNTER, whole], { "light.a": ON, "light.counter": ON, "light.group_counter": ON });
  const mark = () => /Native group still used/.test(p._cardHtml(p._map().all.get(whole.id), null, null));
  // the remote is in the same network, and the other screen uses the hybrid group
  p._data = { ...p._data, controls: [{ ...control("Dimmer", ["light.counter"]), kind: "deconz" }], screens: [tessera("Hall", ["light.group_counter"])] };
  assert.equal(mark(), false);
  assert.doesNotMatch(p._detailHtml(whole.id), /still uses/);
  p._data = { ...p._data, screens: [tessera("Hall", ["light.counter"])] };
  assert.equal(mark(), true);
  assert.match(p._detailHtml(whole.id), /Something still uses the native group<[\s\S]*Hall uses light\.counter and not this hybrid group[\s\S]*change it only one time[\s\S]*data-kind="use-group" data-id="own:whole">Show what to change<[\s\S]*data-action="dismiss-part"/);
  p._data = { ...p._data, dismissed: ["part:light.group_counter"] };
  assert.equal(mark(), false);
  assert.doesNotMatch(p._detailHtml(whole.id), /still uses/);
});

test("a native group that Home Assistant uses: a hybrid group is recommended", () => {
  const p = panel([COUNTER], { "light.a": ON, "light.counter": ON });
  const mark = () => /Hybrid group recommended/.test(p._cardHtml(p._map().all.get(COUNTER.id), null, null));
  // the remote is in the same network: it does not know the entity
  p._data.controls = [{ ...control("Dimmer", ["light.counter"]), kind: "deconz" }];
  assert.equal(mark(), false);
  assert.doesNotMatch(p._detailHtml(COUNTER.id), /We recommend/);
  assert.match(p._detailHtml(COUNTER.id), />Create hybrid group</);
  p._data = { ...p._data, controls: ["One", "Two", "Three", "Four", "Five"].map((n) => control(n, ["light.counter"])) };
  assert.equal(mark(), true);
  const html = p._detailHtml(COUNTER.id);
  assert.match(html, /We recommend a hybrid group here<[\s\S]*One, Two, Three, and 2 others use this group[\s\S]*data-id="light\.counter\|only">Create hybrid group<[\s\S]*data-action="dismiss-wrap"/);
  assert.equal(html.split(">Create hybrid group<").length, 2); // only one button
  p._data = { ...p._data, dismissed: ["hybrid:light.counter"] };
  assert.equal(mark(), false);
  assert.match(p._detailHtml(COUNTER.id), />Create hybrid group</); // still possible
  // a tile or a card uses the entity too; an automation that is off does not
  p._data = { ...p._data, dismissed: [], controls: [control("One", ["light.counter"])] };
  p._hass = { ...p._hass, states: { ...p._hass.states, "automation.one": { state: "off", attributes: {} } } };
  assert.equal(mark(), false);
  p._data = { ...p._data, screens: [tessera("Hall", ["light.counter"])] };
  assert.match(p._detailHtml(COUNTER.id), /Hall uses this group through Home Assistant\. With a hybrid group, it uses/);
  // the native part of a hybrid group is done already
  p._data = { ...p._data, groups: [COUNTER, helper("Solo", ["light.counter"], { source: "own" })] };
  assert.doesNotMatch(p._detailHtml(COUNTER.id), /We recommend/);
});

test("separate tiles on a screen: a group with most of these lights gets the others", () => {
  const tiles = (ids) => ({ id: `light:${ids}`, domain: "light", name: "Office", members: ids.map((id) => member(id)), uses: [], existing: null, dismissed: false, screens: [{ name: "Hall", page: "Page 1", url: "/t" }] });
  const s = tiles(["light.a", "light.b", "light.desk"]);
  const p = suggesting([s]);
  p._hass.states["light.counter"] = { entity_id: "light.counter", state: "on", attributes: { friendly_name: "Counter on/off" } };
  p._data.controls = [control("Evening", ["light.counter"])];
  // 2 of the 3 lights of Counter
  assert.deepEqual(p._fits(s), { target: "light.counter", ids: ["light.desk"] });
  // both ways on the card
  assert.match(p._ideaHtml(s), /Add to Counter<[\s\S]*data-action="create-suggested"[^>]*>Create new group<[\s\S]*>Open details</);
  assert.match(p._suggestionHtml(s.id), /Counter fits<[\s\S]*This makes a hybrid group with a new entity ID/);
  // the recommendation for the group stays: the user can do one or the other
  const mark = () => /Hybrid group recommended/.test(p._cardHtml(p._map().all.get(COUNTER.id), null, null));
  assert.equal(mark(), true);
  assert.match(p._detailHtml(COUNTER.id), /We recommend/);
  // a screen or a dashboard is enough
  p._data = { ...p._data, controls: [] };
  assert.equal(mark(), false);
  for (const kind of ["tessera", "dashboard"]) {
    p._data = { ...p._data, screens: [{ ...tessera("Hall", ["light.counter"]), kind }] };
    assert.equal(mark(), true);
  }
  // one common light is not enough; and what automations switch together still needs the whole group
  assert.equal(p._fits(tiles(["light.a", "light.desk"])), null);
  assert.equal(p._fits({ ...s, screens: undefined }), null);
  // a hybrid group counts with all its lights, and not its native part
  p._data = { ...p._data, groups: [COUNTER, helper("Solo", ["light.counter"], { source: "own" })] };
  assert.equal(p._fits(s).target, "light.solo");
});

test("a hybrid group and the native group in it are one card; more lights go in the hybrid group", async () => {
  const solo = helper("Solo", ["light.counter"], { source: "own" });
  const p = panel([COUNTER, solo], { "light.a": ON, "light.counter": ON });
  p._data.controls = [DIMMER];
  p._data.links = {}; // nothing follows, so there is no link
  assert.deepEqual(names(p._map().groups), ["Solo"]);
  assert.equal(p._map().groups[0].count, 1);
  assert.equal(p._homeOf("light.counter"), solo.entity_id);
  const html = p._detailHtml(solo.id);
  assert.match(html, /3 lights in the native part<[\s\S]*Through Counter\.<[\s\S]*Dimmer/);
  assert.doesNotMatch(html, /follow/);
  assert.doesNotMatch(p._detailHtml(COUNTER.id), /Create hybrid group|follow/);
  assert.match(p._detailHtml(COUNTER.id), /Its entity ID stays the same/);
  // then another light: the native part leads it
  const x = await added(`${solo.entity_id}|light.desk`, { groups: [COUNTER, solo], links: {} });
  assert.deepEqual([x.p._change.leader, x.p._change.keep], ["light.counter", true]);
  // later other lights are in it: the same group, without a native part
  p._data = { ...p._data, groups: [helper("Solo", ["light.desk", "light.shelf"], { source: "own" })] };
  assert.equal(p._map().groups[0].kind, "software");
});

test("a step that fails: the automations stay on, and Try again goes on from there", async () => {
  const { p, sent } = await added(WHOLE, { fail: "group_manager/link/set" });
  await p._runAdd(p._change);
  assert.equal(p._change.error, "No connection");
  assert.equal(types(sent).some((t) => t.startsWith("service")), false);
  assert.match(p._pageHtml(), /The change stopped[\s\S]*data-action="retry-add"/);
  sent.length = 0;
  await p._runAdd(p._change);
  assert.deepEqual(types(sent).filter((t) => !/^(GET|POST)/.test(t)), ["link/set", "use_group/start", "service automation turn_off"]);
});

test("undo stops where a place still uses the group", async () => {
  const { p, sent } = await added(WHOLE);
  await p._runAdd(p._change);
  sent.length = 0;
  p._hass.callApi = async () => ({ id: "cook", a: 9 }); // somebody changed it
  await p._undoAdd(p._change);
  assert.match(p._pageHtml(), /Could not undo everything[\s\S]*cook still uses the group, so the group stays/);
  assert.equal(types(sent).includes("helper/delete"), false);
});

// a dashboard with two cards of the light that is added
const HOME_CARDS = { views: [{ cards: ["light.desk", "light.desk"] }] };
const CARD_USES = (selected = []) => {
  const choices = ["a+", "b+"].map((x) => ({ id: `dashboard:home#${x}`, selected: selected.includes(`dashboard:home#${x}`), card: "tile", title: "", view: "Home", removed: false, added: true, lights: ["Desk lamp"], extra: ["Counter"] }));
  const change = choices.some((x) => x.selected);
  return [{ kind: "dashboard", key: "home", name: "My board", url: "/home", choices, left: [], change, before: change ? HOME_CARDS : null, after: change ? { views: [] } : null }];
};

test("cards of the added lights: the user selects them, for a new group and for one that is there", async () => {
  const pair = helper("Pair", ["light.a", "light.b"]);
  for (const [id, options] of [["light.counter|light.desk", {}], ["light.pair|light.desk", { groups: [COUNTER, pair] }]]) {
    const { p, sent, toasts } = await added(id, { ...options, cards: CARD_USES });
    const calls = [];
    p._hass.connection.sendMessagePromise = ((real) => async (m) => {
      if (m.type === "lovelace/config") return structuredClone(HOME_CARDS);
      if (m.type === "lovelace/config/save") return calls.push(m.config);
      return real(m);
    })(p._hass.connection.sendMessagePromise);
    assert.deepEqual(sent.find((m) => m.type.endsWith("use_group/preview")).add, ["light.desk"]);
    const html = p._pageHtml();
    assert.match(html, /Cards of the added lights<[\s\S]*Select all<[\s\S]*stay as they are[\s\S]*My board[\s\S]*Home › Tile card: Desk lamp/);
    assert.doesNotMatch(html, /data-id="dashboard:home#a\+" checked/);
    const act = (dataset, checked) => p._onClick({ target: { closest: () => ({ dataset, checked }) }, preventDefault() {} });
    await act({ action: "add-cards" });
    assert.match(p._pageHtml(), /Clear all<[\s\S]*data-id="dashboard:home#a\+" checked[\s\S]*data-id="dashboard:home#b\+" checked[\s\S]*Show changes/);
    await p._runAdd(p._change);
    assert.equal(p._change.error, "");
    const start = sent.find((m) => m.type?.endsWith("use_group/start"));
    assert.deepEqual([start.add, start.part], [["light.desk"], options.groups ? undefined : "light.counter"]);
    assert.ok(start.selected.includes("dashboard:home#b+"));
    assert.deepEqual(calls, [{ views: [] }]);
    assert.match(p._pageHtml(), /Places that change<[\s\S]*My board[\s\S]*Changed</);
    assert.equal(toasts.length, 1);
    assert.match(JSON.stringify(p._backLines(p._change)), /the separate lights again/);
  }
});

test("after the lights are added, Back does not open the same preview again", async () => {
  const pair = helper("Pair", ["light.a", "light.b"]);
  const { p } = await added("light.pair|light.desk", { groups: [COUNTER, pair] });
  const { index } = p._entry;
  await p._runAdd(p._change);
  p._visit("group", COUNTER.id);
  assert.deepEqual(p._page, { kind: "group", id: COUNTER.id });
  assert.equal(p._entry.index, index); // in place of the preview
  // not done yet: the preview stays in the history
  const x = await added("light.pair|light.desk", { groups: [COUNTER, pair] });
  const before = x.p._entry.index;
  x.p._visit("group", COUNTER.id);
  assert.equal(x.p._entry.index, before + 1);
  // it was opened from the page of the group: go back there
  x.p._visit("add-to", "light.pair|light.desk");
  x.p._pageHtml();
  await settled();
  await x.p._runAdd(x.p._change);
  let back = 0;
  x.p._back = () => back++;
  x.p._visit("group", COUNTER.id);
  assert.equal(back, 1);
});

test("something changed since the preview: nothing is done", async () => {
  const { p, sent } = await added(WHOLE);
  p._change.use = { ...p._change.use, items: [] };
  await p._runAdd(p._change);
  assert.equal(types(sent).some((t) => /start|create/.test(t)), false);
  assert.match(p._pageHtml(), /Something changed since you opened this page/);
});

test("a group that can be edited gets the lights itself; a light can lead without a group", async () => {
  const pair = helper("Pair", ["light.a", "light.b"]);
  const { p, sent } = await added("light.pair|light.desk", { groups: [COUNTER, pair], links: { [pair.id]: { enabled: false, leaders: [], chosen: false } } });
  p._data.controls = [control("Evening", ["light.pair"])];
  p._indexed = null;
  assert.match(p._pageHtml(), /Pair then also controls light\.desk\.[\s\S]*Also controls the new members<[\s\S]*Evening/);
  assert.doesNotMatch(p._pageHtml(), /add-keep|data-add="name"/);
  await p._runAdd(p._change);
  const update = sent.find((m) => m.type?.endsWith("helper/update"));
  assert.deepEqual([update.entry_id, update.entities, update.hide_members], ["Pair", ["light.a", "light.b", "light.desk"], true]);
  sent.length = 0;
  await p._undoAdd(p._change);
  assert.deepEqual(sent.map((m) => m.entities), [["light.a", "light.b"]]);

  const single = { ...FOLLOW, members: [member("light.desk")], follow: { ...FOLLOW.follow, leader: "light.sofa", name: "sofa" } };
  const x = adding();
  x.p._data.suggestions = [single];
  x.p._visit("add-to", "light.sofa|light.desk");
  x.p._pageHtml();
  await settled();
  await x.p._runAdd(x.p._change);
  assert.deepEqual(x.sent.find((m) => m.type?.endsWith("link/set")).leaders, ["light.sofa"]);
});

test("select a group for a light, or lights for a group", () => {
  const { p } = adding({ groups: [COUNTER, PLUGS, helper("Pair", ["light.a", "light.b"])] });
  assert.match(p._lightHtml("switch.p1"), /data-kind="add-to" data-id="\|switch\.p1">Add to group</);
  p._visit("add-to", "|switch.q1");
  let html = p._pageHtml();
  assert.match(html, /Add Fan to a group<[\s\S]*data-id="light\.counter"[\s\S]*Native[\s\S]*data-id="light\.pair"[\s\S]*data-id="switch\.plugs"[\s\S]*Create new group/);
  p._change.search = "pair";
  assert.doesNotMatch(p._pageHtml(), /data-id="light\.counter"/);
  assert.match(p._detailHtml(COUNTER.id), /data-kind="add-to" data-id="light\.counter\|">Add lights</);
  p._visit("add-to", "light.counter|");
  html = p._pageHtml();
  assert.match(html, /Add lights to Counter<[\s\S]*Desk lamp[\s\S]*Switch · Zigbee[\s\S]*data-action="add-next" disabled/);
  p._change.picked.add("switch.p1");
  assert.match(p._pageHtml(), /data-action="add-next" >/);
  p._picked("light.counter", ["switch.p1"]);
  assert.deepEqual(p._page, { kind: "add-to", id: "light.counter|switch.p1" });
});

test("a light on the same Zigbee network can go in the native group itself", async () => {
  const { p } = await added("light.counter|light.d", { groups: [COUNTER] });
  p._hass.entities["light.d"] = { platform: "deconz", device_id: "light.d" };
  assert.match(p._pageHtml(), /d is on the same Zigbee network\. Add it to Counter in deCONZ \(Phoscon\) instead/);
});

test("the page of a hybrid group: keep it together, and change what leads", async () => {
  const mix = helper("Mix", ["light.counter", "light.desk"]);
  const { p, sent, toasts } = adding({ groups: [COUNTER, mix], links: { [mix.id]: { enabled: false, leaders: ["light.counter"], chosen: false } } });
  assert.match(p._detailHtml(mix.id), /Keep the lights together[\s\S]*aria-checked="false"[\s\S]*Dimmer controls only Counter\. Turn this on/);
  p._ask = (q, act, cancel) => Object.assign(p, { asked: q, act, cancel });
  const before = sent.length;
  p._askLink(mix, true, null);
  assert.equal(sent.length, before);
  assert.match(words(p.asked), /Keep the lights together \| Mix \|[\s\S]*Counter leads[\s\S]*follows/);
  await p.act();
  assert.deepEqual(sent.at(-1), { type: "group_manager/link/set", group: mix.id, enabled: true });
  p._data.links = { [mix.id]: { enabled: true, leaders: ["light.counter"], chosen: false } };
  p._leadersOpen = mix.id;
  assert.match(p._detailHtml(mix.id), /desk follows Counter, also when a remote controls it directly[\s\S]*data-entity="light\.counter" checked[\s\S]*data-entity="light\.desk" >/);
  p._data.links = { [mix.id]: { enabled: false, leaders: [], chosen: false } };
  assert.match(p._detailHtml(mix.id), /Does a remote control one of these lights directly\?/);
  assert.equal(p._linkHtml(COUNTER), "");
  p._hass.connection.sendMessagePromise = async () => { throw { message: "Nope" }; };
  await p._setLink(mix, true, null);
  assert.equal(toasts.at(-1).message, "Could not change Mix: Nope");
});

test("the lines: what follows is connected to the part that leads, and to its remote", () => {
  const mix = helper("Mix", ["light.counter", "light.desk"]);
  const p = panel([COUNTER, mix], { "light.a": ON, "light.desk": ON, "light.counter": ON });
  p._data.controls = [DIMMER];
  p._data.links = { [mix.id]: { enabled: true, leaders: ["light.counter"], chosen: false } };
  const map = p._map();
  // the native group is a part of the hybrid group: one card, with the lines of both
  assert.deepEqual(map.groups.map((n) => [n.name, n.count]), [["Mix", 1]]);
  assert.deepEqual(map.edges.find((e) => e.b === "light.a"), { a: mix.id, b: "light.a", dev: true });
  assert.deepEqual(map.edges.find((e) => e.b === "light.desk"), { a: mix.id, b: "light.desk", dev: false });
  assert.deepEqual(map.edges.find((e) => e.a === "deconz:1"), { a: "deconz:1", b: mix.id, dev: true });
  assert.match(p._cardHtml(map.groups[0], null), /With Counter/);
  assert.ok(p._path(map.edges, "deconz:1").near.has("light.desk"));
  // a light that leads has its own card, so the others follow in a line
  const pair = helper("Pair", ["light.a", "light.desk"]);
  const q = panel([pair], { "light.a": ON, "light.desk": ON });
  q._data.links = { [pair.id]: { enabled: true, leaders: ["light.a"], chosen: true } };
  const [edge] = q._map().edges.filter((e) => e.link);
  assert.deepEqual([edge.a, edge.b], ["light.a", "light.desk"]);
  assert.match(linePaths([edge], new Map([[edge.a, { area: 0, col: 1, x: 0, y: 0, w: 9, h: 9 }], [edge.b, { area: 0, col: 2, x: 99, y: 0, w: 9, h: 9 }]]))[0].cls, /link/);
  p._data.links[mix.id].enabled = false;
  p._indexed = null;
  assert.deepEqual(p._map().groups.map((n) => n.name).sort(), ["Counter", "Mix"]);
});

test("the pages of a hybrid group and its native part show one group", () => {
  const mix = helper("Mix", ["light.counter", "light.desk"]);
  const p = panel([COUNTER, mix], { "light.a": ON, "light.desk": ON, "light.counter": ON });
  p._data.controls = [DIMMER];
  p._data.links = { [mix.id]: { enabled: true, leaders: ["light.counter"], chosen: false } };
  const html = p._detailHtml(mix.id);
  assert.match(html, /3 lights in the native part<[\s\S]*One command for all of them, through[\s\S]*>Counter<[\s\S]*1 light that follows<[\s\S]*Controlled by<[\s\S]*Through Counter\. The other lights follow\.[\s\S]*Dimmer/);
  assert.match(p._detailHtml(COUNTER.id), /This is the native part of Mix[\s\S]*Show Mix</);
  const light = p._lightHtml("light.a");
  assert.match(light, /In 1 group<[\s\S]*Mix/);
  assert.match(light, /Together with[\s\S]*Mix[\s\S]*Dimmer/);
  // in another group too: it stays a group of its own
  p._data = { ...p._data, groups: [COUNTER, mix, helper("Hall", ["light.counter", "light.b"])] };
  assert.equal(p._partOf(mix), null);
});

test("the entity ID of a new group says that it is a group", () => {
  assert.deepEqual(["Kitchen", "Büro Süd!", "Group 2", "Groupies", " "].map((name) => groupId("light", name)), ["light.group_kitchen", "light.group_buro_sud", "light.group_2", "light.group_groupies", "light.group"]);
});

test("an automation that is off is not direct control", () => {
  const p = panel([], { "light.a": ON, "automation.cook": ["off"] });
  p._data.controls = [control("Cook", ["light.a"])];
  assert.equal(p._automated().size, 0);
  assert.deepEqual(p._shownEdges(p._map()), []);
});

test("the form uses a native group in place of its lights, if the user does not want them separate", () => {
  const p = moving(panel());
  p._edit(null, { name: "New", entities: ["light.a", "light.b", "light.c", "light.desk"] });
  const d = p._draft;
  assert.deepEqual(p._formEntities(d), ["light.counter", "light.desk"]);
  d.separate = true;
  assert.deepEqual(p._formEntities(d), d.entities);
  assert.deepEqual(p._formEntities({ domain: "light", entities: ["light.a", "light.b", "light.c"] }), ["light.a", "light.b", "light.c"]); // that is the same group
});

test("a new group around a switch: it is a light group, and the switch stays a switch", async () => {
  const { p, sent } = await added("switch.p1|light.a", { groups: [] });
  assert.equal(sent.find((m) => m.type.endsWith("use_group/preview")).domain, "light");
  await p._runAdd(p._change);
  const made = sent.find((m) => m.type?.endsWith("helper/create"));
  assert.deepEqual([made.domain, made.entities], ["light", ["switch.p1", "light.a"]]);
});

test("a switch for a Home Assistant group: the group changes its type first, and back with Undo", async () => {
  const pair = helper("Pair", ["light.a", "light.b"]);
  const { p, sent } = await added("light.pair|switch.q1", { groups: [pair] });
  assert.match(p._pageHtml(), /Pair will change to a Group Manager group<[\s\S]*cannot contain a switch[\s\S]*stay the same/);
  sent.length = 0;
  await p._runAdd(p._change);
  assert.equal(p._change.error, "");
  assert.deepEqual(types(sent), ["use_group/preview", "helper/change", "helper/update"]);
  assert.deepEqual([sent[2].entry_id, sent[2].entities, p._change.made], ["n1", ["light.a", "light.b", "switch.q1"], "own:n1"]);
  sent.length = 0;
  await p._undoAdd(p._change);
  assert.deepEqual(types(sent), ["helper/update", "helper/change"]);
  assert.deepEqual([sent[0].entities, sent[1].entry_id], [["light.a", "light.b"], "n1"]);
  // an own group takes the switch as it is
  const own = { ...pair, id: "own:o", source: "own", entry_id: "o" };
  const x = await added("light.pair|switch.q1", { groups: [own] });
  assert.doesNotMatch(x.p._pageHtml(), /will change to a Group Manager group/);
  await x.p._runAdd(x.p._change);
  assert.deepEqual(types(x.sent), ["use_group/preview", "use_group/preview", "helper/update"]);
});

// the form of a group with a member that is gone, and a switch selected in its place
function mixing(source, fail = "") {
  const g = { ...helper("Couch", ["light.a", "light.old"]), source };
  const x = changing({
    "group_manager/helper/change": { entry_id: "n1", id: "own:n1" },
    "group_manager/helper/update": () => {
      if (!fail) return {};
      fail = "";
      throw { message: "No connection" };
    },
  });
  const { p } = x;
  p._data = { ...p._data, groups: [g] };
  p._hass.states["light.a"] = { entity_id: "light.a", state: "on", attributes: {} };
  p._renderForm = p._renderPicker = () => {};
  p._ask = (q, act) => Object.assign(p, { asked: q, act });
  p._openForm(g);
  p._draft.entities.push("switch.q1");
  return { ...x, g };
}

test("a switch in the form of a Group Manager group: it is saved, and a member that is gone goes", async () => {
  const { p, sent, toasts, g } = mixing("own");
  assert.deepEqual(p._draft.gone, ["light.old"]);
  assert.match(p._detailHtml(g.id), /1 member not found<[\s\S]*light\.old does not exist any more/);
  await p._save();
  assert.deepEqual(types(sent), []);
  assert.match(words(p.asked), /1 member added, 1 removed[\s\S]*light\.old\), does not exist any more[\s\S]*\+ Fan \(switch\.q1\)/);
  await p.act();
  assert.deepEqual(types(sent), ["helper/update"]);
  assert.deepEqual(sent[0].entities, ["light.a", "switch.q1"]);
  assert.equal(toasts[0].message, "Successfully saved");
});

test("a switch in the form of a Home Assistant group: a question, then the page of the changed group", async () => {
  const { p, sent } = mixing("helper", "once");
  await p._save();
  assert.deepEqual(types(sent), []);
  assert.equal(p.asked.title, "Save group?");
  assert.match(words(p.asked), /^Change Couch to a Group Manager group[\s\S]*Change Couch \| 1 member added/);
  assert.ok(!p._draft.saving);
  await p.act();
  // the save failed after the change: Save again does only the rest
  assert.deepEqual(types(sent), ["helper/change", "helper/update"]);
  assert.equal(p._draft.error, "No connection");
  sent.length = 0;
  await p._save();
  assert.doesNotMatch(words(p.asked), /to a Group Manager group/);
  await p.act();
  assert.deepEqual([types(sent), sent[0].entry_id], [["helper/update"], "n1"]);
  assert.deepEqual(p._page, { kind: "group", id: "own:n1" });
});

test("a Home Assistant group can be a Group Manager group: suggested, with a preview, and back", async () => {
  const mix = helper("Mix", ["light.counter", "switch.x", "light.desk"].filter((x) => x !== "switch.x"));
  const { p, sent, toasts } = adding({ groups: [COUNTER, mix] });
  p._hass.states["light.mix"] = { entity_id: "light.mix", state: "on", attributes: {} };
  p._data.controls = [control("Evening", ["light.mix"])];
  p._indexed = null;
  assert.match(p._cardHtml(p._map().all.get(mix.id), null, null), /Can be a Group Manager group/);
  assert.match(p._detailHtml(mix.id), /This can be a Group Manager group[\s\S]*data-kind="own-group"[\s\S]*data-action="dismiss-own"/);
  assert.doesNotMatch(p._detailHtml(COUNTER.id), /own-group/);
  p._data.dismissed = ["own:light.mix"];
  assert.doesNotMatch(p._cardHtml(p._map().all.get(mix.id), null, null), /Can be a Group/);
  assert.match(p._detailHtml(mix.id), /data-kind="own-group"[^>]*>Change to a Group Manager group</);

  p._visit("own-group", mix.id);
  const html = p._pageHtml();
  assert.match(html, /Change Mix to a Group Manager group<[\s\S]*shows each of its lights[\s\S]*The light shows 4 lights[\s\S]*entity ID light\.mix[\s\S]*Counter still gets one command[\s\S]*Evening continues to work without a change[\s\S]*data-action="run-own"/);
  assert.equal(sent.length, 0);
  await p._runOwn(mix);
  assert.deepEqual([types(sent), sent[0].entry_id], [["helper/change"], "Mix"]);
  assert.deepEqual(p._page, { kind: "group", id: "own:n1" });
  assert.equal(toasts.at(-1).message, "Mix is now a Group Manager group");
  await toasts.at(-1).undo();
  assert.equal(sent.at(-1).entry_id, "n1");
  assert.deepEqual(p._page, { kind: "group", id: "helper:h2" });

  // back is possible only without switches
  const own = { ...mix, id: "own:n1", source: "own", entry_id: "n1" };
  p._data.groups = [COUNTER, own, { ...own, id: "own:n2", members: [...own.members, member("switch.p1")] }];
  assert.match(p._detailHtml("own:n1"), /Group Manager group[\s\S]*data-action="to-helper"/);
  assert.doesNotMatch(p._detailHtml("own:n2"), /to-helper/);

  // a failure stays on the page
  p._data.groups = [COUNTER, mix];
  p._visit("own-group", mix.id);
  p._pageHtml();
  p._hass.connection.sendMessagePromise = async () => { throw { message: "Nope" }; };
  await p._runOwn(mix);
  assert.match(p._pageHtml(), /The group did not change<[\s\S]*Nope/);
});

test("Edit group replaces the native group with other lights: the same group", async () => {
  const { p, sent } = mixing("own");
  const solo = helper("Solo", ["light.counter"], { source: "own" });
  p._data = { ...p._data, groups: [COUNTER, solo] };
  p._indexed = null;
  p._hass.states["light.counter"] = p._hass.states["light.desk"] = { state: "on", attributes: {} };
  p._openForm(solo);
  assert.deepEqual(p._draft.entities, ["light.counter"]);
  p._draft.entities = ["light.desk", "switch.q1"];
  await p._save();
  await p.act();
  assert.deepEqual(types(sent), ["helper/update"]);
  assert.deepEqual([sent[0].entry_id, sent[0].name, sent[0].entities], ["Solo", "Solo", ["light.desk", "switch.q1"]]);
});

test("lights are added to a group with a member that is gone: it is not sent again", async () => {
  const pair = helper("Pair", ["light.a", "light.old"]);
  const { p, sent } = await added("light.pair|light.desk", { groups: [COUNTER, pair] });
  assert.match(p._pageHtml(), /light\.old does not exist any more\. The change removes it/);
  await p._runAdd(p._change);
  assert.deepEqual(sent.find((m) => m.type?.endsWith("helper/update")).entities, ["light.a", "light.desk"]);
});

test("a remote says what sends its commands, and where to change it", () => {
  const p = panel([COUNTER]);
  const part = [{ part: "Dial", press: "turn", does: ["dim"] }];
  for (const [kind, sends, where] of [["hue", "The Hue bridge", "the Hue app"], ["zwave", "The remote", "Z-Wave JS"], ["deconz", "The deCONZ gateway", "deCONZ (Phoscon)"]]) {
    p._data.controls = [control("Dial", [], { id: `${kind}:1`, kind, entity_id: null, buttons: ["Dial"], does: { "light.counter": part } })];
    const html = p._remoteHtml(p._controlNodes().find((n) => n.remote));
    assert.ok(html.includes(`Works without Home Assistant</strong><div>${sends} sends its commands directly to the lights.`), kind);
    assert.ok(html.includes(`Change the buttons in ${where}.`), kind);
  }
});

test("Philips Hue rooms are native groups, and the hint names the Hue app", () => {
  const den = native("Den", ["light.h1", "light.h2"], { id: "hue:g1", source: "hue", entity_id: "light.den", edit_url: null });
  const p = panel([den, helper("Evening", ["light.h1", "light.h2", "light.desk"])]);
  for (const id of ["light.h1", "light.h2", "light.h3", "light.other", "light.den", "switch.rule"]) {
    p._hass.entities[id] = { platform: "hue", device_id: id };
    p._hass.devices = { ...p._hass.devices, [id]: { area_id: "office", primary_config_entry: id === "light.other" ? "bridge2" : "bridge1" } };
  }
  assert.equal(p._factsOf(den).label, "Native · 1 command");
  assert.deepEqual(p._factsOf(den).protocols, ["Zigbee"]);
  assert.match(p._detailHtml("hue:g1"), /Philips Hue[\s\S]*Edit this group in the Hue app\./);
  // the room is its own device, so its area is the area of the device
  assert.equal(p._areaPlace("light.den").key, "device:light.den");
  assert.equal(p._facts(["light.h1", "light.h2", "light.desk"], "light").advice.ready, den);
  assert.match(p._facts(["light.h1", "light.h3"], "light").advice.text, /^Create a native group in the Hue app with/);
  // another bridge is another network, and the switches of a bridge cannot be in a group
  assert.equal(p._facts(["light.h1", "light.other"], "light").advice, null);
  assert.equal(p._canGroup("hue", "switch"), false);
});

// ---- scenes ----

const sets = (entity_id, extra = {}) => ({ entity_id, name: entity_id.split(".")[1], state: "on", brightness: 30, kelvin: null, rgb: null, effect: null, old_tone: false, problem: "", ...extra });
const scene = (key, lights, extra = {}) => ({ id: `scene.${key}`, name: key, source: "homeassistant", area_id: null, lights, others: [], known: true, group: null, key, edit_url: `/config/scene/edit/${key}`, undo: false, ...extra });
const MOVIE = scene("movie", [sets("light.a"), sets("light.desk", { state: "off", brightness: null }), sets("light.house", { rgb: [0, 0, 255] })]);
const OLD_SCENE = scene("old", [sets("light.gone", { problem: "missing", name: "Lamp" }), sets("light.b", { old_tone: true, kelvin: 2700, rgb: [255, 180, 110] })]);
const on = (friendly_name) => ["on", { friendly_name }];
function withScenes(scenes = [MOVIE, OLD_SCENE], extra = {}) {
  const house = helper("House", ["light.b", "light.c"]);
  const p = panel([house], { "light.a": on("a"), "light.b": on("b"), "light.c": on("c"), "light.desk": on("desk"), "light.house": on("House"), "scene.movie": on("movie"), "scene.old": on("old") });
  Object.assign(p._data, { scenes, screens: [], ...extra });
  return p;
}
const activates = (id, part, press = "press") => ({ [id]: [{ part, press, does: ["scene"] }] });
const SCENE_WHEEL = { id: "r9", kind: "bilresa", name: "Wheel", entity_id: null, does: {}, scenes: activates("scene.movie", "Channel 1", "double"), triggers: [], buttons: ["Channel 1"], certain: true, warning: null, edit_url: null, read_at: null, device_id: "r9" };
const SCENE_DUSK = { id: "automation.dusk", kind: "automation", name: "Dusk", entity_id: "automation.dusk", does: {}, scenes: activates("scene.movie", "", ""), triggers: [], buttons: [], certain: true, warning: null, edit_url: "/x", read_at: null, device_id: null };

test("the setting of a light in a scene, in words", () => {
  const words = (x) => settingWords({ state: "on", brightness: null, kelvin: null, rgb: null, effect: null, ...x });
  assert.equal(words({ state: "off", brightness: 30 }), "Off");
  assert.equal(words({}), "On");
  assert.equal(words({ state: "" }), "");
  assert.equal(words({ brightness: 80, kelvin: 2700, rgb: [255, 170, 90] }), "80%, warm white");
  assert.equal(words({ kelvin: 4000 }), "Neutral white");
  assert.equal(words({ brightness: 5, rgb: [0, 0, 255] }), "5%, blue");
  assert.equal(words({ rgb: [255, 0, 10] }), "Red");
  assert.equal(words({ rgb: [170, 170, 255] }), "Light blue");
  assert.equal(words({ rgb: [0, 0, 0] }), "White");
  assert.equal(words({ rgb: [255, 255, 255], effect: "Candle" }), "White, effect Candle");
});

test("a scene is with the groups: lines from what activates it, and to its lights", () => {
  const p = withScenes([MOVIE, OLD_SCENE, scene("fan", [], { others: [sets("fan.x")] })], { controls: [SCENE_WHEEL, SCENE_DUSK], screens: [{ id: "dashboard:x", kind: "dashboard", name: "Home", url: "/x", entity_id: null, places: [{ name: "Main", url: "/x/0", entities: ["scene.movie"] }] }] });
  const map = p._map();
  assert.deepEqual(names(map.groups), ["House", "movie", "old"]); // not the one with only a fan
  const to = (a) => map.edges.filter((e) => e.a === a).map((e) => e.b).sort();
  assert.deepEqual(to("scene.movie"), ["helper:House", "light.a", "light.desk"]);
  assert.deepEqual(to("scene.old"), ["light.b"]);
  for (const key of ["r9", "automation.dusk", "dashboard:x/0|No area"]) assert.deepEqual(to(key), ["scene.movie"], key);
  // a scene is no direct control, and no reason for a group
  assert.ok(p._shownEdges(map).every((e) => !e.direct));
  assert.equal(p._directs().size + p._automated().size, 0);
  assert.ok(!map.lights.some((n) => n.direct || n.automated));
  const html = p._colsHtml(map);
  assert.match(html, /data-key="scene\.old"[\s\S]*?Needs repair/);
  assert.equal(html.match(/Needs repair/g).length, 1);
  assert.doesNotMatch(html, /No use found/);
  p._sel = "scene.movie";
  assert.match(p._barHtml(map), /Home Assistant scene[\s\S]*Connected to 2 controls, 1 view, 1 group, and 4 lights[\s\S]*data-kind="scene"/);
});

test("a suggested group takes no line of a scene; a phone shows the group of a scene", () => {
  const p = withScenes(undefined, { suggestions: [suggestion("Both", ["light.a", "light.desk"], ["automation.x"])] });
  const s = p._data.suggestions[0];
  assert.ok(!p._takes({ ...s, by: ["Wheel"] }, { a: "scene.movie", b: "light.a" }));
  assert.ok(p._takes({ ...s, by: ["Wheel"] }, { a: "r9", b: "light.a" }));
  p._narrow = true;
  p._sel = "scene.movie";
  const html = p._colsHtml(p._map());
  assert.match(html, /data-key="helper:House"[\s\S]*30%, blue/);
  assert.doesNotMatch(html, /Through [abc]</);
  assert.doesNotMatch(html, /data-key="scene\.movie"/);
});

test("a scene with the native part of a group has a line to the group, and lights up only its lamps", () => {
  const whole = helper("Whole", ["light.counter", "light.desk"]);
  const p = panel([COUNTER, whole], { "light.a": on("a"), "light.b": on("b"), "light.c": on("c"), "light.desk": on("desk") });
  Object.assign(p._data, { scenes: [scene("movie", [sets("light.counter"), sets("light.desk", { state: "off" })])], links: { [whole.id]: { enabled: true, leaders: ["light.counter"] } } });
  const map = p._map();
  assert.deepEqual([...map.groups.find((n) => n.scene).sets], [["helper:Whole", "30%"], ["light.desk", "Off"]]);
  p._data.scenes = [scene("movie", [sets("light.counter")])];
  p._data.controls = [SCENE_DUSK];
  p._hass.states["automation.dusk"] = { entity_id: "automation.dusk", state: "on", attributes: {} };
  const one = p._map();
  const near = (key) => [...p._path(one.edges, key).near].sort();
  assert.deepEqual(near("scene.movie"), ["automation.dusk", "helper:Whole", "light.a", "light.b", "light.c"]);
  assert.deepEqual(near("light.desk"), ["helper:Whole"]); // the scene does not set it
  assert.deepEqual(near("light.a"), ["automation.dusk", "helper:Whole", "scene.movie"]);
  assert.deepEqual(near("helper:Whole"), ["automation.dusk", "light.a", "light.b", "light.c", "light.desk", "scene.movie"]);
  assert.deepEqual(one.lights.map((n) => [n.key, n.count]), [["light.desk", 0], ["light.a", 1], ["light.b", 1], ["light.c", 1]]);
  p._sel = "scene.movie";
  assert.match(p._colsHtml(one), /data-key="helper:Whole"[\s\S]*Only Counter/);
  p._narrow = true;
  assert.match(p._colsHtml(one), /data-key="helper:Whole"[\s\S]*Only Counter: 30%/);
  // with the whole group too, it sets all
  p._data.scenes = [scene("movie", [sets("light.whole"), sets("light.counter")])];
  assert.ok([...p._path(p._map().edges, "scene.movie").near].includes("light.desk"));
});

test("a scene with only a part of a hybrid group: suggest the hybrid group, with a preview", async () => {
  const whole = helper("Whole", ["light.counter", "light.desk"]);
  const p = moving(panel([COUNTER, whole], { "light.a": on("a"), "light.b": on("b"), "light.c": on("c"), "light.desk": on("desk") }));
  const only = (lights, extra) => (p._data.scenes = [scene("movie", lights, extra)]) && p._partsIn(p._data.scenes[0]).length;
  p._data.links = { [whole.id]: { enabled: true, leaders: ["light.counter"] } };
  assert.equal(only([sets("light.counter"), sets("light.desk")]), 0); // each has its own look
  assert.equal(only([sets("light.counter"), sets("light.whole")]), 0);
  assert.equal(only([sets("light.counter")], { key: null }), 0); // the page cannot save it
  assert.equal(only([sets("light.counter")]), 1);
  assert.match(p._colsHtml(p._map()), /data-key="scene\.movie"[\s\S]*?Hybrid group recommended/);
  assert.match(p._sceneHtml("scene.movie"), /Use Whole in this scene\?[\s\S]*It does not change desk\.[\s\S]*data-id="scene\.movie\|light\.counter\|light\.whole">Show preview/);
  p._data.dismissed = ["scene:scene.movie|light.counter"];
  assert.doesNotMatch(p._colsHtml(p._map()), /data-key="scene\.movie"[\s\S]*Hybrid group recommended/);
  assert.match(p._sceneHtml("scene.movie"), /scene\.movie\|light\.counter\|light\.whole">Use Whole</);
  const sent = [];
  p._hass.connection = { sendMessagePromise: async (m) => {
    sent.push([m.choices, m.split]);
    const change = !!m.choices["light.counter"] || m.split.length > 0;
    return { item: { kind: "scene", key: "movie", name: "movie", change, before: { entities: { "light.counter": {} } }, after: { entities: { x: {} } } }, problems: [], groups: [{ entity_id: "light.counter", name: "Counter", lamps: ["light.a"] }], tones: [], lost: {}, empty: false };
  } };
  p._visit("repair-scene", "scene.movie|light.counter|light.whole");
  p._pageHtml();
  await settled();
  assert.deepEqual(sent.at(-1), [{ "light.counter": "light.whole" }, []]);
  assert.match(p._pageHtml(), /Use the hybrid group: movie[\s\S]*repair-whole"[^>]*checked[\s\S]*Counter is replaced with Whole\. The scene then also sets desk\.[\s\S]*1 scene will change/);
  // one of the two: the hybrid group, or each lamp
  const select = (action, checked) => p._onClick({ target: { closest: () => ({ checked, dataset: { action, id: "light.counter", entity: "light.whole" } }) } });
  await select("repair-split", true);
  assert.deepEqual(sent.at(-1), [{}, ["light.counter"]]);
  await select("repair-whole", true);
  assert.deepEqual(sent.at(-1), [{ "light.counter": "light.whole" }, []]);
});

test("a scene that sets a lamp two times: keep its own setting, or use the one of the group", async () => {
  const whole = helper("Whole", ["light.counter", "light.desk"]);
  const p = moving(panel([COUNTER, whole], { "light.a": on("a"), "light.b": on("b"), "light.c": on("c"), "light.desk": on("desk") }));
  const over = (lights, extra) => {
    p._data.scenes = [scene("movie", lights, extra)];
    return p._overlapsIn(p._data.scenes[0]).map((o) => [o.group.entity_id, o.inside.map((l) => l.entity_id), o.same]);
  };
  const blue = { rgb: [0, 0, 255] };
  assert.deepEqual(over([sets("light.counter"), sets("light.desk")]), []);
  assert.deepEqual(over([sets("light.a", blue), sets("light.b")]), []);
  assert.deepEqual(over([sets("light.a", { problem: "missing" }), sets("light.counter")]), []);
  assert.deepEqual(over([sets("light.a", blue), sets("light.counter")], { source: "hue" }), []);
  assert.deepEqual(over([sets("light.a"), sets("light.counter")]), [["light.counter", ["light.a"], true]]);
  assert.deepEqual(over([sets("light.whole"), sets("light.counter"), sets("light.a", blue)]), [["light.whole", ["light.counter", "light.a"], false], ["light.counter", ["light.a"], false]]);
  const sent = [];
  p._hass.connection = { sendMessagePromise: async (m) => {
    sent.push([m.choices, m.split]);
    const change = Object.keys(m.choices).length + m.split.length > 0;
    return { item: { kind: "scene", key: "movie", name: "movie", change, before: { entities: { "light.counter": {} } }, after: { entities: { x: {} } } }, problems: [], groups: [{ entity_id: "light.counter", name: "Counter", lamps: ["light.a"] }], tones: [], lost: {}, empty: false };
  } };
  over([sets("light.a", blue), sets("light.counter")]);
  assert.match(p._colsHtml(p._map()), /data-key="scene\.movie"[\s\S]*?Needs repair/);
  assert.match(p._sceneHtml("scene.movie"), /counter contains a, and the scene sets both at the same time/);
  p._visit("repair-scene", "scene.movie");
  p._pageHtml();
  await settled();
  assert.deepEqual(sent.at(-1), [{}, ["light.counter"]]);
  const html = p._pageHtml();
  assert.match(html, /<option value="split" selected>[\s\S]*a keeps its own setting\. The other lamps of counter each get the setting/);
  assert.doesNotMatch(html, /repair-split/); // the same question, one time
  await p._pickRepair((c) => (c.over["light.counter"] = "group"));
  assert.deepEqual(sent.at(-1), [{ "light.a": "" }, []]);
  assert.match(p._pageHtml(), /a gets the setting of counter, and no setting of its own/);
  await p._pickRepair((c) => (c.over["light.counter"] = "keep"));
  assert.deepEqual(sent.at(-1), [{}, []]);
  assert.match(p._pageHtml(), /Nothing is selected/);
});

test("the user can hide the scenes; the lights only in a scene are then with the others", () => {
  const p = withScenes();
  const shown = (col) => p._shown(p._map(), col).map((n) => n.key);
  assert.ok(shown("group").includes("scene.movie") && shown("light").includes("light.a"));
  p._hiddenLeft = ["scene"];
  assert.deepEqual(shown("group"), ["helper:House"]);
  assert.ok(!shown("light").includes("light.a"));
  assert.deepEqual(leftHidden(["scene"]), ["scene"]);
});

test("the scenes have their own title, below the groups and the suggested groups", () => {
  const p = withScenes([scene("movie", [sets("light.desk")])]);
  p._ideaHtml = () => "<i>idea</i>";
  p._areaBlocks = (map) => [["Office", { control: [], group: map.groups, light: [], ideas: [{}], others: [] }]];
  const html = p._colsHtml(p._map());
  assert.match(html, />Groups<[\s\S]*<i>idea<\/i>[\s\S]*>Scenes<[\s\S]*data-key="scene\.movie"/);
  assert.doesNotMatch(html.split(">Scenes<")[0], /scene\.movie/);
});

test("a scene without an area is where all its lights are", () => {
  const p = withScenes([scene("movie", [sets("light.desk")])]);
  const at = () => p._map().groups.find((n) => n.scene).section;
  assert.equal(at(), "Office");
  assert.doesNotMatch(p._colsHtml(p._map()), /No area set/); // Home Assistant cannot keep an area for it
  p._hass.entities["scene.movie"] = { platform: "homeassistant", area_id: null };
  assert.match(p._colsHtml(p._map()), /<h2>Office<[\s\S]*data-key="scene\.movie"[\s\S]*No area set/);
  p._hass.entities["scene.movie"].area_id = "kitchen";
  p._data.scenes[0].area_id = "kitchen";
  assert.equal(at(), "Kitchen");
  assert.doesNotMatch(p._colsHtml(p._map()), /No area set/);
  p._hass.entities["scene.movie"].area_id = null;
  p._data.scenes = [scene("movie", [sets("light.desk"), sets("light.a")])];
  assert.equal(at(), "No area");
});

test("the page of a scene: each light, what activates it, and what is broken", () => {
  const p = withScenes(undefined, { controls: [SCENE_WHEEL, SCENE_DUSK] });
  const html = p._sceneHtml("scene.movie");
  assert.match(html, /30%, blue/);
  assert.match(html, /All lamps of House get this setting/);
  assert.match(html, /data-id="scene\.movie\|light\.house">Set each lamp of house separately/);
  assert.match(html, /Activated by[\s\S]*Channel 1 · Double press: activate scene[\s\S]*Wheel[\s\S]*Dusk/);
  assert.match(html, /href="\/config\/scene\/edit\/movie"[^>]*>Edit in Home Assistant/);
  assert.doesNotMatch(html, /needs repair/);
  const old = p._sceneHtml("scene.old");
  assert.match(old, /This scene needs repair[\s\S]*Lamp does not exist any more\. The white tone of b is saved in an old form/);
  assert.match(old, /data-kind="repair-scene"/);
  p._data.scenes = [scene("old", OLD_SCENE.lights, { key: null, edit_url: null })];
  const yaml = p._sceneHtml("scene.old");
  assert.match(yaml, /Change it where it was made/);
  assert.doesNotMatch(yaml, /repair-scene/);
  p._data.scenes = [scene("movie", [sets("light.a", { state: "", brightness: null })], { source: "deconz", known: false, key: null, edit_url: null, group: "light.house" })];
  assert.match(p._sceneHtml("scene.movie"), /The settings are in deCONZ \(Phoscon\)[\s\S]*Belongs to[\s\S]*Change this scene in deCONZ/);
});

test("a scene of another system shows its source", () => {
  const p = withScenes();
  const card = () => p._cardHtml(p._map().all.get("scene.movie"), null, null);
  assert.doesNotMatch(card(), /kind from/);
  assert.match(p._lightHtml("light.a"), /In scenes[\s\S]*>Scene</);
  p._data.scenes.find((s) => s.id === "scene.movie").source = "deconz";
  assert.match(card(), /kind from">deCONZ</);
  assert.match(p._lightHtml("light.a"), /In scenes[\s\S]*>deCONZ scene</);
});

test("the remote, the automation, the light and the group show the scene", () => {
  const p = withScenes(undefined, { controls: [SCENE_WHEEL, SCENE_DUSK] });
  const node = (key) => p._controlNodes().find((n) => n.key === key);
  assert.match(p._remoteHtml(node("r9")), /<h3>Channel 1<\/h3><button[^>]*data-kind="scene" data-id="scene\.movie"[\s\S]*activate scene[\s\S]*Reaches 4 lights/);
  assert.match(p._automationHtml(node("automation.dusk")), /data-kind="scene" data-id="scene\.movie"/);
  assert.match(p._lightHtml("light.a"), /In scenes[\s\S]*movie[\s\S]*30%/);
  assert.match(p._lightHtml("light.c"), /In scenes[\s\S]*Through the group House[\s\S]*30%, blue/);
  assert.match(p._detailHtml("helper:House"), /In scenes[\s\S]*movie/);
});

const BROKEN = { id: "old", name: "old", entities: { "light.gone": { state: "on" } } };
const REPAIRED = { id: "old", name: "old", entities: { "light.a": { state: "on" } } };
function repairing(now = BROKEN) {
  const p = moving(withScenes());
  const sent = [];
  const toasts = [];
  let saved = now;
  const problem = { entity_id: "light.gone", name: "Lamp", problem: "missing", light: true, proposal: "light.a" };
  const made = (choices) => ({ id: "scene:old", kind: "scene", key: "old", name: "old", url: "/x", change: "light.gone" in choices, before: BROKEN, after: choices["light.gone"] ? REPAIRED : { ...BROKEN, entities: {} } });
  p._hass.connection = {
    sendMessagePromise: async (m) => {
      sent.push([m.step, m.choices]);
      if (m.step === "revert") return { ...made({ "light.gone": "light.a" }), before: REPAIRED, after: BROKEN };
      if (m.step === "start") return made(m.choices);
      return structuredClone({ item: made(m.choices), problems: [problem], groups: [], tones: [], lost: m.choices["light.gone"] ? { "light.a": ["color"] } : {}, empty: false });
    },
  };
  p._hass.callApi = async (method, path, body) => {
    sent.push([method, path]);
    if (method === "POST") saved = body;
    return structuredClone(saved);
  };
  p._toast = (message, undo) => toasts.push([message, undo]);
  return { p, sent, toasts, saved: () => saved };
}

test("repair: the light with the same name is proposed, saved through the editor, and undone", async () => {
  const { p, sent, toasts, saved } = repairing();
  p._visit("repair-scene", "scene.old");
  p._pageHtml();
  await settled();
  let html = p._pageHtml();
  assert.match(html, /<option value="light\.a" selected>/);
  assert.match(html, /A light with the same name exists\. Check that it is the correct one/);
  assert.match(html, /Lamp is replaced with a\.[\s\S]*1 scene will change/);
  assert.match(html, /The scene leaves out the color, because this light does not support it/);
  await p._runRepair(p._change);
  assert.deepEqual(saved(), REPAIRED);
  assert.deepEqual(p._page, { kind: "scene", id: "scene.old" });
  assert.equal(toasts[0][0], "old changed");
  await toasts[0][1]();
  assert.deepEqual(saved(), BROKEN);
  assert.equal(toasts[1][0], "Change undone");
  assert.ok(sent.some(([step]) => step === "start"));
});

test("repair: a scene cannot be empty, and nothing changes without a choice", async () => {
  const { p, sent } = repairing();
  p._visit("repair-scene", "scene.old");
  p._pageHtml();
  await settled();
  await p._pickRepair((c) => (c.choices["light.gone"] = ""));
  assert.match(p._pageHtml(), /A scene without an entity is not possible[\s\S]*run-repair" disabled/);
  await p._pickRepair((c) => (c.choices["light.gone"] = "keep"));
  assert.deepEqual(sent.at(-1), ["preview", {}]);
  assert.match(p._pageHtml(), /Nothing is selected[\s\S]*run-repair" disabled/);
});

test("repair: a scene that somebody changed in between is not saved", async () => {
  const { p, saved } = repairing({ ...BROKEN, name: "new name" });
  p._visit("repair-scene", "scene.old");
  p._pageHtml();
  await settled();
  await p._runRepair(p._change);
  assert.equal(saved().name, "new name");
  assert.match(p._pageHtml(), /The scene did not change[\s\S]*It changed a moment ago/);
});

// ---- lights and switches ----

const lampRow = (entity_id, name, state, x = {}) => ({ entity_id, name, state, since: null, before: false, longer: false, keep: false, setting: false, problem: false, uses: [], area_id: null, device_id: null, device: null, protocol: "zigbee", proposals: [], ...x });
const agoDays = (n) => new Date(Date.now() - n * 864e5 - 1000).toISOString();
const LAMP_ROWS = [
  lampRow("light.gone", "Desk lamp", "gone", { problem: true, protocol: null, uses: [{ kind: "scene", key: "s", name: "Evening", url: "/s" }, { kind: "automation", key: "a", name: "Night", url: "/a" }], proposals: [{ entity_id: "light.a", reason: "name" }] }),
  lampRow("light.attic", "Attic", "unavailable", { problem: true, longer: true, before: true, since: agoDays(10) }),
  lampRow("light.xmas", "Christmas", "unavailable", { keep: true, since: agoDays(200) }),
  lampRow("switch.lock", "Child lock", "unavailable", { setting: true, since: agoDays(1) }),
  lampRow("light.a", "a", "ok"),
];
const lampItem = (key, x = {}) => ({ id: `scene:${key}`, kind: "scene", key, name: key, url: "/s", manual: false, change: true, notes: [], before: { entities: { "light.gone": "on" } }, after: { entities: { "light.a": "on" } }, ...x });
const aboutLamp = (entity_id, name) => ({ entity_id, name, area_id: null, device: null, only: true });

// answers: by kind or step of lights/change
function lampPage(answers = {}, now = null) {
  const p = moving(panel(undefined, { "light.a": ["on"], "light.b": ["on"], "switch.p1": ["on"] }));
  const sent = [];
  const toasts = [];
  const saved = [];
  p._toast = (...args) => toasts.push(args);
  p._hass.connection = {
    sendMessagePromise: async (m) => {
      sent.push(m);
      if (m.type === "group_manager/lights") return { lights: structuredClone(LAMP_ROWS), undo: [{ record: "r1", kind: "swap", title: "x, y" }], internal: 2 };
      if (m.type === "group_manager/lights/keep") return { lights: [], undo: [], internal: 0 };
      const answer = answers[m.step] ?? answers[m.kind];
      return structuredClone(typeof answer === "function" ? answer(m) : answer);
    },
  };
  p._hass.callApi = async (method, path, body) => {
    if (method === "POST") return saved.push([path, body]);
    return structuredClone(now || { entities: { "light.gone": "on" } });
  };
  return { p, sent, toasts, saved };
}
const calm = () => new Promise((r) => setTimeout(r, 5));
const tap = (p, action, more = {}) => p._onClick({ target: { closest: () => ({ dataset: { action, ...more.data }, checked: more.checked }) } });

test("lights and switches: the dead ones first, with their uses and what is probably in their place", async () => {
  const { p } = lampPage();
  p._visit("lights", "");
  await calm();
  const html = p._pageHtml();
  assert.match(html, /Needs attention \(2\)[\s\S]*Unavailable \(3\)[\s\S]*All \(4\)/);
  assert.match(html, /Gone, but still used \(1\)[\s\S]*Desk lamp[\s\S]*Probably now: <strong>a<\/strong>[\s\S]*Same name[\s\S]*light\.gone\|light\.a[\s\S]*Used in 1 scene and 1 automation/);
  assert.match(html, /Unavailable for more than 10 days[\s\S]*Still here[\s\S]*Is it still here\?/);
  assert.match(html, /2 places use internal IDs/);
  assert.match(html, /x, y: IDs swapped/);
  assert.doesNotMatch(html, /Christmas|Child lock/);
  await tap(p, "lamp-view", { data: { value: "all" } });
  await tap(p, "lamp-settings", { checked: true });
  assert.match(p._pageHtml(), /Child lock[\s\S]*Christmas[\s\S]*Ask again[\s\S]*Available \(1\)/);
  p._lamps.search = "nothing";
  assert.match(p._pageHtml(), /No results found/);
});

test("lights and switches: still here, for one or for the selected ones", async () => {
  const { p, sent, toasts } = lampPage();
  p._visit("lights", "");
  await calm();
  for (const id of ["light.attic", "light.gone"]) await tap(p, "lamp-pick", { data: { id }, checked: true });
  assert.match(p._pageHtml(), /2 selected[\s\S]*data-id="light\.attic,light\.gone"/);
  await tap(p, "lamp-keep", { data: { id: "", keep: "yes" } });
  assert.deepEqual(sent.at(-1), { type: "group_manager/lights/keep", entities: ["light.attic", "light.gone"], keep: true });
  assert.match(p._pageHtml(), /No problems found/);
  toasts.at(-1)[1](); // Undo
  assert.equal(sent.at(-1).keep, false);
});

const REPLACING = {
  old: aboutLamp("light.gone", "Desk lamp"), new: aboutLamp("light.a", "a"), same: null, how: "places", no_id: null, old_moves: null,
  takes: [{ what: "name", from: "a", to: "Desk lamp" }], take: ["name"], native: [{ id: "deconz:Counter", name: "Counter", source: "deconz" }],
  groups: [{ id: "own:x", name: "House", before: ["light.gone", "light.b"], after: ["light.a", "light.b"] }],
  items: [lampItem("Evening"), lampItem("Night", { change: false, notes: ["blueprint"], before: null, after: null })], names: {},
};

test("replace: select, preview, leave a place, save, and undo", async () => {
  const answers = { preview: (m) => ({ ...REPLACING, how: m.how || "places" }), start: { record: "r2", items: REPLACING.items }, revert: { items: [{ ...lampItem("Evening"), before: { entities: { "light.gone": "on" } } }] }, forget: null };
  const { p, sent, toasts, saved } = lampPage(answers);
  p._visit("lights", "");
  await calm();
  p._visit("replace-light", "light.gone|");
  await calm();
  assert.match(p._pageHtml(), /Replace Desk lamp[\s\S]*Possible matches[\s\S]*light\.a[\s\S]*Same name[\s\S]*Others/);
  await tap(p, "lamp-other", { data: { id: "light.a" } });
  assert.equal(p._page.id, "light.gone|light.a");
  p._pageHtml();
  await calm();
  const html = p._pageHtml();
  assert.match(html, /cannot find out if this is the same device/);
  assert.match(html, /Without Desk lamp, with a/);
  assert.match(html, /Change these yourself[\s\S]*Counter[\s\S]*Change its members in deCONZ[\s\S]*Night[\s\S]*blueprint/);
  assert.match(html, /2 places will change/);
  await tap(p, "lamp-skip", { data: { id: "own:x" }, checked: false });
  assert.match(p._pageHtml(), /1 place will change/);
  await tap(p, "lamp-take", { data: { id: "name" }, checked: false });
  await tap(p, "run-lamp");
  const start = sent.find((m) => m.step === "start");
  assert.deepEqual([start.how, start.take, start.skip], ["places", [], ["own:x"]]);
  assert.deepEqual(saved, [["config/scene/config/Evening", { entities: { "light.a": "on" } }]]);
  assert.match(p._pageHtml(), /a is in the place of Desk lamp[\s\S]*Changed/);
  await toasts.at(-1)[1]();
  assert.deepEqual(sent.filter((m) => m.record).map((m) => m.step), ["revert", "forget"]);
  assert.equal(toasts.at(-1)[0], "Change undone");
});

test("replace: the old ID for the new one tells that everything works again", async () => {
  const review = { ...REPLACING, same: true, how: "id", takes: [], take: [], native: [], groups: [], items: [] };
  const { p, toasts } = lampPage({ preview: review, start: { record: "r", items: [] } });
  p._visit("replace-light", "light.gone|light.a");
  p._pageHtml();
  await calm();
  const html = p._pageHtml();
  assert.match(html, /a gets the ID light\.gone\. Everything that uses this ID works again\.[\s\S]*Only the ID will change\. You can undo this later\./);
  assert.doesNotMatch(html, /No place/);
  await tap(p, "run-lamp");
  assert.match(p._pageHtml(), /a now has the ID light\.gone[\s\S]*Everything that uses this ID works again\./);
  assert.match(toasts.at(-1)[0], /a now has the ID light\.gone/);
});

test("replace: a place that changed in between stays, and can be tried again", async () => {
  const { p, saved } = lampPage({ preview: REPLACING, start: { record: "r", items: REPLACING.items } }, { other: true });
  p._visit("replace-light", "light.gone|light.a");
  p._pageHtml();
  await calm();
  await tap(p, "run-lamp");
  assert.match(p._pageHtml(), /1 place did not change[\s\S]*It changed a moment ago[\s\S]*lamp-retry/);
  p._hass.callApi = async (method, path, body) => (method === "POST" ? saved.push([path, body]) : { entities: { "light.gone": "on" } });
  await tap(p, "lamp-retry");
  assert.equal(saved.length, 1);
  assert.match(p._pageHtml(), /in the place of/);
});

test("replace: a switch in the place of a light becomes a light first", async () => {
  const { p } = lampPage({ preview: () => { throw new Error("no"); } });
  p._visit("replace-light", "light.gone|switch.p1");
  p._pageHtml();
  await calm();
  assert.match(p._pageHtml(), /p1 is a switch[\s\S]*data-kind="as-light" data-id="switch\.p1"/);
});

test("swap: the two with a toggle, and their other entities", async () => {
  const review = { old: aboutLamp("light.a", "a"), new: aboutLamp("light.b", "b"), pairs: [[1, 2], [aboutLamp("sensor.a", "A"), aboutLamp("sensor.b", "B")]].map(([one, two]) => ({ one, two })), alone: [], native: [], groups: [], items: [], names: {} };
  const { p, sent, toasts } = lampPage({ preview: review, start: { record: "r", items: [] } });
  p._visit("swap-lights", "light.a|");
  await calm();
  assert.doesNotMatch(p._pageHtml(), /switch\.p1/); // only lights
  p._visit("swap-lights", "light.a|light.b");
  p._pageHtml();
  await calm();
  const html = p._pageHtml();
  assert.equal(html.match(/role="switch"/g).length, 2);
  assert.match(html, /Also swapped \(1\)[\s\S]*sensor\.a and sensor\.b[\s\S]*continue to work with the same IDs/);
  await tap(p, "run-lamp");
  assert.equal(sent.find((m) => m.step === "start").kind, "swap");
  assert.match(toasts.at(-1)[0], /a and b have each other's ID/);
});

test("remove: a deletion asks first, and the page says what stays", async () => {
  const entities = [{ ...aboutLamp("light.gone", "Desk lamp"), state: "gone", deletes: false }, { ...aboutLamp("light.old", "Old strip"), state: "orphan", deletes: true }];
  const review = { entities, groups: [], items: [], left: [{ kind: "automation", key: "a", name: "Night", url: "/a" }], names: {} };
  const { p, sent } = lampPage({ preview: review, start: { record: "r", items: [] } });
  let asked;
  p._ask = (what, act) => (asked = { ...what, act });
  p._visit("remove-lights", "light.gone,light.old");
  p._pageHtml();
  await calm();
  assert.match(p._pageHtml(), /Remove 2 items[\s\S]*Home Assistant deletes it[\s\S]*Night[\s\S]*You cannot undo a deletion/);
  await tap(p, "run-lamp");
  assert.equal(asked.title, "Delete this entity?");
  assert.ok(!sent.some((m) => m.step === "start"));
  await asked.act();
  assert.ok(sent.some((m) => m.step === "start" && m.kind === "remove"));
});

test("readable IDs: each place can stay", async () => {
  const { p, sent } = lampPage({ preview: { groups: [], items: [lampItem("One"), lampItem("Two")], names: {} }, start: { record: "r", items: [] } });
  p._visit("readable", "");
  p._pageHtml();
  await calm();
  await tap(p, "lamp-skip", { data: { id: "scene:One" }, checked: false });
  assert.match(p._pageHtml(), /1 place will change/);
  await tap(p, "run-lamp");
  assert.deepEqual(sent.find((m) => m.step === "start").skip, ["scene:One"]);
});

const PART = { entity_id: "sensor.gone_power", name: "Power", uses: [{ kind: "dashboard", key: "", name: "Home", url: "/h" }, { kind: "energy", key: "energy", name: "Energy", url: "/config/energy" }], options: [{ entity_id: "sensor.a_power", name: "Power" }, { entity_id: "sensor.a_energy", name: "Energy" }], to: "sensor.a_power" };

test("an automation that is off is in the list, and the list tells it", async () => {
  const { p } = await opened([use("on"), use("off"), use("automation.yaml", { choices: [], left: ["yaml"] })], stored());
  const off = () => p._pageHtml().split("This automation is off.").length - 1;
  assert.equal(off(), 0);
  const automation = (id, state) => ({ state, attributes: { id } });
  p._hass = { ...p._hass, states: { ...p._hass.states, "automation.first": automation("on", "on"), "automation.second": automation("off", "off") } };
  assert.equal(off(), 1);
  assert.match(p._pageHtml(), /edit\/off"(?:(?!edit\/)[\s\S])*This automation is off\./);
  p._hass = { ...p._hass, states: { ...p._hass.states, "automation.yaml": { state: "off", attributes: {} } } };
  assert.equal(off(), 2);
  // a remote that the user removed: only its settings are left
  const wheel = { kind: "bilresa", key: "s", name: "Wheel · CH 1", url: "/config/integrations/integration/ikea_bilresa" };
  assert.doesNotMatch(p._itemRow(wheel, []), /does not exist/);
  assert.match(p._itemRow({ ...wheel, gone: true }, []), /Wheel · CH 1[\s\S]*This remote does not exist any more\. Open IKEA BILRESA, and delete its settings\./);
  // a script with the same id is something else
  assert.equal(p._offItem({ kind: "script", key: "off" }), false);
});

test("replace: the other entities of the device, each with a choice", async () => {
  const energy = lampItem("Energy", { id: "energy:energy", kind: "energy", manual: true, change: false, before: null, after: null });
  const preview = (m) => ({ ...REPLACING, items: [energy], parts: [{ ...PART, to: m.parts?.[PART.entity_id] ?? PART.to }, { ...PART, entity_id: "sensor.gone_x", name: "X", options: [], to: "" }] });
  const { p, sent } = lampPage({ preview, start: { record: "r", items: [] } });
  p._visit("replace-light", "light.gone|light.a");
  p._pageHtml();
  await calm();
  const html = p._pageHtml();
  assert.match(html, /Other entities of the device \(2\)[\s\S]*Used in 1 dashboard and 1 energy dashboard[\s\S]*value="sensor\.a_power" selected[\s\S]*Leave it as it is/);
  assert.match(html, /The new device has nothing for this/);
  assert.match(html, /Change these yourself[\s\S]*Select the new entity in the energy settings/);
  await p._onInput({ type: "change", target: { dataset: { action: "lamp-part", id: PART.entity_id }, value: "" } });
  assert.deepEqual(sent.at(-1).parts, { [PART.entity_id]: "" });
  assert.match(p._pageHtml(), /value="" selected/);
  await tap(p, "run-lamp");
  assert.deepEqual(sent.find((m) => m.step === "start").parts, { [PART.entity_id]: "" });
});

test("lights and switches: a replaced device whose sensor is still used", async () => {
  const { p, sent } = lampPage();
  p._visit("lights", "");
  await calm();
  assert.doesNotMatch(p._pageHtml(), /not complete/);
  p._lamps.data.rest = [{ old: "light.gone", new: "light.a", name: "Plug", parts: ["sensor.x", "sensor.y"] }];
  assert.match(p._pageHtml(), /Replaced, but not complete \(1\)[\s\S]*Plug[\s\S]*sensor\.x[\s\S]*data-id="light\.gone\|light\.a"/);
  await tap(p, "lamp-rest-keep", { data: { id: "sensor.x,sensor.y" } });
  assert.deepEqual(sent.at(-1).entities, ["sensor.x", "sensor.y"]);
});
