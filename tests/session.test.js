"use strict";
// Piece widths, learned and fading colour, and the session queue.
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const web = path.join(__dirname, "../core/web");
const window = {};
const context = { window, console, matchMedia: () => ({ matches: false }) };
context.globalThis = context;
vm.createContext(context);
for (const name of ["living.js", "session.js"]) vm.runInContext(fs.readFileSync(path.join(web, name), "utf8"), context);
const living = context.window.StudyLiving;
const { fade, light, progress, step, won, gained, hook } = context.window.StudySession;
const same = (actual, expected) => assert.equal(JSON.stringify(actual), JSON.stringify(expected));

const DAY = 86400000;

test("piece widths follow the minutes and still sum to the whole photo", () => {
  const rows = living.group([{ id: "a", title: "A", minutes: 1 }, { id: "b", title: "B", minutes: 3 }]);
  const boxes = living.layout(rows);
  assert.equal(rows.length, 2);
  assert.ok(Math.abs(boxes[0].width - 25) < 0.2);
  assert.ok(Math.abs(boxes[1].width - 75) < 0.2);
  assert.equal(boxes[0].left, 0);
  assert.ok(Math.abs(boxes.reduce((n, b) => n + b.width, 0) - 100) < 0.2);
});

test("a missing length still gets a slice, and sixty chapters stay in one photo", () => {
  const one = living.group([{ id: "a", title: "A" }, { id: "b", title: "B", minutes: 0 }]);
  const even = living.layout(one);
  assert.ok(Math.abs(even[0].width - 50) < 0.2);
  assert.ok(Math.abs(even[1].width - 50) < 0.2);
  const many = Array.from({ length: 60 }, (_, i) => ({ id: "c" + i, title: "Chapter " + i, minutes: i + 1 }));
  const rows = living.group(many);
  assert.ok(rows.length <= 16);
  assert.ok(rows.length >= 2);
  assert.equal(rows.reduce((n, p) => n + p.minutes, 0), many.reduce((n, p) => n + p.minutes, 0));
  assert.ok(Math.abs(living.layout(rows).reduce((n, b) => n + b.width, 0) - 100) < 0.2);
  assert.equal(rows.reduce((n, p) => n + p.memberIds.length, 0), 60);
});

test("learned colour, a half-done chapter and a review that is due", () => {
  assert.equal(living.deriveState({ done: 0, fading: 1 }), "todo");
  assert.equal(living.visual({ done: 0, fading: 1 }).kind, "todo");
  const done = living.visual({ done: 1, fading: 0 });
  assert.equal(done.kind, "done");
  assert.ok(done.brightness >= 1);
  const half = living.visual({ done: 0.5, fading: 0 });
  assert.equal(half.kind, "partial");
  assert.ok(half.brightness < done.brightness);
  const due = living.visual({ done: 1, fading: 1 });
  assert.equal(due.kind, "fading");
  assert.ok(due.saturate < done.saturate);
  assert.equal(living.deriveState({ done: 1, fading: 0.5, state: "fading" }), "fading");
  assert.equal(living.visual({ done: 2, fading: -3 }).kind, "done");
  const invite = living.visual({ done: 0, fading: 0 }, false, true, true);
  assert.equal(invite.invite, true);
  assert.ok(invite.brightness > living.visual({ done: 0, fading: 0 }).brightness);
  assert.equal(light({ done: 1, fading: 0.25 }), 0.75);
});

test("fading comes from the saved review interval", () => {
  const now = 1_000_000_000_000;
  assert.equal(fade(null, now), 0);
  assert.equal(fade({ level: 3, due: now + DAY }, now), 0);
  assert.equal(fade({ level: 0, due: now }, now), 1);
  assert.ok(Math.abs(fade({ level: 2, due: now - 1.5 * DAY }, now) - 0.5) < 1e-9);
  assert.equal(fade({ level: 2, due: now - 10 * DAY }, now), 1);
});

test("a chapter's colour is the part already learned, unless the chapter itself is done", () => {
  const now = 1_000_000_000_000;
  const cards = [{ key: "a" }, { key: "b" }];
  same(progress({ read: false, cards: [], now }), { done: 0, fading: 0 });
  same(progress({ read: true, cards: [], now }), { done: 1, fading: 0 });
  const half = progress({ cards, stats: { a: { level: 2, due: now + DAY } }, now });
  assert.equal(half.done, 0.5);
  assert.equal(half.fading, 0);
  const read = progress({ read: true, cards, stats: { a: { level: 0, due: now }, b: { level: 4, due: now + DAY } }, now });
  assert.equal(read.done, 1);
  assert.equal(read.fading, 0.5);
});

test("a miss comes back once and then leaves the round", () => {
  let pending = [0, 1], misses = {};
  ({ pending, misses } = step(pending, misses, false));
  same(pending, [1, 0]);
  ({ pending, misses } = step(pending, misses, true));
  same(pending, [0]);
  ({ pending, misses } = step(pending, misses, false));
  same(pending, []);
  same(step([3], {}, false).pending, []);
  same(step([4], { 4: 1 }, false).pending, []);
});

