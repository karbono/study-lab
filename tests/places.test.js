"use strict";
// Back and forward: a view or a chapter is an address. A tab, a filter or typing is not.
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const file = path.join(__dirname, "../core/web/portable/places.js");
const window = {};
const context = { window, console, URLSearchParams };
context.globalThis = context;
vm.createContext(context);
vm.runInContext(fs.readFileSync(file, "utf8"), context);
const places = context.window.StudyPlaces;

test("a view and a chapter have an address that reloads to the same place", () => {
  const chapter = { course: "masa", view: "path", item: "horno", q: "" };
  const search = places.address(chapter);
  assert.equal(search, "?course=masa&view=path&item=horno");
  assert.deepEqual(places.parse(search), places.place(chapter));
  assert.equal(places.address({ course: "masa", view: "plan" }), "?course=masa&view=plan");
  assert.equal(places.address({}), "");
});

test("only a view or a chapter adds a history entry", () => {
  const plan = places.place({ course: "masa", view: "plan" });
  const topics = places.place({ course: "masa", view: "path" });
  const chapter = places.place({ course: "masa", view: "path", item: "horno" });
  assert.equal(places.step(plan, topics, "view").view, "path");
  assert.equal(places.step(topics, chapter, "view").item, "horno");
  assert.equal(places.step(chapter, chapter, "view"), null);
  assert.equal(places.step(chapter, { ...chapter, tab: "sources" }, "tab"), null);
  assert.equal(places.step(places.place({ course: "masa", view: "labs" }), { course: "masa", view: "labs", filter: "incident" }, "filter"), null);
  assert.equal(places.step(plan, { ...plan, notes: "hola" }, "type"), null);
});

test("Back closes an open session or dialog and keeps the page and its scroll", () => {
  const here = places.leave({ kind: "place", ...places.place({ course: "masa", view: "path", item: "horno" }) }, 640);
  assert.equal(here.y, 640);
  const closed = places.back(here, true);
  assert.equal(closed.close, true);
  assert.equal(closed.leave, false);
  assert.equal(closed.entry, here);
  const earlier = places.back(here, false);
  assert.equal(earlier.close, false);
  assert.equal(earlier.leave, false);
  assert.equal(earlier.entry.y, 640);
  assert.equal(places.back(null, false).leave, true);
});

test("the course page records the address and lets Back close a layer first", () => {
  const app = fs.readFileSync(path.join(__dirname, "../core/web/portable/app.js"), "utf8");
  const html = fs.readFileSync(path.join(__dirname, "../core/web/portable/index.html"), "utf8");
  const sw = fs.readFileSync(path.join(__dirname, "../core/web/portable/sw.js"), "utf8");
  const pwa = fs.readFileSync(path.join(__dirname, "../core/web/portable/pwa.js"), "utf8");
  assert.match(app, /popstate/);
  assert.match(app, /StudyPlaces/);
  assert.match(app, /dialog\[open\]|session-on/);
  assert.ok(html.indexOf('src="places.js"') > 0 && html.indexOf('src="places.js"') < html.indexOf('src="app.js"'));
  assert.match(sw, /places\.js/);
  assert.match(pwa, /places\.js/);
});

test("removing a course asks with its title and the academy can bring it back", () => {
  const app = fs.readFileSync(path.join(__dirname, "../core/web/portable/app.js"), "utf8");
  const academy = fs.readFileSync(path.join(__dirname, "../core/web/academy.js"), "utf8");
  for (const id of ["aside-course", "delete-course"]) {
    assert.equal(app.split('id: "' + id + '"').length - 1, 1);
  }
  assert.match(app, /¿Quitar «\$\{title\}»\?/);
  assert.match(app, /id: "aside-restore"/);
  assert.match(academy, /Recuperar /);
});
