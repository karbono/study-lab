"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");

const root = path.join(__dirname, "..");
const flowSrc = fs.readFileSync(path.join(root, "core/web/flow.js"), "utf8");
const styleSrc = fs.readFileSync(path.join(root, "core/web/style.css"), "utf8");
const portableStyleSrc = fs.readFileSync(path.join(root, "core/web/portable/style.css"), "utf8");
const appSrc = fs.readFileSync(path.join(root, "core/web/portable/app.js"), "utf8");
const indexHtml = fs.readFileSync(path.join(root, "core/web/portable/index.html"), "utf8");
const loginHtml = fs.readFileSync(path.join(root, "core/web/login.html"), "utf8");
// The edition that is shared has its own door.
const otherLogin = ["distribution/login.html"].map(x => path.join(root, x)).filter(x => fs.existsSync(x)).map(x => [x, fs.readFileSync(x, "utf8")]);

test("StudyFlow exports still and guards entrance animations", () => {
  assert.match(flowSrc, /function still\(host, paint\)/);
  assert.match(flowSrc, /still\.clear = clearMinHeight/);
  assert.match(flowSrc, /return \{[^}]*\bstill\b[^}]*\}/);
  assert.match(flowSrc, /document\.body\.classList\.contains\("still"\)/);
});

test("body.still suppresses entrance animations without touching infinite or scroll-driven animations", () => {
  const animRule = styleSrc.match(/body\.still[\s\S]*?animation:\s*none\s*!important;\s*\}/)?.[0] || "";
  const transRule = styleSrc.match(/body\.still[\s\S]*?transition:\s*none\s*!important;\s*\}/)?.[0] || "";
  assert.ok(animRule.includes(".hint.open"), "anim rule covers .hint.open");
  assert.ok(animRule.includes(".living-stage.is-entering"), "anim rule covers .living-stage.is-entering");
  assert.ok(animRule.includes("body.still .ac-pin::before"), "pseudo-element .ac-pin::before is standalone");
  assert.ok(!/:is\([^)]*::/.test(animRule), "no pseudo-element inside :is() for animations");
  assert.ok(transRule.includes("body.still details.card > summary::after"), "pseudo-element summary::after is standalone");
  assert.ok(!/:is\([^)]*::/.test(transRule), "no pseudo-element inside :is() for transitions");
  assert.ok(!animRule.includes(".job-dot") && !transRule.includes(".job-dot"));
  assert.ok(!animRule.includes(".stretch") && !transRule.includes(".stretch"));
  assert.ok(!animRule.includes("machine-note.working") && !transRule.includes("machine-note.working"));
  assert.match(styleSrc, /html\s*\{[^}]*background:\s*var\(--bg\)/);
});

