"""Measure flicker, scroll jumps, node reuse, and entrance animations in a real Chromium browser.

Run with:
  STUDY_LANGUAGE=es|en E2E_BROWSER=/path/to/browser.mjs python tests/quiet_browser.py
"""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
CORE = ROOT / "core"

SCRIPT = r"""
import assert from "node:assert/strict";
const { launch } = await import(process.env.E2E_BROWSER);
const base = process.env.BASE;
const lang = process.env.STUDY_LANGUAGE === "en" ? "en" : "es";
const exCourse = process.env.EX_COURSE;
const T = (en, es) => (lang === "es" ? es : en);

const b = await launch();
const errors = [];
const results = [];
const failures = [];

function record(name, ok, detail) {
  results.push({ name, ok, detail });
  console.log(`${ok ? "PASS" : "FAIL"} ${name}: ${detail}`);
  if (!ok) failures.push(`${name}: ${detail}`);
}

const installProbe = () => {
  window.__quietProbe = (() => {
    let emptyFrames = 0;
    let emptyMutations = 0;
    let mutations = 0;
    let entranceAnims = [];
    let infiniteAnims = [];
    let scrollAnims = [];
    let active = false;
    let rafId = 0;
    let obs = null;
    let viewEl = null;

    const IGNORED_NAMES = new Set(["turn", "job-dot", "beat", "pulse", "living-breathe", "opening"]);
    const sampleAnims = () => {
      let anims = [];
      try { anims = document.getAnimations({ subtree: true }); } catch { return; }
      for (const a of anims) {
        const eff = a.effect;
        const timing = eff?.getComputedTiming?.() || {};
        const name = a.animationName || "";
        const target = eff?.target;
        const isScroll = typeof document.timeline !== "undefined" && a.timeline !== document.timeline;
        if (isScroll) {
          scrollAnims.push(name || target?.className || "scroll");
          continue;
        }
        if (timing.iterations === Infinity || IGNORED_NAMES.has(name)) {
          infiniteAnims.push(name || target?.className || "inf");
          continue;
        }
        if (a.playState === "finished" || a.playState === "idle") continue;
        const isTransition = a.constructor?.name === "CSSTransition";
        if (isTransition) {
          const onEntranceProp = /^(width|height|stroke-dasharray)$/.test(a.transitionProperty || "");
          const onEntranceEl = !!(target?.closest?.(".bar, .progress, .sem, .ring-fg, .living-slice"));
          if (!(onEntranceProp || onEntranceEl)) continue;
        }
        const tag = name || (isTransition ? `transition:${a.transitionProperty}` : "waapi");
        const targetDesc = target?.tagName ? `${target.tagName}.${String(target.className || "").split(" ").slice(0, 2).join(".")}` : "";
        const key = `${tag}@${targetDesc}`;
        if (!entranceAnims.includes(key)) entranceAnims.push(key);
      }
    };

    const tick = () => {
      if (!active) return;
      if (viewEl && viewEl.children.length === 0) emptyFrames++;
      sampleAnims();
      rafId = requestAnimationFrame(tick);
    };

    return {
      start() {
        viewEl = document.getElementById("view");
        emptyFrames = 0;
        emptyMutations = 0;
        mutations = 0;
        entranceAnims = [];
        infiniteAnims = [];
        scrollAnims = [];
        active = true;
        obs?.disconnect();
        if (viewEl) {
          obs = new MutationObserver(recs => {
            mutations += recs.length;
            if (viewEl.children.length === 0) emptyMutations++;
          });
          obs.observe(viewEl, { childList: true });
        }
        // Snapshot immediately too in case something started synchronously
        sampleAnims();
        cancelAnimationFrame(rafId);
        rafId = requestAnimationFrame(tick);
      },
      async finish(waitMs = 120) {
        await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(() => setTimeout(r, waitMs))));
        sampleAnims();
        active = false;
        cancelAnimationFrame(rafId);
        obs?.disconnect();
        return {
          emptyFrames,
          emptyMutations,
          mutations,
          entranceAnims,
          infiniteCount: infiniteAnims.length,
          scrollCount: scrollAnims.length,
        };
      },
      snapshotNow() {
        sampleAnims();
        return { emptyFrames, emptyMutations, mutations, entranceAnims: [...entranceAnims] };
      },
    };
  })();
};

const settle = async (p, ms = 180) => {
  await p.evaluate(() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))));
  if (ms) await p.waitForTimeout(ms);
};

const waitStable = async (p) => {
  await p.waitForFunction(() => !document.documentElement.classList.contains("opening"), null, { timeout: 10000 }).catch(() => {});
  await p.waitForFunction(() => {
    const anims = document.getAnimations({ subtree: true });
    return !anims.some(a => {
      if (a.playState === "finished" || a.playState === "idle") return false;
      if (typeof document.timeline !== "undefined" && a.timeline !== document.timeline) return false;
      const t = a.effect?.getComputedTiming?.() || {};
      return t.iterations !== Infinity;
    });
  }, null, { timeout: 1500 }).catch(() => {});
  await settle(p, 120);
};

const fits = async (p, label) => {
  const diff = await p.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  record(`${label} fits`, diff <= 1, `overflow=${diff}px`);
};

async function runViewport(vp) {
  const tag = `${lang}/${vp.width}`;
  console.log(`\n=== Viewport ${tag} ===`);
  const ctx = await b.newContext({
    viewport: vp,
    hasTouch: vp.width < 700,
    serviceWorkers: "block",
    reducedMotion: "no-preference",
  });
  const p = await ctx.newPage();
  p.setDefaultTimeout(8000);
  p.on("pageerror", e => errors.push(`${tag}: ${e.stack || e.message}`));

  const auth = await p.request.post(base + "/api/login", { data: { token: "fixture-only-password" } });
  assert.ok(auth.ok(), "login ok");
  await p.addInitScript(l => {
    localStorage.setItem("study-language", l);
    localStorage.setItem("study-theme", "dark");
  }, lang);
  await p.addInitScript(installProbe);

  // ---- 0. Early HTML background before CSS loads (dark & light) ----
  for (const th of ["dark", "light"]) {
    const want = th === "dark" ? "rgb(8, 12, 15)" : "rgb(238, 240, 243)";
    const ep = await ctx.newPage();
    await ep.addInitScript(t => localStorage.setItem("study-theme", t), th);
    // Fulfill CSS and JS with empty 200s so only the inline theme script and <style> run,
    // without triggering index.html's missing-file reload (which raced with deferred scripts).
    await ep.route("**/*.css*", r => r.fulfill({ status: 200, contentType: "text/css", body: "" }));
    await ep.route("**/*.js*", r => r.fulfill({ status: 200, contentType: "application/javascript", body: "" }));
    await ep.goto(base + "/portable/index.html?view=updates", { waitUntil: "domcontentloaded" });
    const bg = await ep.evaluate(() => getComputedStyle(document.documentElement).backgroundColor);
    record(`${tag} html-bg-${th}-before-css`, bg === want, `bg=${bg} want=${want}`);
    await ep.close();
  }

  // ---- 1. Create course: mode tabs, ready-made filter, image reuse, details, min-height ----
  await p.goto(base + "/portable/index.html?view=create");
  await p.locator("#create-mode-ready").waitFor();
  await waitStable(p);
  await fits(p, `${tag} create-path`);

  const beforeReady = await p.evaluate(() => {
    const btn = document.getElementById("create-mode-ready");
    btn.scrollIntoView({ block: "center" });
    return { y: Math.round(window.scrollY), top: Math.round(btn.getBoundingClientRect().top) };
  });
  await settle(p, 80);
  // Re-read after scroll settles
  const bReady2 = await p.evaluate(() => {
    const btn = document.getElementById("create-mode-ready");
    return { y: Math.round(window.scrollY), top: Math.round(btn.getBoundingClientRect().top) };
  });
  await p.evaluate(() => window.__quietProbe.start());
  await p.click("#create-mode-ready");
  await p.locator(".ready-grid").waitFor();
  const readyStats = await p.evaluate(() => window.__quietProbe.finish(250));
  const afterReady = await p.evaluate(() => {
    const btn = document.getElementById("create-mode-ready");
    return { y: Math.round(window.scrollY), top: Math.round(btn.getBoundingClientRect().top) };
  });
  const readyDy = Math.abs(afterReady.y - bReady2.y);
  const readyDt = Math.abs(afterReady.top - bReady2.top);
  record(
    `${tag} create-mode-ready`,
    (readyDy <= 1 || readyDt <= 1) && readyStats.emptyFrames === 0 && readyStats.emptyMutations === 0 && readyStats.entranceAnims.length === 0,
    `scrollY=${bReady2.y}->${afterReady.y} (dy=${readyDy}) btnTop=${bReady2.top}->${afterReady.top} (dt=${readyDt}) empty=${readyStats.emptyFrames}/${readyStats.emptyMutations} anims=${JSON.stringify(readyStats.entranceAnims)}`
  );
  await fits(p, `${tag} create-ready`);

  // Filter ready-made courses: keep <img> identity and open <details>
  await p.evaluate(() => {
    const firstDet = document.querySelector(".ready-chapters");
    if (firstDet) firstDet.open = true;
    const chip = [...document.querySelectorAll(".ready-toolbar .fchip")].at(-1);
    chip?.scrollIntoView({ block: "center" });
    window.__oldReadyImgs = [...document.querySelectorAll(".ready-cover img")];
    window.__oldDetKeep = firstDet?.dataset.keep || "";
  });
  await settle(p, 80);
  const beforeFilter = await p.evaluate(() => {
    const chip = [...document.querySelectorAll(".ready-toolbar .fchip")].at(-1);
    return { y: Math.round(window.scrollY), top: Math.round(chip?.getBoundingClientRect().top || 0) };
  });
  await p.evaluate(() => window.__quietProbe.start());
  await p.locator(".ready-toolbar .fchip").last().click();
  await settle(p, 150);
  const filterStats = await p.evaluate(() => window.__quietProbe.finish(150));
  const afterFilter = await p.evaluate(() => {
    const chip = [...document.querySelectorAll(".ready-toolbar .fchip")].at(-1);
    const curSet = new Set(document.querySelectorAll(".ready-cover img"));
    const checked = window.__oldReadyImgs.length;
    const reused = window.__oldReadyImgs.filter(img => curSet.has(img)).length;
    const det = window.__oldDetKeep ? document.querySelector('[data-keep="' + CSS.escape(window.__oldDetKeep) + '"]') : null;
    return {
      y: Math.round(window.scrollY),
      top: Math.round(chip?.getBoundingClientRect().top || 0),
      checked,
      reused,
      detOpen: det ? det.open : null,
    };
  });
  const fDy = Math.abs(afterFilter.y - beforeFilter.y);
  const fDt = Math.abs(afterFilter.top - beforeFilter.top);
  record(
    `${tag} ready-filter-reuse`,
    (fDy <= 1 || fDt <= 1) && afterFilter.checked > 0 && afterFilter.reused === afterFilter.checked && afterFilter.detOpen === true && filterStats.emptyFrames === 0 && filterStats.emptyMutations === 0 && filterStats.entranceAnims.length === 0,
    `scrollY=${beforeFilter.y}->${afterFilter.y} (dy=${fDy}) dt=${fDt} imgs=${afterFilter.reused}/${afterFilter.checked} detOpen=${afterFilter.detOpen} empty=${filterStats.emptyFrames}/${filterStats.emptyMutations} anims=${JSON.stringify(filterStats.entranceAnims)}`
  );

  // Switch to shorter "Your material" tab while scrolled down: min-height prevents jumping up
  const beforeOwn = await p.evaluate(() => {
    const btn = document.getElementById("create-mode-own");
    const maxScroll = Math.max(0, document.documentElement.scrollHeight - window.innerHeight);
    const docTop = btn.getBoundingClientRect().top + window.scrollY;
    window.scrollTo(0, Math.min(maxScroll, Math.max(100, Math.round(docTop - 80))));
    return { y: Math.round(window.scrollY), top: Math.round(btn.getBoundingClientRect().top) };
  });
  await settle(p, 80);
  await p.evaluate(() => window.__quietProbe.start());
  await p.click("#create-mode-own");
  await p.locator("#create-course-form").waitFor();
  const ownStats = await p.evaluate(() => window.__quietProbe.finish(180));
  const afterOwn = await p.evaluate(() => ({ y: Math.round(window.scrollY), top: Math.round(document.getElementById("create-mode-own").getBoundingClientRect().top) }));
  const oDy = Math.abs(afterOwn.y - beforeOwn.y);
  const oDt = Math.abs(afterOwn.top - beforeOwn.top);
  record(
    `${tag} create-mode-own-minheight`,
    (oDy <= 1 || oDt <= 1) && ownStats.emptyFrames === 0 && ownStats.emptyMutations === 0 && ownStats.entranceAnims.length === 0,
    `scrollY=${beforeOwn.y}->${afterOwn.y} (dy=${oDy}) dt=${oDt} empty=${ownStats.emptyFrames}/${ownStats.emptyMutations} anims=${JSON.stringify(ownStats.entranceAnims)}`
  );

  // ---- 2. working() in topicCard: no initial repaint, double-click blocked, previous results stay, same status node, sticky .seek-dock ----
  let seekPosts = 0;
  let bringPosts = 0;
  let seekCount = 0;
  await p.route("**/api/import/seek", async r => {
    seekPosts++;
    const n = ++seekCount;
    await new Promise(ok => setTimeout(ok, 300));
    await r.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        about: [`Query ${n}`],
        english: [],
        notices: [],
        simpler: [T("linux", "linux")],
        groups: {
          official: [],
          free: [
            { title: `Result A${n}`, url: `https://example.org/a${n}`, author: "Org", licence: "CC BY 4.0", copy: false, kind: "docs", why: "Test item" },
            { title: `Result B${n}`, url: `https://example.org/b${n}`, author: "Org", licence: "CC BY 4.0", copy: false, kind: "docs", why: "Test item" },
            { title: `Result C${n}`, url: `https://example.org/c${n}`, author: "Org", licence: "CC BY 4.0", copy: false, kind: "docs", why: "Test item" },
            { title: `Result D${n}`, url: `https://example.org/d${n}`, author: "Org", licence: "CC BY 4.0", copy: false, kind: "docs", why: "Test item" },
          ],
          link: [],
          forums: [],
          aside: [],
        },
      }),
    });
  });
  const broughtFolders = [];
  await p.route("**/api/import/inbox", async r => {
    const resp = await r.fetch();
    const json = await resp.json();
    const free = Array.isArray(json.free) ? json.free : [];
    for (const f of broughtFolders) if (!free.includes(f)) free.push(f);
    await r.fulfill({ response: resp, json: { ...json, free } });
  });
  await p.route("**/api/import/bring", async r => {
    bringPosts++;
    if (!broughtFolders.includes("Free - test-quiet")) broughtFolders.push("Free - test-quiet");
    await new Promise(ok => setTimeout(ok, 300));
    await r.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({ folder: "Free - test-quiet" }),
    });
  });

  // Switch back to "path" mode so topicCard(false, submitStep1) renders #create-in-use and #topic-next in .seek-dock
  await p.click("#create-mode-path");
  await p.locator("#create-topic").waitFor();
  await settle(p, 150);
  await p.fill("#create-topic", "linux");
  await p.check("#seek-free");
  await settle(p, 150);
  await p.evaluate(() => {
    window.__seekStatus0 = document.getElementById("seek-status");
    window.__quietProbe.start();
  });
  // Double-click rapidly
  await p.evaluate(() => {
    const b = document.getElementById("seek-go");
    b.click();
    b.click();
  });
  await p.waitForTimeout(100);
  const seekMid = await p.evaluate(() => ({
    muts: window.__quietProbe.snapshotNow().mutations,
    disabled: document.getElementById("seek-go")?.disabled,
    statusText: document.getElementById("seek-status")?.textContent || "",
    sameStatus: document.getElementById("seek-status") === window.__seekStatus0,
  }));
  await p.locator(".seek-results").waitFor();
  const seekEnd = await p.evaluate(() => window.__quietProbe.finish(180));
  const seekSameAfter = await p.evaluate(() => document.getElementById("seek-status") === window.__seekStatus0);
  record(
    `${tag} seek-first-no-start-repaint`,
    seekMid.muts === 0 && seekMid.disabled === true && seekMid.statusText.length > 0 && seekMid.sameStatus && seekSameAfter && seekPosts === 1 && seekEnd.emptyFrames === 0 && seekEnd.entranceAnims.length === 0,
    `midMuts=${seekMid.muts} disabled=${seekMid.disabled} status="${seekMid.statusText}" sameMid=${seekMid.sameStatus} sameAfter=${seekSameAfter} posts=${seekPosts} empty=${seekEnd.emptyFrames} anims=${JSON.stringify(seekEnd.entranceAnims)}`
  );

  // Second search: previous results remain visible mid-flight and #seek-status is the same node
  await p.evaluate(() => {
    window.__seekStatus1 = document.getElementById("seek-status");
    window.__prevResultsText = document.querySelector(".seek-results")?.textContent || "";
    window.__quietProbe.start();
    document.getElementById("seek-go").click();
  });
  await p.waitForTimeout(100);
  const seek2Mid = await p.evaluate(() => ({
    hasResults: !!document.querySelector(".seek-results"),
    sameResultsText: (document.querySelector(".seek-results")?.textContent || "") === window.__prevResultsText,
    sameStatus: document.getElementById("seek-status") === window.__seekStatus1,
    muts: window.__quietProbe.snapshotNow().mutations,
  }));
  await p.waitForFunction(() => {
    const txt = document.querySelector(".seek-results")?.textContent || "";
    return txt.length > 0 && txt !== window.__prevResultsText;
  });
  const seek2End = await p.evaluate(() => window.__quietProbe.finish(180));
  record(
    `${tag} seek-keeps-previous-results`,
    seek2Mid.hasResults && seek2Mid.sameResultsText && seek2Mid.sameStatus && seek2Mid.muts === 0 && seek2End.entranceAnims.length === 0,
    `hasResults=${seek2Mid.hasResults} sameText=${seek2Mid.sameResultsText} sameStatus=${seek2Mid.sameStatus} midMuts=${seek2Mid.muts} anims=${JSON.stringify(seek2End.entranceAnims)}`
  );

  // Add item from seek results: no repaint on start, sticky .seek-dock, same status node, scroll stays put
  await p.evaluate(() => {
    const btn = document.querySelector(".seek-item button");
    btn.scrollIntoView({ block: "center" });
    window.__bringStatus = document.getElementById("seek-status");
    window.__bringBtn = btn;
  });
  await settle(p, 80);
  const beforeBring = await p.evaluate(() => ({
    y: Math.round(window.scrollY),
    top: Math.round(window.__bringBtn.getBoundingClientRect().top),
  }));
  await p.evaluate(() => {
    window.__quietProbe.start();
    window.__bringBtn.click();
  });
  await p.waitForTimeout(100);
  const bringMid = await p.evaluate(() => ({
    muts: window.__quietProbe.snapshotNow().mutations,
    sameStatus: document.getElementById("seek-status") === window.__bringStatus,
    disabled: window.__bringBtn.disabled,
  }));
  await p.waitForFunction(() => !document.getElementById("seek-go")?.disabled && !!document.getElementById("topic-next"));
  const bringEnd = await p.evaluate(() => window.__quietProbe.finish(180));
  const afterBring = await p.evaluate(() => {
    const dock = document.querySelector(".seek-dock");
    const firstBtn = document.querySelector(".seek-item button");
    return {
      y: Math.round(window.scrollY),
      top: Math.round(firstBtn?.getBoundingClientRect().top || 0),
      sameStatus: document.getElementById("seek-status") === window.__bringStatus,
      dockPos: dock ? getComputedStyle(dock).position : "missing",
      hasInUse: !!dock?.querySelector("#create-in-use"),
      hasNext: !!dock?.querySelector("#topic-next"),
    };
  });
  record(
    `${tag} seek-bring-sticky-dock`,
    bringMid.muts === 0 && bringMid.sameStatus && bringMid.disabled && afterBring.sameStatus && afterBring.dockPos === "sticky" && afterBring.hasInUse && afterBring.hasNext && (Math.abs(afterBring.y - beforeBring.y) <= 1 || Math.abs(afterBring.top - beforeBring.top) <= 1) && bringEnd.entranceAnims.length === 0,
    `midMuts=${bringMid.muts} sameMid=${bringMid.sameStatus} sameAfter=${afterBring.sameStatus} dockPos=${afterBring.dockPos} inUse=${afterBring.hasInUse} next=${afterBring.hasNext} scrollY=${beforeBring.y}->${afterBring.y} anims=${JSON.stringify(bringEnd.entranceAnims)}`
  );

  // Ready-made course publish: no initial repaint, persistent #ready-status, double-click blocked
  let exPosts = 0;
  await p.route("**/api/import/example", async r => {
    exPosts++;
    await new Promise(ok => setTimeout(ok, 300));
    await r.fulfill({ status: 409, contentType: "application/json", body: JSON.stringify({ error: "Course already exists" }) });
  });
  await p.click("#create-mode-ready");
  await p.locator(".ready-grid").waitFor();
  await settle(p, 150);
  const pubBtn = p.locator(".ready-actions button.primary").first();
  const pubExists = await pubBtn.count();
  assert.ok(pubExists > 0, "expected a publish button in ready-made courses");
  const pubLabel = (await pubBtn.innerText()).trim();
  assert.match(pubLabel, /publish|publicar/i, `expected publish button label, got "${pubLabel}"`);
  await p.evaluate(() => {
    window.__readySt = document.getElementById("ready-status");
    window.__quietProbe.start();
  });
  await pubBtn.evaluate(b => { b.click(); b.click(); });
  await p.waitForTimeout(100);
  const pubMid = await p.evaluate(() => ({
    muts: window.__quietProbe.snapshotNow().mutations,
    hasSt: !!document.getElementById("ready-status"),
    sameSt: document.getElementById("ready-status") === window.__readySt,
  }));
  await p.waitForTimeout(450);
  const pubEnd = await p.evaluate(() => window.__quietProbe.finish(150));
  const pubSameAfter = await p.evaluate(() => document.getElementById("ready-status") === window.__readySt);
  record(
    `${tag} ready-publish-in-place`,
    pubMid.hasSt && pubMid.muts === 0 && pubMid.sameSt && pubSameAfter && exPosts === 1 && pubEnd.entranceAnims.length === 0,
    `hasSt=${pubMid.hasSt} midMuts=${pubMid.muts} sameMid=${pubMid.sameSt} sameAfter=${pubSameAfter} posts=${exPosts} anims=${JSON.stringify(pubEnd.entranceAnims)}`
  );
  await p.unroute("**/api/import/seek");
  await p.unroute("**/api/import/bring");
  await p.unroute("**/api/import/inbox");
  await p.unroute("**/api/import/example");

  // ---- 3. updates.js: same status node, zero repaints while polling, reload back to ?view=updates ----
  let updPoll = 0;
  let updStarted = false;
  let releaseReload = null;
  let reloadReady = false;
  const reloadGate = new Promise(r => { releaseReload = r; });
  await p.route("**/api/update", async r => {
    const req = r.request();
    if (req.method() === "POST") {
      updStarted = true;
      await new Promise(ok => setTimeout(ok, 120));
      return r.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({ version: "1.0.3", enabled: true, official: true, automatic: true, step: "download", latest: { version: "1.0.4", date: "2026-12-27", notes: { es: ["Mejora"], en: ["Fix"] } } }),
      });
    }
    if (!updStarted) {
      return r.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({ version: "1.0.3", enabled: true, official: true, automatic: true, latest: { version: "1.0.4", date: "2026-12-27", notes: { es: ["Mejora"], en: ["Fix"] } } }),
      });
    }
    updPoll++;
    const steps = ["try", "save", "restart"];
    if (updPoll <= steps.length) {
      return r.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({ version: "1.0.3", enabled: true, official: true, automatic: true, step: steps[updPoll - 1], latest: { version: "1.0.4", date: "2026-12-27", notes: { es: ["Mejora"], en: ["Fix"] } } }),
      });
    }
    reloadReady = true;
    await reloadGate;
    return r.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({ version: "1.0.4", enabled: true, official: true, automatic: true, latest: null }),
    });
  });

  await p.goto(base + "/portable/index.html?view=updates");
  await p.locator("#update-now").waitFor();
  await waitStable(p);
  await fits(p, `${tag} updates`);
  await p.evaluate(() => {
    window.__updSt = document.querySelector('#view [role="status"]');
    window.__updSeen = new Set();
    window.__updSame = true;
    window.__updTimer = setInterval(() => {
      const cur = document.querySelector('#view [role="status"]');
      if (cur !== window.__updSt) window.__updSame = false;
      if (cur && cur.textContent.trim()) window.__updSeen.add(cur.textContent.trim());
    }, 80);
    window.__quietProbe.start();
  });
  const navAfterReload = p.waitForNavigation({ waitUntil: "domcontentloaded", timeout: 15000 });
  await p.click("#update-now");
  await p.waitForFunction(() => window.__updSeen.size >= 3, null, { timeout: 10000 });
  const deadline = Date.now() + 10000;
  while (!reloadReady && Date.now() < deadline) await new Promise(r => setTimeout(r, 50));
  await p.waitForTimeout(120);
  const updBeforeReload = await p.evaluate(() => {
    clearInterval(window.__updTimer);
    return {
      same: window.__updSame,
      texts: [...window.__updSeen],
      snap: window.__quietProbe.snapshotNow(),
    };
  });
  releaseReload();
  await navAfterReload;
  await p.waitForFunction(() => location.search.includes("view=updates"));
  await p.locator("#view").waitFor();
  record(
    `${tag} updates-poll-same-node`,
    updBeforeReload.same && updBeforeReload.texts.length >= 2 && updBeforeReload.snap.mutations === 0 && updBeforeReload.snap.entranceAnims.length === 0,
    `same=${updBeforeReload.same} texts=${updBeforeReload.texts.length} muts=${updBeforeReload.snap.mutations} empty=${updBeforeReload.snap.emptyFrames} anims=${JSON.stringify(updBeforeReload.snap.entranceAnims)} afterUrl=${p.url()}`
  );
  await p.unroute("**/api/update");

  // ---- 4. backup.js: same status node & no start repaint ----
  await p.route("**/api/backup", async r => {
    if (r.request().method() === "POST") {
      await new Promise(ok => setTimeout(ok, 300));
      return r.fulfill({ status: 409, contentType: "application/json", body: JSON.stringify({ error: "url" }) });
    }
    return r.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ available: true, connected: false, on: false }) });
  });
  await p.goto(base + "/portable/index.html?view=backup");
  await p.locator("#backup-connect").waitFor();
  await waitStable(p);
  await fits(p, `${tag} backup`);
  await p.evaluate(() => {
    window.__bakSt = document.querySelector('#view [role="status"]');
    window.__quietProbe.start();
    document.getElementById("backup-connect").click();
  });
  await p.waitForTimeout(100);
  const bakMid = await p.evaluate(() => ({
    muts: window.__quietProbe.snapshotNow().mutations,
    same: document.querySelector('#view [role="status"]') === window.__bakSt,
    text: document.querySelector('#view [role="status"]')?.textContent || "",
  }));
  await p.waitForFunction(() => !document.getElementById("backup-connect")?.disabled);
  const bakEnd = await p.evaluate(() => window.__quietProbe.finish(150));
  const bakSameAfter = await p.evaluate(() => document.querySelector('#view [role="status"]') === window.__bakSt);
  record(
    `${tag} backup-same-node`,
    bakMid.muts === 0 && bakMid.same && bakSameAfter && bakMid.text.length > 0 && bakEnd.entranceAnims.length === 0,
    `midMuts=${bakMid.muts} sameMid=${bakMid.same} sameAfter=${bakSameAfter} text="${bakMid.text}" anims=${JSON.stringify(bakEnd.entranceAnims)}`
  );
  await p.unroute("**/api/backup");

  // ---- 5. machines.js: Proxmox poll keeps same status node without #view repaint, tiles keep scroll ----
  let pvePoll = 0;
  const mockMachines = step => ({
    machines: [{ id: "m1", name: "vm1", host: "192.0.2.10", port: 22, user: "study", seen: true, caps: ["files", "root"], os: "Linux", fingerprint: "SHA256:abc", source: "own", vm: 100 }],
    key: "ssh-ed25519 AAA", command: "echo hi", bundled: false, plan: [],
    catalogue: { systems: [{ id: "almalinux-10", name: "AlmaLinux 10", needs: 1 }], groups: ["web"], software: [{ id: "nginx", name: "Nginx", group: "web", memory: 1024 }] },
    proxmox: { connected: true, node: "pve", cpu: 3, max: 3, vms: [{ id: 100, name: "vm1", state: "running", ready: true }], job: { state: "running", vm: 100, step, item: step === "software" ? "nginx" : "" } },
  });
  await p.route("**/api/labs*", r => r.fulfill({
    status: 200,
    contentType: "application/json",
    body: JSON.stringify({ canConnect: true, direct: true, machine: { id: "m1", name: "vm1", host: "192.0.2.10", port: 22, user: "study", seen: true, caps: ["files", "root"] }, machineCaps: ["files", "root"], config: { mode: "machine", machine: "m1", caps: [], configured: true }, caps: ["files"], defaults: { theory: [], ssh: ["files"], vm: ["files"], container: ["files"] }, labs: {} }),
  }));
  await p.route("**/api/machines", r => {
    const steps = ["download", "software", "tools"];
    const step = steps[Math.min(pvePoll++, steps.length - 1)];
    return r.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(mockMachines(step)) });
  });
  await p.route("**/api/devices", r => r.fulfill({
    status: 200,
    contentType: "application/json",
    body: JSON.stringify({ devices: [], catalogue: { groups: ["firewall"], platforms: [{ id: "fortios", name: "FortiGate", group: "firewall", reach: "ssh", port: 22 }] } }),
  }));
  await p.goto(base + `/portable/index.html?course=${exCourse}&view=target`);
  await p.locator(".machine-board").waitFor();
  await waitStable(p);
  await fits(p, `${tag} target`);
  await p.evaluate(() => {
    window.__mSt = document.querySelector(".machine-board .machine-note.working");
    window.__mTexts = new Set([window.__mSt?.textContent || ""]);
    window.__mSame = !!window.__mSt;
    window.__mObs = setInterval(() => {
      const cur = document.querySelector(".machine-board .machine-note.working");
      if (cur !== window.__mSt) window.__mSame = false;
      if (cur?.textContent) window.__mTexts.add(cur.textContent.trim());
    }, 100);
    window.__quietProbe.start();
  });
  await p.waitForFunction(() => window.__mTexts.size >= 2, null, { timeout: 10000 });
  const mPoll = await p.evaluate(async () => {
    clearInterval(window.__mObs);
    return { same: window.__mSame, texts: [...window.__mTexts], stats: await window.__quietProbe.finish(100) };
  });
  record(
    `${tag} machines-poll-same-node`,
    mPoll.same && mPoll.texts.length >= 2 && mPoll.stats.mutations === 0 && mPoll.stats.entranceAnims.length === 0,
    `same=${mPoll.same} texts=${JSON.stringify(mPoll.texts)} muts=${mPoll.stats.mutations} anims=${JSON.stringify(mPoll.stats.entranceAnims)}`
  );
  // Click way tile while scrolled down
  await p.evaluate(() => {
    const t = document.querySelector('[data-way="lab"]');
    t?.scrollIntoView({ block: "center" });
    window.__wayBtn = t;
  });
  await settle(p, 80);
  const wayBefore = await p.evaluate(() => ({ y: Math.round(window.scrollY), top: Math.round(window.__wayBtn.getBoundingClientRect().top) }));
  await p.evaluate(() => { window.__quietProbe.start(); window.__wayBtn.click(); });
  const wayStats = await p.evaluate(() => window.__quietProbe.finish(150));
  const wayAfter = await p.evaluate(() => ({ y: Math.round(window.scrollY), top: Math.round(document.querySelector('[data-way="lab"]').getBoundingClientRect().top) }));
  record(
    `${tag} machines-way-tile`,
    (Math.abs(wayAfter.y - wayBefore.y) <= 1 || Math.abs(wayAfter.top - wayBefore.top) <= 1) && wayStats.emptyFrames === 0 && wayStats.entranceAnims.length === 0,
    `scrollY=${wayBefore.y}->${wayAfter.y} btnTop=${wayBefore.top}->${wayAfter.top} empty=${wayStats.emptyFrames} anims=${JSON.stringify(wayStats.entranceAnims)}`
  );
  await p.unroute("**/api/labs*");
  await p.unroute("**/api/machines");
  await p.unroute("**/api/devices");

  // ---- 6. finder.js + mobile sticky bar clearance inside ?course=<id>&view=add&find ----
  let foundPoll = 0;
  let collectStarted = false;
  await p.route("**/api/import/find", r => r.fulfill({
    status: 200,
    contentType: "application/json",
    body: JSON.stringify({
      failed: [],
      results: [
        { site: "wikibooks", ref: "w1", title: "Linux Book", author: "A", where: "Wikibooks", kind: "book", lang, year: "2025", licence: "CC BY-SA", terms: "https://example.org", url: "https://example.org/1", note: "Free" },
        { site: "wikibooks", ref: "w2", title: "Linux Notes", author: "B", where: "Wikibooks", kind: "docs", lang, year: "2025", licence: "CC BY-SA", terms: "https://example.org", url: "https://example.org/2", note: "Free" },
      ],
    }),
  }));
  await p.route("**/api/import/collect", r => {
    collectStarted = true;
    return r.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({ job: { key: "j1", state: "working", done: 0, total: 2 } }),
    });
  });
  await p.route("**/api/import/found", r => {
    if (!collectStarted) return r.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ job: null }) });
    foundPoll++;
    if (foundPoll === 1) return r.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ job: { key: "j1", state: "working", done: 1, total: 2 } }) });
    return r.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ job: { key: "j1", state: "done", done: 2, total: 2, folder: "Free - test-f", brought: [{ title: "Linux Book" }], failed: [] } }) });
  });
  await p.goto(base + `/portable/index.html?course=${exCourse}&view=add&find`);
  await p.locator("#find-text").waitFor();
  await waitStable(p);
  await fits(p, `${tag} add-find`);
  await p.fill("#find-text", "linux");
  await p.click("#find-go");
  await p.locator("#find-results input[type=checkbox]").first().waitFor();
  await p.locator("#find-results input[type=checkbox]").first().check();
  await p.locator("#find-results input[type=checkbox]").nth(1).check();
  await p.evaluate(() => {
    window.__fStatuses = new Set();
    window.__fFirst = document.getElementById("find-status");
    window.__fSame = !!window.__fFirst;
    window.__fObs = setInterval(() => {
      const cur = document.getElementById("find-status");
      if (cur !== window.__fFirst) window.__fSame = false;
      if (cur && cur.textContent.trim()) window.__fStatuses.add(cur.textContent.trim());
    }, 60);
    window.__quietProbe.start();
  });
  await p.click("#find-add");
  await p.waitForFunction(() => (document.getElementById("find-status")?.textContent || "").includes("Free - test-f"), null, { timeout: 10000 });
  const fEnd = await p.evaluate(async () => {
    clearInterval(window.__fObs);
    const sameAfter = !!window.__fFirst && document.getElementById("find-status") === window.__fFirst;
    return { same: window.__fSame && sameAfter, texts: [...window.__fStatuses], stats: await window.__quietProbe.finish(120) };
  });
  record(
    `${tag} finder-status-same-node`,
    fEnd.same && fEnd.texts.length >= 2 && fEnd.stats.emptyFrames === 0 && fEnd.stats.entranceAnims.length === 0,
    `same=${fEnd.same} texts=${fEnd.texts.length} empty=${fEnd.stats.emptyFrames} anims=${JSON.stringify(fEnd.stats.entranceAnims)}`
  );

  // Mobile sticky .seek-dock does not overlap bottom .dock
  if (vp.width < 900) {
    foundPoll = 0;
    collectStarted = false;
    await p.route("**/api/import/seek", r => r.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        about: ["linux"], english: [], notices: [], simpler: [],
        groups: {
          official: [],
          free: [
            { title: "Item 1", site: "wikibooks", ref: "wikibooks:m1", url: "https://example.org/m1", copy: true, kind: "docs" },
            { title: "Item 2", site: "wikibooks", ref: "wikibooks:m2", url: "https://example.org/m2", copy: true, kind: "docs" },
            { title: "Item 3", site: "wikibooks", ref: "wikibooks:m3", url: "https://example.org/m3", copy: true, kind: "docs" },
          ],
          link: [], forums: [], aside: [],
        },
      }),
    }));
    await p.check("#seek-free");
    await p.click("#seek-go");
    await p.locator(".seek-item button").first().waitFor();
    await p.locator(".seek-item button").first().click();
    await p.waitForFunction(() => (document.getElementById("seek-status")?.textContent || "").length > 0 && !document.getElementById("seek-go")?.disabled, null, { timeout: 10000 });
    await p.evaluate(() => document.querySelector(".seek-results")?.scrollIntoView({ block: "center" }));
    await settle(p, 120);
    const clearance = await p.evaluate(() => {
      const sd = document.querySelector(".seek-dock");
      const dk = document.getElementById("dock");
      if (!sd || !dk) return { ok: false, reason: "missing" };
      const sr = sd.getBoundingClientRect();
      const dr = dk.getBoundingClientRect();
      return { ok: sr.height > 0 && dr.top >= sr.bottom - 1, seekHeight: Math.round(sr.height), seekBottom: Math.round(sr.bottom), dockTop: Math.round(dr.top), pos: getComputedStyle(sd).position };
    });
    record(`${tag} seek-dock-above-mobile-dock`, clearance.ok && clearance.pos === "sticky", JSON.stringify(clearance));
    await p.unroute("**/api/import/seek");
  }
  await p.unroute("**/api/import/find");
  await p.unroute("**/api/import/collect");
  await p.unroute("**/api/import/found");

  // ---- 7. Lessons (merged example course) & Scenarios (linux-demo): toggle keeps scroll & open <details> ----
  await p.goto(base + `/portable/index.html?course=${exCourse}&view=lessons`);
  await p.locator("#view details.card").first().waitFor();
  await waitStable(p);
  await fits(p, `${tag} lessons`);
  await p.evaluate(() => {
    const det = document.querySelector("#view details.card");
    det.open = true;
    const btn = det.querySelector("button.primary");
    btn.scrollIntoView({ block: "center" });
    window.__lesBtn = btn;
  });
  await settle(p, 80);
  const lesBefore = await p.evaluate(() => ({ y: Math.round(window.scrollY), top: Math.round(window.__lesBtn.getBoundingClientRect().top) }));
  await p.evaluate(() => { window.__quietProbe.start(); window.__lesBtn.click(); });
  const lesStats = await p.evaluate(() => window.__quietProbe.finish(150));
  const lesAfter = await p.evaluate(() => {
    const det = document.querySelector("#view details.card");
    const btn = det?.querySelector("button.primary");
    return { y: Math.round(window.scrollY), top: Math.round(btn?.getBoundingClientRect().top || 0), open: !!det?.open };
  });
  record(
    `${tag} lessons-toggle`,
    (Math.abs(lesAfter.y - lesBefore.y) <= 1 || Math.abs(lesAfter.top - lesBefore.top) <= 1) && lesAfter.open && lesStats.emptyFrames === 0 && lesStats.entranceAnims.length === 0,
    `scrollY=${lesBefore.y}->${lesAfter.y} btnTop=${lesBefore.top}->${lesAfter.top} open=${lesAfter.open} empty=${lesStats.emptyFrames} anims=${JSON.stringify(lesStats.entranceAnims)}`
  );

  await p.goto(base + "/portable/index.html?course=linux-demo&view=scenarios");
  await p.locator('[data-keep^="scenario-toggle:"]').nth(1).waitFor();
  await waitStable(p);
  await fits(p, `${tag} scenarios`);
  await p.evaluate(() => {
    const btn = document.querySelectorAll('[data-keep^="scenario-toggle:"]')[1];
    const card = btn.closest(".card");
    const sol = card?.querySelector('[data-keep^="scenario-sol:"]');
    if (sol) sol.open = true;
    window.__scKeep = btn.dataset.keep;
    window.__scSolKeep = sol?.dataset.keep || "";
    btn.scrollIntoView({ block: "center" });
    window.__scBtn = btn;
  });
  await settle(p, 80);
  const scBefore = await p.evaluate(() => ({ y: Math.round(window.scrollY), top: Math.round(window.__scBtn.getBoundingClientRect().top) }));
  await p.evaluate(() => { window.__quietProbe.start(); window.__scBtn.click(); });
  const scStats = await p.evaluate(() => window.__quietProbe.finish(150));
  const scAfter = await p.evaluate(() => {
    const btn = document.querySelector('[data-keep="' + CSS.escape(window.__scKeep) + '"]');
    const sol = window.__scSolKeep ? document.querySelector('[data-keep="' + CSS.escape(window.__scSolKeep) + '"]') : null;
    return { y: Math.round(window.scrollY), top: Math.round(btn?.getBoundingClientRect().top || 0), solOpen: !!(window.__scSolKeep && sol && sol.open) };
  });
  record(
    `${tag} scenarios-toggle`,
    (Math.abs(scAfter.y - scBefore.y) <= 1 || Math.abs(scAfter.top - scBefore.top) <= 1) && scAfter.solOpen && scStats.emptyFrames === 0 && scStats.entranceAnims.length === 0,
    `scrollY=${scBefore.y}->${scAfter.y} btnTop=${scBefore.top}->${scAfter.top} solOpen=${scAfter.solOpen} empty=${scStats.emptyFrames} anims=${JSON.stringify(scStats.entranceAnims)}`
  );

  // ---- 8. Chapter: toggle complete/pending on actual last chapter keeps scroll & rail scrollTop ----
  await p.goto(base + `/portable/index.html?course=${exCourse}&view=path`);
  await p.locator(".chapter").last().waitFor();
  await waitStable(p);
  await p.locator(".chapter").last().click();
  await p.locator("#unit-done").waitFor();
  // Because chapters may be grouped by theme, advance until there is no Next chapter.
  for (let i = 0; i < 20 && (await p.locator(".ch-between .next").count()); i++) {
    await p.locator(".ch-between .next").click();
  }
  await waitStable(p);
  await fits(p, `${tag} chapter`);
  await p.evaluate(() => {
    const b = document.getElementById("unit-done");
    b.scrollIntoView({ block: "center" });
    const rail = document.querySelector(".ch-index-rail");
    if (rail) rail.scrollTop = 40;
  });
  await settle(p, 80);
  const chBefore = await p.evaluate(() => ({
    y: Math.round(window.scrollY),
    top: Math.round(document.getElementById("unit-done").getBoundingClientRect().top),
    rail: Math.round(document.querySelector(".ch-index-rail")?.scrollTop || 0),
  }));
  await p.evaluate(() => { window.__quietProbe.start(); document.getElementById("unit-done").click(); });
  const chStats = await p.evaluate(() => window.__quietProbe.finish(180));
  const chNonToastAnims = chStats.entranceAnims.filter(a => !a.startsWith("toast-in@"));
  const chAfter = await p.evaluate(() => ({
    y: Math.round(window.scrollY),
    top: Math.round(document.getElementById("unit-done")?.getBoundingClientRect().top || 0),
    rail: Math.round(document.querySelector(".ch-index-rail")?.scrollTop || 0),
  }));
  record(
    `${tag} chapter-toggle-still`,
    (Math.abs(chAfter.y - chBefore.y) <= 1 || Math.abs(chAfter.top - chBefore.top) <= 1) && chAfter.rail === chBefore.rail && chStats.emptyFrames === 0 && chNonToastAnims.length === 0,
    `scrollY=${chBefore.y}->${chAfter.y} btnTop=${chBefore.top}->${chAfter.top} rail=${chBefore.rail}->${chAfter.rail} empty=${chStats.emptyFrames} anims=${JSON.stringify(chNonToastAnims)}`
  );

  // ---- 9. Labs: filter chip keeps scroll; hint reveal does not re-fire toast-in ----
  await p.goto(base + `/portable/index.html?course=${exCourse}&view=labs`);
  await p.locator(".lab-card").first().waitFor();
  await waitStable(p);
  await fits(p, `${tag} labs`);
  const labChipCount = await p.locator(".labs-top .fchip").count();
  if (labChipCount > 1) {
    await p.evaluate(() => {
      const chip = document.querySelectorAll(".labs-top .fchip")[1];
      chip.scrollIntoView({ block: "center" });
    });
    await settle(p, 80);
    const lb = await p.evaluate(() => {
      const c = document.querySelectorAll(".labs-top .fchip")[1];
      return { y: Math.round(window.scrollY), top: Math.round(c.getBoundingClientRect().top) };
    });
    await p.evaluate(() => { window.__quietProbe.start(); document.querySelectorAll(".labs-top .fchip")[1].click(); });
    const lStats = await p.evaluate(() => window.__quietProbe.finish(150));
    const la = await p.evaluate(() => {
      const c = document.querySelectorAll(".labs-top .fchip")[1];
      return { y: Math.round(window.scrollY), top: Math.round(c?.getBoundingClientRect().top || 0) };
    });
    record(
      `${tag} labs-filter`,
      (Math.abs(la.y - lb.y) <= 1 || Math.abs(la.top - lb.top) <= 1) && lStats.emptyFrames === 0 && lStats.entranceAnims.length === 0,
      `scrollY=${lb.y}->${la.y} dt=${Math.abs(la.top - lb.top)} empty=${lStats.emptyFrames} anims=${JSON.stringify(lStats.entranceAnims)}`
    );
    await p.locator(".labs-top .fchip").first().click();
    await settle(p, 100);
  }
  await p.locator(".lab-card summary").first().click();
  await settle(p, 80);
  const hintBtn = p.locator('[data-keep^="lab-hint:"]').first();
  if (await hintBtn.count()) {
    await hintBtn.click();
    await settle(p, 260);
    const hintBtn2 = p.locator('[data-keep^="lab-hint:"]').first();
    if (await hintBtn2.count()) {
      await p.evaluate(() => window.__quietProbe.start());
      await hintBtn2.click();
      const hStats = await p.evaluate(() => window.__quietProbe.finish(180));
      record(
        `${tag} lab-second-hint-no-replay`,
        hStats.emptyFrames === 0 && hStats.entranceAnims.length === 0,
        `empty=${hStats.emptyFrames} anims=${JSON.stringify(hStats.entranceAnims)}`
      );
    }
  }

  // ---- 10. Settings: cover photo pick keeps <details> open, reuses <img>, keeps scroll ----
  await p.route("**/api/cover*", r => r.fulfill({
    status: 200,
    contentType: "application/json",
    body: JSON.stringify({ cover: { photo: "desk" }, pictures: [] }),
  }));
  await p.goto(base + `/portable/index.html?course=${exCourse}&view=settings`);
  await p.locator("#cover-card").waitFor();
  await waitStable(p);
  await fits(p, `${tag} settings`);
  await p.evaluate(() => {
    const det = document.querySelector("#cover-card details");
    if (det) det.open = true;
    const btn = det?.querySelector(".covers button");
    btn?.scrollIntoView({ block: "center" });
    window.__coverImgs = [...document.querySelectorAll("#cover-card .covers img")].map(i => i);
    window.__coverPick = btn;
  });
  await settle(p, 80);
  const cBefore = await p.evaluate(() => ({ y: Math.round(window.scrollY), top: Math.round(window.__coverPick.getBoundingClientRect().top) }));
  await p.evaluate(() => { window.__quietProbe.start(); window.__coverPick.click(); });
  const cStats = await p.evaluate(() => window.__quietProbe.finish(180));
  const cAfter = await p.evaluate(() => {
    const det = document.querySelector("#cover-card details");
    const imgs = [...document.querySelectorAll("#cover-card .covers img")];
    const reused = imgs.filter((x, i) => x === window.__coverImgs[i]).length;
    return { y: Math.round(window.scrollY), open: !!det?.open, reused, total: imgs.length };
  });
  record(
    `${tag} settings-cover-reuse`,
    Math.abs(cAfter.y - cBefore.y) <= 1 && cAfter.open && cAfter.reused === cAfter.total && cAfter.total > 0 && cStats.entranceAnims.length === 0,
    `scrollY=${cBefore.y}->${cAfter.y} open=${cAfter.open} imgs=${cAfter.reused}/${cAfter.total} anims=${JSON.stringify(cStats.entranceAnims)}`
  );
  await p.unroute("**/api/cover*");

  // ---- 11. Theme switch: zero #view mutations, scroll preserved ----
  await p.goto(base + `/portable/index.html?course=${exCourse}&view=settings`);
  await p.locator("#cover-card").waitFor();
  await waitStable(p);
  await p.evaluate(() => window.scrollTo(0, 260));
  await settle(p, 80);
  const openMenuForTheme = async () => {
    const isOpen = await p.evaluate(() => document.body.classList.contains("nav-open") || document.body.classList.contains("more-open"));
    if (!isOpen) {
      await p.click("#btn-menu");
      await p.locator("#btn-theme-light").waitFor({ state: "visible" });
      await settle(p, 260);
    }
  };
  await openMenuForTheme();
  const tBefore = await p.evaluate(() => Math.round(window.scrollY));
  await p.evaluate(() => window.__quietProbe.start());
  await p.click("#btn-theme-light");
  const tStats = await p.evaluate(() => window.__quietProbe.finish(120));
  const tAfter = await p.evaluate(() => ({ y: Math.round(window.scrollY), theme: document.documentElement.dataset.theme }));
  record(
    `${tag} theme-switch-zero-view-mut`,
    tAfter.theme === "light" && Math.abs(tAfter.y - tBefore) <= 1 && tStats.mutations === 0 && tStats.entranceAnims.length === 0,
    `theme=${tAfter.theme} scrollY=${tBefore}->${tAfter.y} muts=${tStats.mutations} anims=${JSON.stringify(tStats.entranceAnims)}`
  );
  await p.click("#btn-theme-dark");
  await settle(p, 80);
  // Close menu if open
  if (await p.evaluate(() => document.body.classList.contains("nav-open") || document.body.classList.contains("more-open"))) {
    await p.keyboard.press("Escape");
    await settle(p, 80);
  }

  // ---- 12. Notes: language switch preserves text, selection, scroll, zero entrance anims ----
  await p.goto(base + `/portable/index.html?course=${exCourse}&view=notes`);
  await p.locator("#view textarea").first().waitFor();
  await waitStable(p);
  await p.fill("#view textarea", "Hello quiet world note");
  await p.evaluate(() => {
    const ta = document.querySelector("#view textarea");
    ta.focus();
    ta.setSelectionRange(6, 11);
  });
  await openMenuForTheme();
  const otherLang = lang === "es" ? "en" : "es";
  await p.evaluate(() => window.__quietProbe.start());
  await p.click(`#study-language-${otherLang}`);
  const lSwStats = await p.evaluate(() => window.__quietProbe.finish(150));
  const noteState = await p.evaluate(() => {
    const ta = document.querySelector("#view textarea");
    return { val: ta?.value, start: ta?.selectionStart, end: ta?.selectionEnd };
  });
  record(
    `${tag} notes-lang-switch-selection`,
    noteState.val === "Hello quiet world note" && noteState.start === 6 && noteState.end === 11 && lSwStats.emptyFrames === 0 && lSwStats.entranceAnims.length === 0,
    `val="${noteState.val}" sel=${noteState.start}-${noteState.end} empty=${lSwStats.emptyFrames} anims=${JSON.stringify(lSwStats.entranceAnims)}`
  );
  await p.click(`#study-language-${lang}`);
  await settle(p, 80);
  if (await p.evaluate(() => document.body.classList.contains("nav-open") || document.body.classList.contains("more-open"))) {
    await p.keyboard.press("Escape");
    await settle(p, 80);
  }

  // ---- 13. Navigation contrast: going to another page & clicking same page in menu DO scroll to top ----
  await p.goto(base + `/portable/index.html?course=${exCourse}&view=labs`);
  await p.locator(".lab-card").first().waitFor();
  await waitStable(p);
  await p.evaluate(() => window.scrollTo(0, 420));
  await settle(p, 80);
  const preNavY = await p.evaluate(() => Math.round(window.scrollY));
  if (vp.width >= 1100) {
    await p.click('#nav [data-view="path"]');
  } else {
    await p.click('#dock [data-dock="path"]');
  }
  await p.waitForFunction(() => document.body.dataset.page === "path");
  await settle(p, 160);
  const postNavY = await p.evaluate(() => Math.round(window.scrollY));
  record(`${tag} nav-other-page-scrolls-top`, preNavY > 100 && postNavY === 0, `scrollY=${preNavY}->${postNavY}`);

  // Clicking the SAME page in menu DOES scroll to top
  await p.evaluate(() => window.scrollTo(0, 420));
  await settle(p, 80);
  const sameNavBefore = await p.evaluate(() => Math.round(window.scrollY));
  if (vp.width >= 1100) {
    await p.click('#nav [data-view="path"]');
  } else {
    await p.click('#dock [data-dock="path"]');
  }
  await settle(p, 120);
  const sameNavAfter = await p.evaluate(() => Math.round(window.scrollY));
  record(`${tag} nav-same-page-scrolls-top`, sameNavBefore > 100 && sameNavAfter === 0, `scrollY=${sameNavBefore}->${sameNavAfter}`);

  // Browser Back returns to labs and restores scroll
  await p.goBack();
  await p.waitForFunction(() => document.body.dataset.page === "labs");
  await settle(p, 200);
  const backY = await p.evaluate(() => Math.round(window.scrollY));
  record(`${tag} browser-back-restores-scroll`, Math.abs(backY - preNavY) <= 5, `backY=${backY} want=${preNavY}`);

  // Starting a mock exam scrolls to top
  await p.goto(base + `/portable/index.html?course=${exCourse}&view=mock`);
  await p.locator("#view button.primary").first().waitFor();
  await waitStable(p);
  await p.evaluate(() => {
    const spacer = document.createElement("div");
    spacer.style.height = "900px";
    document.getElementById("view").prepend(spacer);
    window.scrollTo(0, 600);
  });
  await settle(p, 60);
  await p.locator("#view button.primary").first().click();
  await settle(p, 160);
  const mockY = await p.evaluate(() => Math.round(window.scrollY));
  record(`${tag} mock-start-scrolls-top`, mockY === 0, `scrollY=${mockY}`);

  await ctx.close();
}

async function runReducedMotion() {
  const ctx = await b.newContext({ viewport: { width: 1366, height: 900 }, serviceWorkers: "block", reducedMotion: "reduce" });
  const p = await ctx.newPage();
  p.setDefaultTimeout(8000);
  p.on("pageerror", e => errors.push(`${lang}/reduced-motion: ${e.stack || e.message}`));
  await p.request.post(base + "/api/login", { data: { token: "fixture-only-password" } });
  await p.addInitScript(l => {
    localStorage.setItem("study-language", l);
    localStorage.setItem("study-theme", "dark");
  }, lang);
  await p.addInitScript(installProbe);
  await p.goto(base + "/portable/index.html?view=create");
  await p.locator("#create-mode-ready").waitFor();
  await waitStable(p);
  await p.evaluate(() => {
    document.getElementById("create-mode-ready").scrollIntoView({ block: "center" });
  });
  await settle(p, 80);
  const before = await p.evaluate(() => Math.round(window.scrollY));
  await p.evaluate(() => window.__quietProbe.start());
  await p.click("#create-mode-ready");
  await p.locator(".ready-grid").waitFor();
  const stats = await p.evaluate(() => window.__quietProbe.finish(150));
  const after = await p.evaluate(() => Math.round(window.scrollY));
  record(`${lang}/reduced-motion create-mode-ready`, Math.abs(after - before) <= 1 && stats.emptyFrames === 0 && stats.entranceAnims.length === 0, `scrollY=${before}->${after} empty=${stats.emptyFrames} anims=${JSON.stringify(stats.entranceAnims)}`);
  await ctx.close();
}

try {
  await runViewport({ width: 1366, height: 900 });
  await runViewport({ width: 390, height: 844 });
  await runReducedMotion();
  assert.deepEqual(errors, [], `page errors: ${errors.join("; ")}`);
  if (failures.length) {
    console.log(`\nFAILED ${failures.length}/${results.length} checks`);
    process.exitCode = 1;
  } else {
    console.log(`\nQuiet OK · ${results.length}/${results.length} checks passed (${lang})`);
  }
} finally {
  await b.close();
}
"""


