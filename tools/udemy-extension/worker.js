"use strict";

// Inject only in the newly opened Udemy tab, in Chrome's isolated world.
// No account details, auth headers, browser storage or streaming sources leave the tab.
async function courseFiles(slug) {
  const origin = "https://www.udemy.com";
  if (location.origin !== origin) return {error: "failed"};
  if (/^\/(join|login|login-popup)\//.test(location.pathname)) return {error: "login"};
  async function* records(path, fields) {
    let next = path + "?page_size=100&" + fields;
    for (let page = 0; next; page++) {
      const url = new URL(next, origin);
      if (page >= 100 || url.origin !== origin || url.pathname !== path || url.username || url.password) {
        throw Error("failed");
      }
      const reply = await fetch(url.href, {
        credentials: "same-origin", redirect: "manual", headers: {Accept: "application/json"},
        signal: AbortSignal.timeout(20000)
      });
      if ([401, 403].includes(reply.status) || reply.type === "opaqueredirect") throw Error("login");
      if (!reply.ok) throw Error("failed");
      const data = await reply.json();
      if (!Array.isArray(data.results)) throw Error("failed");
      yield* data.results;
      next = data.next;
    }
  }

  function downloadable(asset) {
    if (!asset || asset.media_license_token || asset.is_drm || asset.is_downloadable === false ||
        asset.external_url || !asset.download_urls) return null;
    const links = [];
    for (const group of Object.values(asset.download_urls)) {
      if (!Array.isArray(group)) continue;
      for (const entry of group) {
        const file = entry?.file;
        if (typeof file !== "string" || file.length > 16384 ||
            !/^https:\/\/(?:[a-zA-Z0-9-]+\.)*udemycdn\.com(?::443)?\/[^\s\\#]+$/.test(file)) continue;
        const label = String(entry.label || "").match(/^\d{1,5}/)?.[0] || "";
        links.push({file, label});
      }
    }
    if (!links.length) return null;
    const type = asset.asset_type === "Video" ? "Video" : "File";
    const extension = String(asset.filename || "").match(/\.[a-zA-Z0-9]{1,5}$/)?.[0];
    return {asset_type: type, filename: extension ? "asset" + extension : "", download_urls: {[type]: links}};
  }

  try {
    let id;
    for await (const course of records("/api-2.0/users/me/subscribed-courses/", "fields[course]=id,url")) {
      const url = new URL(course.url, origin);
      if (url.origin === origin && url.pathname.replace(/\/$/, "") === "/course/" + slug &&
          Number.isSafeInteger(course.id) && course.id > 0) {
        id = course.id;
        break;
      }
    }
    if (!id) return {error: "missing"};
    const items = [];
    const fields = "fields[lecture]=asset,supplementary_assets&fields[asset]=asset_type,filename,download_urls,media_license_token,external_url,is_downloadable,is_drm";
    for await (const item of records("/api-2.0/courses/" + id + "/subscriber-curriculum-items/", fields)) {
      const asset = downloadable(item.asset);
      const extras = Array.isArray(item.supplementary_assets) ? item.supplementary_assets.map(downloadable).filter(Boolean) : [];
      if (asset || extras.length) items.push({asset, supplementary_assets: extras});
    }
    return items.length ? {items} : {error: "missing"};
  } catch (error) {
    return {error: error.message === "login" ? "login" : "failed"};
  }
}

async function collect(slug) {
  const url = "https://www.udemy.com/course/" + slug + "/";
  const tab = await chrome.tabs.create({url,active:false});
  let login = false;
  try {
    for (let attempt = 0; attempt < 80; attempt++) {
      await new Promise(resolve => setTimeout(resolve, 250));
      const current = await chrome.tabs.get(tab.id);
      if (current.status !== "complete" || !current.url?.startsWith("https://www.udemy.com/")) continue;
      const [frame] = await chrome.scripting.executeScript({target:{tabId:tab.id},func:courseFiles,args:[slug]});
      login = frame?.result?.error === "login";
      if (login) await chrome.tabs.update(tab.id,{active:true});
      return frame?.result || {error:"failed"};
    }
    return {error:"failed"};
  } finally {
    const current = await chrome.tabs.get(tab.id).catch(()=>null);
    if (!login && current?.url?.split(/[?#]/)[0].replace(/\/$/,"")===url.slice(0,-1) && !current.active && !current.pendingUrl) {
      await chrome.tabs.remove(tab.id).catch(()=>{});
    }
  }
}

chrome.runtime.onMessage.addListener((message, sender, respond) => {
  if (sender.id !== chrome.runtime.id || sender.frameId !== 0 ||
      !/^https?:\/\/(localhost|127\.0\.0\.1)(:\d+)?\/portable\/index\.html([?#].*)?$/.test(sender.url)) return;
  const match = /^https:\/\/(?:www\.)?udemy\.com\/course\/([\w-]{1,250})(?:\/learn\/lecture\/\d+\/?(?:#\w+)?|\/?)$/.exec(message?.url);
  if (!match) return;
  collect(match[1]).then(respond, () => respond({error: "failed"}));
  return true;
});