test("today's pieces are the ones that gained light, and the hook is a real next question", () => {
  const before = { a: { done: 0, light: 0 }, b: { done: 1, light: 0.4 }, c: { done: 0.2, light: 0.2 } };
  const pieces = [
    { id: "a", title: "Ports", done: 1, fading: 0 },
    { id: "b", title: "Disks", done: 1, fading: 0 },
    { id: "c", title: "Users", done: 0.2, fading: 0 },
    { id: "d", title: "Boot", done: 0, fading: 0 },
  ];
  same(won(before, pieces), ["a", "b"]);
  const gain = gained(before, pieces);
  same(gain.fresh, ["Ports"]);
  same(gain.restored, ["Disks"]);
  same(gain.moved, []);
  const moved = gained({ e: { done: 0.2, light: 0.2 } }, [{ id: "e", title: "Services", done: 0.6, fading: 0 }]);
  same(moved.moved, ["Services"]);
  assert.equal(hook([
    { id: "a", title: "Ports", done: 1, questions: ["Already learned?"] },
    { id: "b", title: "Disks", done: 0, questions: ["", "   "] },
    { id: "c", title: "Users", done: 0.2, questions: ["Why does a service answer locally and not from outside?"] },
  ]).question, "Why does a service answer locally and not from outside?");
  assert.equal(hook([{ id: "a", done: 1, questions: ["x"] }, { id: "b", done: 0, questions: [] }]), null);
});

test("the chapter lights only words that are in its own example", () => {
  const { shared, cut, says } = window.StudySession;
  const text = "The service listens on port 8080. Use `ss` to list the ports.\n\nOSPF needs an area.";
  const words = shared(text, "# port in a comment\nss -tlnp | grep 8080\nrouter ospf 1");
  const has = w => words.some(x => String(x.word || x).toLowerCase() === w);
  assert.ok(has("8080"));
  assert.ok(has("ospf"), "capitals in the text match the order");
  assert.ok(!has("comment") && !has("area"), "nothing that is not in both");
  same(shared("Copy with -r, never mind the rest.", "chmod -R 750 /srv"), [], "-r is not -R");
  same(shared("Read [the guide](https://example.org/systemctl).", "systemctl status"), [], "an address is not an explanation");
  same(shared("", "ls"), []);
  same(shared("text", ""), []);
  const list = words.map(x => x.word || x), pieces = cut(text, list);
  assert.equal(pieces.map(x => x.text).join(""), text, "cutting never loses a letter");
  assert.ok(pieces.some(x => x.word && x.text === "8080"));
  assert.match(says(text, list.find(x => x.toLowerCase() === "8080")), /listens on port 8080/);
  assert.equal(says(text, "nothing"), "");
});

test("practice uses the linked chapter and prerequisites even before any progress", () => {
  const course = { title: "Redes", units: [
    { id: "ip", title: "Direcciones IP" },
    { id: "dns", title: "Resolución de nombres", prereqs: ["ip", "missing"], chunks: ["s"],
      theory: { text: "Los paquetes viajan por la red. DNS traduce nombres a direcciones IP." } }
  ] };
  const ctx = window.StudySession.exerciseContext(course, { unit: "dns", statement: "Configura DNS" });
  assert.equal(ctx.topic, "Resolución de nombres");
  assert.deepEqual([...ctx.before], ["Direcciones IP"]);
  assert.equal(ctx.explanation, "DNS traduce nombres a direcciones IP.");
  assert.equal(window.StudySession.exerciseContext(course, { source: "s" }).topic, ctx.topic);
});

test("practice avoids unrelated material, duplicate prompts and reference answers", () => {
  const course = { title: "Linux", lessons: [
    { title: "Discos", sources: ["a"], summary: "Particiones del sistema" },
    { title: "Procesos", sources: ["b"], summary: "Utiliza ps aux para ver los procesos." }
  ] };
  const context = item => window.StudySession.exerciseContext(course, item);
  assert.equal(context({ source: "b" }).topic, "Procesos");
  assert.equal(context({ source: "b" }).explanation, course.lessons[1].summary);
  assert.equal(context({ sources: ["b"], solution: "ps aux\nwhoami" }).explanation, undefined);
  assert.equal(context({ source: "b", task: course.lessons[1].summary }).explanation, undefined);
  assert.equal(context({ source: "missing" }).topic, "Linux");
  assert.equal(context({}).explanation, undefined);
});

test("old decks skip template gaps, foreign and underspecified shell prompts", () => {
  const {usableCard,usableCommand,exerciseContext} = window.StudySession;
  assert.equal(usableCard({question:"Completa: ____: [Concrete deliverable] WHERE: [File paths]"}),false);
  assert.equal(usableCard({question:"Completa: El protocolo ____ cifra la conexión."}),true);
  for (const task of ["Lister tous les délimiteurs de code","Copier le logo dans l'extension","Scale the service"]) {
    assert.equal(usableCommand({kind:"command",title:"docker · Example",task}),false);
  }
  assert.equal(usableCommand({kind:"command",title:"Server demo01",task:"Restart the server"}),true);
  const item = {kind:"command",task:"Switch to deep reasoning",title:"model · Dynamic model switching",answer:"/model opus",source:"ref"};
  const ctx = exerciseContext({title:"Claude Code",lessons:[{sources:["ref"],title:"Modelos",summary:"Switch to deep reasoning /model opus"}]},item);
  assert.equal(ctx.slash,true);
  assert.equal(ctx.model,"opus");
  const mixed = {title:"Aprender ia con python",exercises:[item,{title:"claude · Prerequisites",task:"Check Claude Code version"}]};
  assert.equal(exerciseContext(mixed,item).claude,false);
  assert.equal(exerciseContext(mixed,{...item,source:undefined}).claude,true);
  assert.equal(usableCard({question:"Which of WHAT, WHERE, HOW asks about location?",answer:"WHERE"}),true);
  assert.equal(usableCard({question:"Completa: Be specific in requests (____, WHERE, HOW, VERIFY) 4.",answer:"WHAT"}),false);
  assert.equal(ctx.topic,"Dynamic model switching");
  assert.equal(ctx.explanation,undefined);
});
