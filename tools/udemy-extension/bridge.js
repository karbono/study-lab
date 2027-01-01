"use strict";

// Content scripts run in Chrome's isolated world. The page cannot replace confirm().
if (location.pathname === "/portable/index.html" && window === window.top) {
  let busy = false;
  document.addEventListener("study-udemy", async event => {
    const url = event.detail;
    if (typeof url !== "string" || url.length > 512) return;
    const respond = payload => document.dispatchEvent(new CustomEvent("study-udemy-result", {
      detail: JSON.stringify({url, ...payload})
    }));
    if (busy || !/^https:\/\/(?:www\.)?udemy\.com\/course\/[\w-]{1,250}(?:\/learn\/lecture\/\d+\/?(?:#\w+)?|\/?)$/.test(url)) {
      return respond({error: "failed"});
    }
    const es = document.documentElement.lang === "es" || navigator.language.startsWith("es");
    const prompt = es
      ? "¿Permites que Study Lab reciba los enlaces temporales de descarga de este curso? Comprueba la dirección local antes de aceptar."
      : "Allow Study Lab to receive temporary download links for this course? Check the local address before accepting.";
    if (!confirm([prompt, location.origin, url].join("\n\n"))) return respond({error: "cancelled"});
    busy = true;
    try {
      const result = await chrome.runtime.sendMessage({url});
      respond(result || {error: "failed"});
    } catch {
      respond({error: "failed"});
    } finally {
      busy = false;
    }
  });
  document.documentElement.dataset.studyUdemy = "1";
}