test("HTML sets dark and light background before external stylesheets", () => {
  for (const [name, html] of [["portable/index.html", indexHtml], ["login.html", loginHtml], ...otherLogin]) {
    const styleAt = html.search(/html\{background:#[0-9a-f]{6};color-scheme:dark\}html\[data-theme="light"\]\{background:#[0-9a-f]{6};color-scheme:light\}/i);
    assert.ok(styleAt > 0, `${name} sets early html background`);
    const colors = html.slice(styleAt).match(/#[0-9a-f]{6}/ig);
    const brightness = hex => hex.slice(1).match(/../g).reduce((sum, c) => sum + parseInt(c, 16), 0);
    assert.ok(brightness(colors[0]) < 300 && brightness(colors[1]) > 500, name);
    const linkAt = html.indexOf('<link rel="stylesheet"');
    assert.ok(styleAt < linkAt, `${name} sets early html background before stylesheet link`);
  }
});

test("create view uses sticky seek dock and does not scrollIntoView in working", () => {
  assert.match(portableStyleSrc, /\.seek-dock\{[^}]*position:sticky/);
  assert.match(portableStyleSrc, /--above/);
  const workingFn = appSrc.match(/async function working\([\s\S]*?\n\}/)?.[0] || "";
  assert.ok(workingFn.length > 0);
  assert.ok(!workingFn.includes("scrollIntoView"));
  const beforeTry = workingFn.split(/\btry\s*\{/)[0] || "";
  assert.ok(!/\bshow\s*\(\s*["']create["']/.test(beforeTry), "working() must not repaint before try");
});

function makeStillHarness() {
  const vm = require("node:vm");
  const bodyClasses = new Set();
  const rafs = [];
  const doc = {
    activeElement: { tagName: "BUTTON" },
    body: {
      classList: {
        add(c) { bodyClasses.add(c); },
        remove(c) { bodyClasses.delete(c); },
        contains(c) { return bodyClasses.has(c); },
      },
    },
    documentElement: { scrollHeight: 900 },
    addEventListener() {},
  };
  const win = {
    scrollX: 0,
    scrollY: 0,
    innerHeight: 600,
    document: doc,
    location: { search: "" },
    scrollTo() {},
    addEventListener() {},
    removeEventListener() {},
    requestAnimationFrame(cb) { rafs.push(cb); return rafs.length; },
    getComputedStyle: () => ({ position: "static" }),
    performance: { now: () => 1000 },
    matchMedia: () => ({ matches: false }),
    StudyAcademy: { el: () => ({}), button: () => ({}), icon: () => ({}), t: x => x, time: x => x },
    clearTimeout,
    setTimeout,
  };
  win.window = win;
  vm.runInNewContext(flowSrc, win);
  return { win, bodyClasses, rafs };
}

test("still preserves selection and direction on unfocused text fields without stealing focus", () => {
  const makeField = (tag, id, value, selStart, selEnd, dir, scrollTop = 0) => ({
    tagName: tag,
    id,
    type: tag === "INPUT" ? "text" : "",
    dataset: {},
    value,
    selectionStart: selStart,
    selectionEnd: selEnd,
    selectionDirection: dir,
    scrollTop,
    scrollLeft: 0,
    focused: false,
    getAttribute(name) { return name === "id" ? id : null; },
    focus() { this.focused = true; },
    setSelectionRange(s, e, d) { this.selectionStart = s; this.selectionEnd = e; this.selectionDirection = d || "none"; },
  });
  const oldTa = makeField("TEXTAREA", "note-area", "hello quiet world", 6, 11, "backward", 24);
  const newTa = makeField("TEXTAREA", "note-area", "hello quiet world", 0, 0, "none", 0);
  let currentFields = [oldTa];
  const host = {
    style: {},
    offsetHeight: 300,
    contains: () => false,
    getBoundingClientRect: () => ({ height: 300, width: 400, top: 0, bottom: 300 }),
    querySelectorAll: sel => sel === "input, textarea" ? currentFields : [],
    querySelector: () => null,
    replaceChildren() {},
  };
  const { win, bodyClasses, rafs } = makeStillHarness();
  win.StudyFlow.still(host, () => { currentFields = [newTa]; });
  assert.equal(newTa.selectionStart, 6);
  assert.equal(newTa.selectionEnd, 11);
  assert.equal(newTa.selectionDirection, "backward");
  assert.equal(newTa.scrollTop, 24);
  assert.equal(newTa.focused, false);
  assert.equal(bodyClasses.has("still"), true);
  // First rAF keeps body.still; second rAF releases it.
  rafs.splice(0).forEach(cb => cb());
  assert.equal(bodyClasses.has("still"), true);
  rafs.splice(0).forEach(cb => cb());
  assert.equal(bodyClasses.has("still"), false);
});

test("still handles nested calls and cleans up on thrown exceptions", () => {
  const mkHost = () => ({
    style: { minHeight: "" },
    offsetHeight: 200,
    contains: () => false,
    getBoundingClientRect: () => ({ height: 200, width: 400, top: 0, bottom: 200 }),
    querySelectorAll: () => [],
    querySelector: () => null,
    replaceChildren() {},
  });
  const outer = mkHost(), inner = mkHost();
  const { win, bodyClasses, rafs } = makeStillHarness();
  win.scrollY = 120;
  win.StudyFlow.still(outer, () => {
    win.StudyFlow.still(inner, () => {});
    assert.equal(inner.style.minHeight, "");
    assert.equal(bodyClasses.has("still"), true);
  });
  rafs.splice(0).forEach(cb => cb());
  rafs.splice(0).forEach(cb => cb());
  assert.equal(bodyClasses.has("still"), false);

  assert.throws(() => {
    win.StudyFlow.still(outer, () => { throw new Error("boom"); });
  }, /boom/);
  assert.equal(bodyClasses.has("still"), false);
  assert.equal(outer.style.minHeight, "");
});