def main():
    lang = "en" if os.environ.get("STUDY_LANGUAGE") == "en" else "es"
    ex_folder = f"linux-{lang}"
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        shutil.copytree(next(x for x in (ROOT / "tests/courses/linux-demo", ROOT / "courses/linux-demo") if x.is_dir()), folder / "courses/linux-demo")
        shutil.copytree(ROOT / "examples", folder / "inbox/examples")
        env = {k: v for k, v in os.environ.items() if not k.startswith(("STUDY_", "RHCSA_"))}
        env.update(
            STUDY_BASE=tmp,
            STUDY_COURSES_DIR=str(folder / "courses"),
            STUDY_INBOX_DIR=str(folder / "inbox"),
            STUDY_API_TOKEN="fixture-only-password",
            STUDY_LANGUAGE=lang,
        )
        port_file = folder / "port"
        log_file = folder / "server.log"
        code = (
            "import pathlib, server; "
            "server.catalog.init(); "
            f"st, res = server.catalog.change('example', {{'folder': {ex_folder!r}, 'id': {ex_folder!r}}}); "
            "assert st in (200, 201), (st, res); "
            "s = server.ThreadingHTTPServer(('127.0.0.1', 0), server.Handler); "
            f"pathlib.Path({str(port_file)!r}).write_text(str(s.server_port)); "
            "s.serve_forever()"
        )
        with log_file.open("w") as logf:
            server = subprocess.Popen(
                [sys.executable, "-B", "-c", code],
                cwd=CORE,
                env=env,
                stdout=logf,
                stderr=subprocess.STDOUT,
                text=True,
            )
            try:
                import time
                deadline = time.monotonic() + 15
                while not port_file.exists():
                    if server.poll() is not None:
                        raise SystemExit(f"Server failed to start:\n{log_file.read_text(errors='replace')}")
                    if time.monotonic() >= deadline:
                        raise SystemExit(f"Server startup timed out:\n{log_file.read_text(errors='replace')}")
                    time.sleep(0.05)
                port = port_file.read_text().strip()
                if not port.isdigit():
                    raise SystemExit(f"Invalid server port {port!r}:\n{log_file.read_text(errors='replace')}")
                env.update(BASE=f"http://127.0.0.1:{port}", EX_COURSE=ex_folder, STUDY_LANGUAGE=lang)
                subprocess.run(["node", "--input-type=module"], input=SCRIPT, text=True, env=env, check=True, timeout=180)
            finally:
                server.terminate()
                server.wait()


if __name__ == "__main__":
    main()
