"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const { pace, DEFAULTS, PARTS, FORMATS, wanted, formatOf, needs, examsFor } = require("../core/web/survey.js");
const TODAY = "2026-12-22";
const plan = extra => ({ ...DEFAULTS, minutes: 30, ...extra });

test("nobody has to know how much time they will have", () => {
  assert.equal(DEFAULTS.minutes, null);
  const free = pace(plan({ minutes: null }), 300, TODAY);
  assert.deepEqual([free.fits, free.finish, free.minutes, free.over], ["open", null, null, false]);
  // With a date it says what it takes each day, without blaming anybody.
  const dated = pace(plan({ minutes: null, date: "2027-01-01" }), 300, TODAY);
  assert.deepEqual([dated.fits, dated.minutes, dated.move], ["open", 40, null]);
  assert.equal(pace(plan({ minutes: null, date: TODAY }), 300, TODAY).minutes, Infinity);
  assert.equal(pace(plan({ minutes: null, date: "2026-12-21" }), 300, TODAY).over, true);
  assert.deepEqual([pace(plan({ minutes: null, hours: 2 }), 200, TODAY).fits, pace(plan({ minutes: null, hours: 9 }), 200, TODAY).fits], ["no", "yes"]);
});
test("without a date or a limit it only says when it would end", () => {
  const p = pace(plan({ minutes: 30, days: 7 }), 300, TODAY);
  assert.equal(p.fits, "open");
  assert.equal(p.finish, "2027-01-01");
  assert.equal(pace(null, 300, TODAY), null);
});
test("the date decides between yes, just about and no", () => {
  const at = need => pace(plan({ minutes: 60, days: 7, date: "2027-01-01" }), need, TODAY);
  assert.equal(at(0).have, 600);
  assert.equal(at(510).fits, "yes");
  assert.equal(at(511).fits, "tight");
  assert.equal(at(601).fits, "no");
});
test("an hour limit counts even when the date is far", () => {
  const p = pace(plan({ hours: 2, date: "2027-12-01" }), 200, TODAY);
  assert.deepEqual([p.have, p.fits, p.limit], [120, "no", true]);
  assert.equal(pace(plan({ hours: 2 }), 100, TODAY).fits, "yes");
});
test("today and past dates leave no time", () => {
  assert.deepEqual([pace(plan({ date: TODAY }), 10, TODAY).have, pace(plan({ date: TODAY }), 10, TODAY).over], [0, false]);
  assert.equal(pace(plan({ date: "2026-12-21" }), 10, TODAY).over, true);
});
test("every suggested change is enough by itself", () => {
  for (const minutes of [10, 30, 45, 120]) for (const days of [1, 3, 5, 7]) for (const need of [40, 205, 1700]) for (const date of ["2026-12-25", "2027-01-20", "2027-06-01"]) {
    const base = plan({ minutes, days, date }), p = pace(base, need, TODAY);
    if (p.fits === "yes") continue;
    const say = JSON.stringify({ minutes, days, need, date, p });
    assert.equal(pace({ ...base, date: p.move }, need, TODAY).fits, "yes", "date " + say);
    if (p.minutes) assert.equal(pace({ ...base, minutes: p.minutes }, need, TODAY).fits, "yes", "minutes " + say);
    if (p.days) assert.equal(pace({ ...base, days: p.days }, need, TODAY).fits, "yes", "days " + say);
  }
});

test("the length of a course follows what the learner wants of it", () => {
  const rows = [{ reading: 40, minutes: { examples: 10, videos: 30, exercises: 20, tries: 0, tests: 8 }, has: { summary: 1 } }, { reading: 5, minutes: { examples: 2, videos: 0, exercises: 0, tries: 10, tests: 2 } }];
  const all = needs(rows, null);
  assert.deepEqual([all.reading, all.videos, all.practice, all.review, all.total], [57, 30, 30, 10, 127]);
  assert.deepEqual(all.each, [108, 19]);
  assert.equal(needs(rows, FORMATS.theory).total, 57 + 10);  // the examples are also tried
  assert.equal(needs(rows, FORMATS.practice).total, 127 - 30);
  assert.equal(needs(rows, FORMATS.notes).reading, 10 + 5);  // the second has no summary: it is read whole
  assert.equal(needs([], null).total, 0);
});
test("each format is recognised, and any other choice is the learner's own", () => {
  for (const [k, x] of Object.entries(FORMATS)) assert.equal(formatOf({ ...DEFAULTS, ...x }), k);
  assert.equal(formatOf(undefined), "full");
  assert.equal(formatOf({ parts: ["tests"], main: "" }), "own");
  assert.deepEqual(wanted({ parts: null }), PARTS);
  assert.deepEqual(wanted({ parts: [] }), []);
  const server = require("node:fs").readFileSync(require("node:path").join(__dirname, "../core/importer/survey.py"), "utf8").match(/^PARTS = \((.*?)\)/m)[1];
  assert.deepEqual(server.match(/\w+/g), PARTS);
});

