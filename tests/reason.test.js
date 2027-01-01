"use strict";
// A refused private copy or update says why, not that the network is down.
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const web = path.join(__dirname, "../core/web/portable");

function load(name, fetch) {
  const context = { window: {}, document: { querySelectorAll: () => [] }, console, fetch, AbortSignal, setTimeout, clearTimeout };
  context.globalThis = context;
  vm.createContext(context);
  vm.runInContext(fs.readFileSync(path.join(web, name), "utf8"), context);
  return context.window;
}

const refused = async () => ({ ok: false, status: 403, json: async () => ({ error: "Login required" }) });
const el = (tag, cls, ...kids) => ({ tag, cls, kids, setAttribute() {} });
const t = (en) => en;

function text(node) {
  return JSON.stringify(node);
}

test("updates say that sign-in is required when the server answers 403", async () => {
  const { StudyUpdates } = load("updates.js", refused);
  const draw = StudyUpdates({
    el, btn: () => ({}), box: el, row: el, p: el, info: el, t, copyBox: el,
    show() {}, page: () => "updates",
  });
  draw();
  await new Promise(done => setTimeout(done, 0));
  const shown = text(draw());
  assert.match(shown, /Sign-in is required/);
  assert.doesNotMatch(shown, /does not answer/);
});

test("the private copy says that sign-in is required when the server answers 403", async () => {
  const { StudyBackup } = load("backup.js", refused);
  let shown = "";
  const view = { replaceChildren(...nodes) { shown = text(nodes); } };
  const draw = StudyBackup({
    el, btn: () => ({}), box: el, row: el, p: el, info: (x) => x, detail: el, input: () => ({}), t, copyBox: el,
    view, show() {}, page: () => "backup", reload: async () => {},
  });
  draw();
  await new Promise(done => setTimeout(done, 0));
  assert.match(shown, /Sign-in is required/);
  assert.doesNotMatch(shown, /Needs a connection/);
});

test("updates reject malformed cached notes before painting and allow another check", async () => {
  const valid = { version: "1.0.0", privateVersion: "qa", privateNotes: { en: [{ title: "Group", items: ["Detail"] }] } };
  const responses = [valid, { ...valid, latest: { notes: { en: "bad" } } },
    { ...valid, privateNotes: { en: [{ title: "Group", items: "bad" }] } },
    { ...valid, privateNotes: { en: ["Flat"] }, latest: { version: "1.1.0", notes: { en: ["New"] } } }];
  const fetch = async () => ({ ok: true, json: async () => responses.shift() });
  const { StudyUpdates } = load("updates.js", fetch);
  let check, shown;
  const draw = StudyUpdates({
    el, btn(label, click) { if (label === "Look now") check = click; return {}; },
    box: el, row: el, p: el, info: el, t, copyBox: el,
    show() { shown = text(draw()); }, page: () => "updates",
  });
  draw();
  await new Promise(done => setTimeout(done, 0));
  assert.match(shown, /Detail/);
  for (let i = 0; i < 2; i++) {
    await check();
    assert.match(shown, /incomplete or invalid/);
    assert.match(shown, /Detail/);
  }
  await check();
  assert.match(shown, /Flat/);
  assert.match(shown, /New/);
  assert.doesNotMatch(shown, /incomplete or invalid/);
});
