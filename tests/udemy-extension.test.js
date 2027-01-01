"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const ext = path.resolve(__dirname, "../tools/udemy-extension");
const source = name => fs.readFileSync(path.join(ext, name), "utf8");
const url = "https://www.udemy.com/course/test/";
const file = "https://cdn.udemycdn.com/a.mp4?signature=temporary";
const asset = {asset_type:"Video", download_urls:{Video:[{file}]}};
const enrolled = {results:[{id:12, url:"/course/test/"}]};

function worker(replies) {
  let listener;
  const calls = [];
  const ctx = {
    chrome:{runtime:{id:"extension", onMessage:{addListener:fn => {listener = fn;}}}},
    URL, AbortSignal, location:new URL(url),
    fetch:async (href, options) => {
      calls.push({href, options});
      const data = replies.shift();
      return {ok:!data.status, status:data.status || 200, json:async () => data};
    }
  };
  vm.runInNewContext(source("worker.js"), ctx);
  return {run:() => ctx.courseFiles("test"), calls, listener};
}

test("manifest limits access, rejects remote or framed senders", () => {
  const manifest = JSON.parse(source("manifest.json"));
  assert.deepEqual(manifest.permissions, ["scripting"]);
  assert.deepEqual(manifest.host_permissions, ["https://www.udemy.com/*"]);
  const {listener} = worker([]);
  const sender = {id:"extension", frameId:0, url:"http://localhost:8010/portable/index.html"};
  assert.equal(listener({url}, {...sender, frameId:1}), undefined);
  assert.equal(listener({url}, {...sender, url:"http://localhost.evil/portable/index.html"}), undefined);
  assert.equal(listener({url:url + "?secret=1"}, sender), undefined);
});

test("approval is required before any extension message", async () => {
  const document = new EventTarget();
  document.documentElement = {lang:"es", dataset:{}};
  const window = {}; window.top = window;
  let result, accepted = false, calls = 0;
  document.addEventListener("study-udemy-result", e => {result = JSON.parse(e.detail);});
  vm.runInNewContext(source("bridge.js"), {document, window, CustomEvent,
    location:new URL("http://127.0.0.1:8010/portable/index.html"),
    confirm:text => text.includes(url) && text.includes("127.0.0.1:8010") && accepted,
    chrome:{runtime:{sendMessage:async () => {calls++; return {items:[]};}}}});
  assert.equal(document.documentElement.dataset.studyUdemy, "1");
  document.dispatchEvent(new CustomEvent("study-udemy", {detail:url}));
  assert.deepEqual(result, {url, error:"cancelled"});
  assert.equal(calls, 0);
  accepted = true;
  document.dispatchEvent(new CustomEvent("study-udemy", {detail:url}));
  await new Promise(resolve => setImmediate(resolve));
  assert.deepEqual(result, {url, items:[]});
  assert.equal(calls, 1);
});

test("only explicit CDN downloads from the chosen course leave the tab", async () => {
  const {run, calls} = worker([{results:[], next:"/api-2.0/users/me/subscribed-courses/?page=2"}, enrolled,
    {results:[{asset:{...asset, media_license_token:"protected"}}, {asset:{...asset, is_downloadable:false}},
      {asset:{media_sources:[{src:file}]}}, {asset:{download_urls:{File:[{file:"https://cdn.udemycdn.com.evil/a"}]}}},
      {asset:{...asset, email:"private", filename:"private.mp4"}}]}]);
  const data = await run();
  assert.equal(data.items.length, 1);
  assert.equal(data.items[0].asset.download_urls.Video[0].file, file);
  assert.doesNotMatch(JSON.stringify(data), /private|protected|evil/);
  assert.match(calls[2].href, /courses\/12\/subscriber-curriculum-items/);
  assert.ok(calls.every(c => c.options.credentials === "same-origin" && c.options.redirect === "manual"));
});

test("login, unknown course and foreign pagination", async () => {
  assert.equal((await worker([{status:401}]).run()).error, "login");
  assert.equal((await worker([{results:[]}]).run()).error, "missing");
  const {run, calls} = worker([{results:[], next:"https://example.org/"}]);
  assert.equal((await run()).error, "failed");
  assert.equal(calls.length, 1);
});

test("Chromium MV3 through a simulated Udemy tab", {skip:!process.env.STUDY_TEST_MV3, timeout:30000}, async () => {
  const {chromium} = require("playwright");
  const browser = await chromium.launchPersistentContext("", {channel:"chromium", headless:true,
    args:["--disable-extensions-except=" + ext, "--load-extension=" + ext]});
  try {
    await browser.route("**/*", route => {
      const target = new URL(route.request().url());
      if (!["localhost","www.udemy.com"].includes(target.hostname)) return route.abort();
      if (target.pathname.includes("/api-2.0/")) {
        return route.fulfill({json:target.pathname.includes("/subscribed-courses/") ? enrolled : {results:[{asset}]}});
      }
      return route.fulfill({contentType:"text/html", body:"<html><body>test</body></html>"});
    });
    const page = browser.pages()[0];
    await page.goto("http://localhost:8010/portable/index.html?view=create");
    page.on("dialog", dialog => dialog.accept());
    assert.equal(await page.evaluate(() => document.documentElement.dataset.studyUdemy), "1");
    const result = await page.evaluate(course => new Promise(resolve => {
      document.addEventListener("study-udemy-result", e => resolve(JSON.parse(e.detail)));
      document.dispatchEvent(new CustomEvent("study-udemy", {detail:course}));
      setTimeout(() => resolve({error:"timeout"}), 10000);
    }), url);
    assert.equal(result.error, undefined);
    assert.equal(result.items[0].asset.download_urls.Video[0].file, file);
  } finally { await browser.close(); }
});