test("formatChoice highlights the explanation when the preset main part is missing, and planQuestions marks today clearly", () => {
  const mk = (tag, cls = "", ...kids) => {
    const node = {
      tag, className: cls, id: "", dataset: {}, attrs: {}, children: [],
      style: {}, hidden: false, disabled: false, checked: false, value: "", textContent: "",
      classList: {
        toggle(k, force) {
          const s = new Set(node.className ? node.className.split(/\s+/) : []);
          const on = force === undefined ? !s.has(k) : !!force;
          on ? s.add(k) : s.delete(k);
          node.className = [...s].join(" ");
          return on;
        },
        contains(k) { return (node.className ? node.className.split(/\s+/) : []).includes(k); },
      },
      setAttribute(k, v) { this.attrs[k] = String(v); },
      append(...more) { for (const m of more.flat()) if (m != null && m !== false) this.children.push(typeof m === "string" ? { textContent: m, children: [], attrs: {}, dataset: {}, querySelectorAll: () => [], querySelector: () => null } : m); },
      replaceWith(next) { node._replaced = next; },
      querySelectorAll(sel) {
        const out = [];
        const walk = x => {
          for (const c of x.children || []) {
            if (sel === ".pick" && c.classList?.contains("pick")) out.push(c);
            walk(c);
          }
        };
        walk(this);
        return out;
      },
      querySelector(sel) {
        if (sel.startsWith("#")) {
          const want = sel.slice(1);
          const find = x => { for (const c of x.children || []) { if (c.id === want) return c; const r = find(c); if (r) return r; } return null; };
          return find(this);
        }
        return null;
      },
    };
    node.append(...kids);
    return node;
  };
  const s = {};
  const vm = require("node:vm");
  const code = require("node:fs").readFileSync(require("node:path").join(__dirname, "../core/web/survey.js"), "utf8");
  const box = { window: s, globalThis: s, StudyAcademy: { iso: () => TODAY }, Date, Object, Array, Set, Number, String, Math, JSON, Intl, module: undefined };
  vm.runInNewContext(code, box);
  const ui = s.StudySurvey({
    el: mk,
    btn: (label, fn) => { const b = mk("button", "", label); b.onclick = fn; return b; },
    row: (...x) => mk("div", "row", ...x),
    info: txt => mk("small", "muted", txt),
    box: (...x) => mk("article", "card", ...x),
    head: txt => mk("h2", "", txt),
    icon: () => mk("svg", "ic"),
    t: (en, es) => es,
    lang: () => "es",
    catalog: () => ({ ai: "offline" }),
  });
  // Practice preset on material without exercises should highlight "La explicación"
  const fc = ui.formatChoice({ ...DEFAULTS, ...FORMATS.practice }, { summary: 0, examples: 2, videos: 0, exercises: 0, tests: 3 }, () => {});
  const mainSet = fc.children.find(c => c.id === "q-main");
  const active = mainSet.querySelectorAll(".pick").filter(b => b.classList.contains("on")).map(b => b.dataset.value);
  assert.deepEqual(active, [""]);
  // Plan with date === today should say "Hoy es la fecha." instead of "0 min hasta el ..."
  const pq = ui.planQuestions({ ...DEFAULTS, minutes: 30, days: 5, date: TODAY });
  const line = pq.find(x => x.className === "plan-line");
  assert.match(line.textContent, /Hoy es la fecha\./);
  delete global.StudyAcademy;
});

test("examsFor ranks matching exams first and includes other option for any topic", () => {
  const k8s = examsFor("kubernetes");
  assert.ok(k8s.matched.some(e => e.id === "cka"));
  assert.equal(k8s.all[0].id, k8s.matched[0].id);
  const py = examsFor("aprender ia con python");
  assert.ok(py.matched.some(e => e.id === "pcep"));
  const aws = examsFor("aws cloud");
  assert.ok(aws.matched.some(e => e.id === "aws-saa" && e.pathId === "aws-architect"));
  const pan = examsFor("pan casero");
  assert.equal(pan.matched.length, 0);
  assert.ok(pan.all.length > 10);
});
