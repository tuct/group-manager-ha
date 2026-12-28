// The panel's logic without a browser: commands, advice, filters, sections, rows, the member picker, save messages.
import assert from "node:assert/strict";
import { test } from "node:test";

let Panel;
globalThis.HTMLElement = class {};
globalThis.customElements = { get: () => null, define: (_name, value) => { Panel = value; } };
await import("../custom_components/group_manager/frontend/group-manager-panel.js");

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
  p._data = { groups, suggestions: [], controls: [], errors: [] };
  p._filter = { search: "", source: "", domain: "", kind: "", show: "", by: "area" };
  p._draft = null;
  p._sel = null;
  p._selSuggestion = null;
  p._selLight = null;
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
const names = (rows) => rows.map((r) => r.group.name);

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
  const html = p._detailHtml.call(Object.assign(p, { _sel: KITCHEN.id }));
  assert.match(html, /data-action="swap"[^>]*>Use Counter</);
});

test("advice: the same members as a native group: use that one, no swap", () => {
  const same = helper("Same", ["light.a", "light.b", "light.c"]);
  const p = panel([COUNTER, same]);
  assert.equal(p._factsOf(same).advice.title, "Can be native: 1 command");
  p._sel = same.id;
  assert.doesNotMatch(p._detailHtml(), /data-action="swap"/);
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

test("filters: source, type, kind, can be faster, search in members and areas", () => {
  const p = panel();
  const shown = (filter) => {
    p._filter = { search: "", source: "", domain: "", kind: "", show: "", by: "area", ...filter };
    return names(p._filtered());
  };
  assert.equal(shown({}).length, 5);
  assert.deepEqual(shown({ source: "deconz" }), ["Counter"]);
  assert.deepEqual(shown({ domain: "switch" }), ["Plugs"]);
  assert.deepEqual(shown({ kind: "native" }), ["Counter"]);
  assert.deepEqual(shown({ show: "faster" }), ["Kitchen", "Living"]);
  assert.deepEqual(shown({ search: "shelf" }), ["Matter"]);
  assert.deepEqual(shown({ search: "kitchen" }), ["Kitchen"]);
});

test("sections: by area with 'No area' last, or by source", () => {
  const p = panel();
  assert.deepEqual(p._sections(p._filtered()).map(([t, l]) => [t, l.length]), [["Kitchen", 1], ["No area", 4]]);
  p._filter.by = "source";
  assert.deepEqual(p._sections(p._filtered()).map(([t]) => t), ["deCONZ", "Home Assistant group"]);
});

test("a row: label, source, hint, and the toggle", () => {
  const p = panel(undefined, { "light.kitchen": ["on"], "light.living": ["unavailable"] });
  const html = p._row({ group: KITCHEN, facts: p._factsOf(KITCHEN) }, true);
  assert.match(html, /Software · 4 commands/);
  assert.match(html, /Home Assistant group · Matter \+ Zigbee/);
  assert.match(html, /Can be hybrid: 2 commands/);
  assert.match(html, /class="toggle on" role="switch"/);
  assert.match(p._toggle(LIVING), /disabled/);
  assert.equal(p._toggle({ ...COUNTER, entity_id: null }), "");
});

test("the detail: members with state and protocol; edit and delete only for helpers", () => {
  const p = panel(undefined, { "light.a": ["on", { friendly_name: "Left" }], "light.b": ["off"] });
  p._sel = KITCHEN.id;
  let html = p._detailHtml();
  assert.match(html, /data-action="light" data-id="light\.a">\s*<span class="m-name">Left</);
  assert.match(html, />On</);
  assert.match(html, />Unavailable</);
  assert.match(html, /data-action="edit"/);
  assert.match(html, /data-action="delete"/);
  p._sel = COUNTER.id;
  html = p._detailHtml();
  assert.doesNotMatch(html, /data-action="(edit|delete)"/);
  assert.match(html, /href="\/config\/x" data-action="navigate">Edit in deCONZ \(Phoscon\)</);
});

test("warnings of a native group", () => {
  const g = native("Garage", [], { entity_id: null, warnings: ["no_entity"] });
  assert.match(panel([g])._detailHtml(), /no entity in Home Assistant/);
});

test("no groups and no results have their own text", () => {
  assert.match(panel([])._listHtml(), /No groups yet/);
  const p = panel();
  p._filter.search = "nothing like this";
  assert.match(p._listHtml(), /No results found/);
});

test("the picker: the group's domain, not the group itself, its members first, then native groups", () => {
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
  ]);
  assert.deepEqual(p._pickerEntities("light", "office", []).map((e) => e.entity_id), ["light.desk"]);
  assert.deepEqual(p._pickerEntities("switch", "", []).map((e) => e.entity_id), ["switch.p1"]);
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
  assert.match(p._row({ group: g, facts: p._factsOf(g) }, false), /&lt;b&gt;x&lt;\/b&gt;/);
  assert.doesNotMatch(p._detailHtml(), /<b>x/);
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
  p._filter.show = "suggested";
  return p;
}

test("suggestions: rows say the type, the members and who uses them", () => {
  const html = suggesting([OUTDOOR, NAMELESS])._suggestedHtml();
  assert.match(html, /Outdoor<\/span>\s*<span class="sub">Switch group · 2 members · Used by 2 automations</);
  assert.match(html, /sofa and floor<\/span>\s*<span class="sub">Light group · 2 members · Used by 1 automation and 1 script</);
});

test("suggestions: search and type filter them", () => {
  const p = suggesting([OUTDOOR, NAMELESS]);
  p._filter.search = "film";
  assert.deepEqual(p._suggestions(), [NAMELESS]);
  p._filter.search = "";
  p._filter.domain = "switch";
  assert.deepEqual(p._suggestions(), [OUTDOOR]);
  p._filter.search = "film";
  assert.match(p._suggestedHtml(), /No results found/);
  assert.match(suggesting([])._suggestedHtml(), /No suggestions yet/);
});

test("a suggestion's detail: links to the automations, the commands, create and dismiss", () => {
  const p = suggesting([OUTDOOR, NAMELESS]);
  let html = p._suggestionHtml();
  assert.match(html, /2 automations switch these switches together/);
  assert.match(html, /href="\/config\/automation\/edit\/automation\.on" data-action="navigate"/);
  assert.match(html, /Software · 2 commands/);
  assert.match(html, /data-action="create-suggested"/);
  assert.match(html, />Dismiss</);
  p._selSuggestion = NAMELESS.id;
  html = p._suggestionHtml();
  assert.match(html, /data-action="more-info" data-entity="script\.film"/);
});

test("a suggestion with a group that has the same members: use that group", () => {
  const p = suggesting([{ ...OUTDOOR, existing: PLUGS.id }], [PLUGS]);
  const html = p._suggestionHtml();
  assert.match(html, /Use Plugs in 2 automations in place of the separate switches/);
  assert.match(html, /data-action="show-group"/);
  assert.doesNotMatch(html, /create-suggested/);
  assert.match(p._suggestedHtml(), /Plugs has the same members/);
});

test("dismissed suggestions show on request", () => {
  const p = suggesting([{ ...OUTDOOR, dismissed: true }]);
  assert.match(p._suggestedHtml(), /No suggestions yet/);
  assert.match(p._suggestedHtml(), /Show dismissed \(1\)/);
  assert.equal(p._currentSuggestion(), null);
  p._dismissedToo = true;
  assert.match(p._suggestedHtml(), /Outdoor/);
  assert.match(p._suggestionHtml(), />Restore</);
});

test("dismiss sends the id, and Undo brings it back", async () => {
  const p = suggesting([OUTDOOR]);
  const sent = [];
  let undo;
  p._hass.connection = { sendMessagePromise: async (m) => sent.push(m) };
  p._show = () => {};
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
  p._renderLive = p._renderEditor = () => {};
  Object.defineProperty(p, "shadowRoot", { value: { querySelector: () => null } });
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
const WHEEL = { name: "Wheel", part: "", press: "", remote: true };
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
  p._selLight = "light.a";
  const html = p._lightHtml(p._lights());
  assert.match(html, /Controlled by[\s\S]*Own[\s\S]*data-action="show-group" data-id="helper:Kitchen"[\s\S]*Cook/);
});

test("groups that contain each other do not hang the controls", () => {
  const p = controlled([control("X", ["light.two"])], [helper("One", ["light.two"]), helper("Two", ["light.one"])]);
  assert.equal(p._controlsOf("light.one").names.length, 1);
});

test("the lights: no groups, no settings of a device unless something controls them, search by remote", () => {
  const p = controlled([control("Hall", ["light.floor"], { triggers: [WHEEL] })]);
  const ids = () => p._lights().map((l) => l.entity_id);
  assert.deepEqual(ids(), ["light.desk", "light.a", "light.floor", "switch.p1"]);
  assert.match(p._lightsHtml(p._lights()), /Controlled by Hall<[\s\S]*No remote or automation found/);
  p._filter.search = "wheel";
  assert.deepEqual(ids(), ["light.floor"]);
  p._filter.search = "zzz";
  assert.match(p._lightsHtml(p._lights()), /No results found/);
  assert.deepEqual(controlled([control("Led", ["switch.led"])])._lights().filter((l) => l.extra).length, 1);
});

test("a group's detail says what controls it, or that nothing was found", () => {
  const p = controlled([control("Cook", ["light.kitchen"]), control("Leave", ["light.house"])]);
  p._sel = KITCHEN.id;
  assert.match(p._detailHtml(), /Controlled by<\/h3>[\s\S]*Cook[\s\S]*Together with[\s\S]*House[\s\S]*Leave/);
  p._sel = COUNTER.id;
  assert.match(p._detailHtml(), /No remote or automation found for this group/);
});

test("a control's row: what it does, trigger, template, date, and its link", () => {
  const p = panel();
  const row = (extra) => p._controlRow(control("A<b>", ["light.a"], extra), "light.a");
  assert.match(row({ triggers: [{ ...WHEEL, part: "Button 1", press: "hold" }], certain: false }), /<button[^>]*more-info[\s\S]*A&lt;b&gt;[\s\S]*>Turn on<\/span><span class="sub">Automation · Started by Wheel \(Button 1, hold\) · Can also control other lights</);
  assert.match(row({ kind: "bilresa", edit_url: "/ikea-bilresa" }), /<a [^>]*href="\/ikea-bilresa"[\s\S]*>Turn on</);
  assert.match(row({ kind: "deconz", entity_id: null }), /^<div/);
  assert.match(row({ kind: "zha", entity_id: null, read_at: "2026-12-28T12:00:00+00:00" }), /Works without Home Assistant · Read on [^<]*2026/);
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
  p._selRemote = "r1";
  const html = p._remoteHtml(p._remotes());
  assert.match(html, /<h3>Button 1<\/h3>[\s\S]*show-group" data-id="helper:Kitchen"[\s\S]*>Press: toggle · Hold: dim up and down<[\s\S]*<h3>Button 2<\/h3>[\s\S]*data-id="light.floor"[\s\S]*>Press: turn off</);
  assert.match(html, /<h3>Button 3<\/h3>[\s\S]*Cook[\s\S]*Double press: starts this automation[\s\S]*<h3>Button 4<\/h3><p class="muted">No use found/);
  assert.match(p._remotesHtml(p._remotes()), /Remotes<\/h2>[\s\S]*Hall[\s\S]*Old remotes<\/h2>[\s\S]*Old/);
  p._filter.search = "cook";
  assert.deepEqual(p._remotes().map((x) => x.name), ["Cube", "Hall"]);
  assert.match(controlled([])._remotesHtml([]), /No remotes yet/);
});

test("remotes that are gone: not counted, folded away, shown on request", () => {
  const gone = { kind: "bilresa", warning: "remote_missing" };
  const p = controlled([control("Cook", ["light.kitchen"]), control("Lost", ["light.kitchen"], gone)]);
  p._sel = KITCHEN.id;
  assert.deepEqual(p._controlsOf("light.kitchen").names, ["Cook"]);
  assert.match(p._detailHtml(), /Show 1 old remote</);
  assert.doesNotMatch(p._detailHtml(), /Lost/);
  p._oldToo = true;
  assert.match(p._detailHtml(), /Hide 1 old remote<[\s\S]*Lost/);
});

test("many controls: two names and the number of the others", () => {
  const p = panel();
  assert.equal(p._controlledBy(["A", "B", "C"]), "Controlled by A, B, and C");
  assert.equal(p._controlledBy(["Left, front", "B"]), "Controlled by Left, front and B");
  assert.equal(p._controlledBy(["A", "B", "C", "D"]), "Controlled by A, B, and 2 more");
});

test("members open on the page: a light, a group; one that is not there, in the dialog", () => {
  const p = controlled([], [COUNTER, helper("Mix", ["light.counter", "light.a", "light.gone"])]);
  assert.match(p._memberRow(member("light.counter")), /data-action="show-group" data-id="deconz:Counter"/);
  assert.match(p._memberRow(member("light.a")), /data-action="light" data-id="light.a"/);
  assert.match(p._memberRow(member("light.gone")), /data-action="more-info" data-entity="light.gone"/);
});

test("ZHA remotes: only with ZHA; reading shows the result or the error", async () => {
  const p = panel();
  assert.equal(p._zhaHtml(), "");
  p._hass.devices = { r: { id: "r", name: "Remote", identifiers: [["zha", "00:11"]] } };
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
