"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const take = require("../core/web/portable/takeaway.js");

test("cards reach Anki whole: one line each, three fields, code and quotes safe", () => {
  const text = take.anki([
    { question: 'What does "ls\t-l" do?', answer: "Lists **files**:\n```sh\nls -l | grep <x> && echo\n```\nUse `man ls`.", tag: '"Files" and folders' },
    { question: "#start", answer: "a\r\nb", tag: "" },
  ], "Linux::basics\nII");
  const lines = text.slice(0, -1).split("\n");
  assert.deepEqual(lines.slice(0, 5), ["#separator:tab", "#html:true", "#notetype:Basic", "#deck:Linux:basics II", "#tags column:3"]);
  assert.equal(lines.length, 7);
  for (const l of lines.slice(5)) assert.equal(l.split("\t").length, 3);
  assert.match(lines[5], /&quot;ls {4}-l&quot;/);
  assert.match(lines[5], /<b>files<\/b>:<br><pre>ls -l \| grep &lt;x&gt; &amp;&amp; echo<\/pre>/);
  assert.match(lines[5], /<code>man ls<\/code>\.\tFiles-and-folders$/);
  assert.equal(take.field("Usa `**/src/**` y ```ls -l```"), "Usa <code>**/src/**</code> y <pre>ls -l</pre>");
  assert.equal(lines[6], "&#35;start\ta<br>b\t", "a card is never taken for a comment");
});

test("chapters are shared out in order among the study days", () => {
  const rows = take.sessions([{ title: "A", minutes: 30 }, { title: "B", minutes: 80 }, { title: "C", minutes: 10 }], { minutes: 60, days: 5 }, "2026-12-25");
  assert.deepEqual(rows, [
    { date: "2026-12-25", titles: ["A", "B"], minutes: 60 },
    { date: "2026-12-28", titles: ["B", "C"], minutes: 60 },
  ]);
  assert.equal(take.sessions([{ title: "A", minutes: 100000 }], { minutes: 5, days: 1 }, "2026-01-01").length, take.MOST);
  assert.equal(take.sessions([{ title: "A" }], { minutes: null, days: 5 }, "2026-12-28")[0].minutes, 45);
  assert.deepEqual(take.sessions([], { days: 5 }, "2026-12-28"), []);
});

test("the calendar is valid: folded lines, escaped text, a day that ends after midnight", () => {
  const ics = take.calendar({ id: "linux", title: "Redes, según RFC; año", rows: [{ date: "2026-12-31", titles: ["Señales y ".repeat(12), "B\\C"], minutes: 90 }], start: "23:00",
    exam: "2027-02-01", stamp: "20261227T100000Z", words: { exam: "Examen" } });
  assert.ok(ics.endsWith("END:VCALENDAR\r\n"));
  for (const l of ics.split("\r\n")) assert.ok(Buffer.byteLength(l) <= 75, l);
  const whole = ics.replace(/\r\n /g, "");
  assert.match(whole, /DTSTART:20261231T230000\r\nDTEND:20270101T003000/);
  assert.match(whole, /SUMMARY:Redes\\, según RFC\\; año · /);
  assert.match(whole, /\\nB\\\\C/);
  assert.match(whole, /UID:linux-exam@study-lab[\s\S]*DTSTART;VALUE=DATE:20270201\r\nSUMMARY:Examen · Redes/);
  assert.equal(whole.match(/BEGIN:VEVENT/g).length, 2);
});
