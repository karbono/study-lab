"use strict";
// Standalone Living Photo component: one continuous photograph sliced into proportional chapters.
// Zero dependency on portable/app.js or StudyAcademy so any course shell can use it directly.
(function (root) {
  const NS = "http://www.w3.org/2000/svg";
  const DEFAULT_COLOR = "#3b6fe0";

  function clamp(n, lo = 0, hi = 1) {
    const v = Number(n);
    if (!Number.isFinite(v)) return lo;
    return Math.min(hi, Math.max(lo, v));
  }

  function calm() {
    try {
      return !!(root.matchMedia && root.matchMedia("(prefers-reduced-motion: reduce)").matches);
    } catch {
      return false;
    }
  }

  function makeEl(tag, cls, ...children) {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    for (const child of children) {
      if (child == null || child === false || child === "") continue;
      node.append(child);
    }
    return node;
  }

  function makeSvg(tag, attrs = {}, ...children) {
    const node = document.createElementNS(NS, tag);
    for (const [k, v] of Object.entries(attrs)) {
      if (v != null) node.setAttribute(k, String(v));
    }
    for (const child of children) if (child) node.append(child);
    return node;
  }

  function resolvePhoto(photo, size) {
    const photos = root.StudyPhotos;
    if (typeof photo === "string") return { src: photo, focus: "50% 45%", alt: "" };
    const obj = photo && typeof photo === "object" ? photo : {};
    let src = obj.src || obj.file || "";
    if (!src && obj.id) {
      if (photos && typeof photos.src === "function") src = photos.src(obj, size !== "mini");
      else src = "/portable/photos/" + obj.id + (size === "mini" ? "-s" : "") + ".webp";
    }
    const info = obj.id && photos && photos.list ? photos.list[obj.id] : null;
    const focus = obj.focus || (info && info[0]) || "50% 45%";
    const alt = obj.alt || "";
    return { src, focus, alt, id: obj.id || "" };
  }

  function normalizePiece(piece, index) {
    const p = piece && typeof piece === "object" ? piece : {};
    const minutes = Number(p.minutes);
    return {
      id: p.id != null ? String(p.id) : String(index + 1),
      title: String(p.title || ""),
      minutes: Number.isFinite(minutes) && minutes > 0 ? minutes : 15,
      done: clamp(p.done, 0, 1),
      fading: clamp(p.fading, 0, 1),
      state: p.state || "",
      href: typeof p.href === "string" && p.href ? p.href : "",
      onOpen: typeof p.onOpen === "function" ? p.onOpen : null,
      topic: p.topic ? String(p.topic) : "",
      detail: p.detail ? String(p.detail) : "",
      due: Number.isFinite(Number(p.due)) ? Math.max(0, Number(p.due)) : 0,
      labs: Array.isArray(p.labs) ? p.labs : null,
      count: Number.isFinite(Number(p.count)) && Number(p.count) > 0 ? Math.round(Number(p.count)) : 1,
      memberIds: Array.isArray(p.memberIds) && p.memberIds.length ? p.memberIds.map(String) : [p.id != null ? String(p.id) : String(index + 1)],
      range: Array.isArray(p.range) ? p.range : [index + 1, index + 1],
    };
  }

  function deriveState(slice) {
    if (slice.state === "updated") return "updated";
    if (slice.done >= 0.99 && slice.fading > 0.02) return "fading";
    if (slice.done >= 0.99) return "done";
    if (slice.done > 0.01) return "partial";
    if (slice.state === "next") return "next";
    return "todo";
  }

  function aggregateGroup(items, startIdx, endIdx, label, lang) {
    let totalMinutes = 0;
    let weightedDone = 0;
    let maxFading = 0;
    let totalDue = 0;
    let hasUpdated = false;
    let hasNext = false;
    const memberIds = [];
    for (const item of items) {
      const m = item.minutes > 0 ? item.minutes : 15;
      totalMinutes += m;
      weightedDone += item.done * m;
      if (item.fading > maxFading) maxFading = item.fading;
      totalDue += item.due || 0;
      if (item.state === "updated") hasUpdated = true;
      if (item.state === "next") hasNext = true;
      for (const mid of item.memberIds) memberIds.push(mid);
    }
    const done = totalMinutes > 0 ? clamp(weightedDone / totalMinutes, 0, 1) : 0;
    const fading = done >= 0.99 ? maxFading : maxFading * (done > 0.4 ? 0.7 : 0);
    const target = items.find(x => x.state === "fading" || x.fading > 0.02)
      || items.find(x => x.state === "next")
      || items.find(x => x.state === "updated")
      || items.find(x => x.done < 0.99)
      || items[0];
    const doneCount = items.filter(x => x.done >= 0.99).length;
    const prefix = lang === "es" ? "Capítulos" : "Chapters";
    const title = label || (startIdx === endIdx ? items[0].title : `${prefix} ${startIdx + 1}–${endIdx + 1}`);
    const groupState = hasUpdated ? "updated"
      : done >= 0.99 && fading > 0.02 ? "fading"
      : done >= 0.99 ? "done"
      : done > 0.01 ? "partial"
      : hasNext ? "next" : "todo";
    return {
      id: items[0].id,
      title,
      minutes: totalMinutes,
      done,
      fading,
      state: groupState,
      href: target.href,
      onOpen: target.onOpen && ((_group, e, node) => target.onOpen(target, e, node)),
      topic: items[0].topic,
      due: totalDue,
      detail: `${doneCount}/${items.length}`,
      count: items.length,
      memberIds,
      range: [startIdx + 1, endIdx + 1],
    };
  }

  function group(pieces, maxSlices = 16, lang = "es") {
    const list = (Array.isArray(pieces) ? pieces : []).map(normalizePiece);
    const limit = Math.max(1, Math.floor(Number(maxSlices) || 16));
    if (list.length <= limit) return list;

    const hasTopics = list.some(x => x.topic);
    if (hasTopics) {
      const runs = [];
      let start = 0;
      for (let i = 1; i <= list.length; i++) {
        if (i === list.length || list[i].topic !== list[start].topic) {
          runs.push({ items: list.slice(start, i), start, end: i - 1, topic: list[start].topic });
          start = i;
        }
      }
      if (runs.length > 1 && runs.length <= limit) {
        return runs.map(r => aggregateGroup(r.items, r.start, r.end, r.topic || "", lang));
      }
    }

    const out = [];
    const base = Math.floor(list.length / limit);
    const extra = list.length % limit;
    let cursor = 0;
    for (let g = 0; g < limit && cursor < list.length; g++) {
      const size = base + (g < extra ? 1 : 0);
      const end = Math.min(list.length, cursor + size);
      const chunk = list.slice(cursor, end);
      const sharedTopic = chunk.every(x => x.topic && x.topic === chunk[0].topic) ? chunk[0].topic : "";
      out.push(aggregateGroup(chunk, cursor, end - 1, sharedTopic, lang));
      cursor = end;
    }
    return out;
  }

  function layout(slices, opts = {}) {
    const list = Array.isArray(slices) ? slices : [];
    if (!list.length) return [];
    if (list.length === 1) return [{ left: 0, width: 100, right: 100 }];

    const minWidth = Math.min(
      Number.isFinite(opts.minWidth) ? opts.minWidth : (opts.size === "mini" ? 4 : 3.2),
      100 / list.length
    );
    const weights = list.map(x => {
      const m = Number(x && x.minutes);
      return Number.isFinite(m) && m > 0 ? m : 15;
    });
    const total = weights.reduce((a, b) => a + b, 0) || list.length;
    const widths = weights.map(w => (w / total) * 100);

    const locked = new Array(list.length).fill(false);
    for (let pass = 0; pass < list.length; pass++) {
      let deficit = 0;
      let freeSum = 0;
      for (let i = 0; i < widths.length; i++) {
        if (!locked[i] && widths[i] < minWidth) {
          deficit += minWidth - widths[i];
          widths[i] = minWidth;
          locked[i] = true;
        } else if (!locked[i]) {
          freeSum += widths[i];
        }
      }
      if (deficit <= 1e-9 || freeSum <= 1e-9) break;
      for (let i = 0; i < widths.length; i++) {
        if (!locked[i]) widths[i] -= deficit * (widths[i] / freeSum);
      }
    }

    const norm = widths.reduce((a, b) => a + b, 0) || 100;
    let left = 0;
    return widths.map((raw, i) => {
      const w = i === widths.length - 1 ? Math.max(0, 100 - left) : (raw / norm) * 100;
      const box = { left, width: w, right: left + w };
      left += w;
      return box;
    });
  }

  // Radiant, encouraging calibration: completed chapters ALWAYS stay >= ~65% color & light,
  // and pending slices stay readable & tinted with course color (never crushed black).
  function visual(piece, isCurrent = false, unstarted = false, isFirst = false) {
    const done = clamp(piece && piece.done, 0, 1);
    const fading = clamp(piece && piece.fading, 0, 1);
    const rawState = piece && piece.state ? String(piece.state) : "";

    let kind = "todo";
    let sat = 0.18;
    let bri = 0.68;
    let con = 0.98;
    let veil = 0.22;
    let veilTone = "pending";
    let invite = false;

    if (rawState === "updated") {
      kind = "updated";
      const f = fading > 0.02 ? fading : 0.45;
      sat = 0.96 - 0.28 * f;
      bri = 0.98 - 0.14 * f;
      con = 1.02 - 0.04 * f;
      veil = 0.06 + 0.10 * f;
      veilTone = "fade";
    } else if (done >= 0.99 && fading <= 0.02) {
      kind = "done";
      sat = 1.16;
      bri = 1.06;
      con = 1.05;
      veil = 0;
      veilTone = "none";
    } else if (done >= 0.99 && fading > 0.02) {
      kind = "fading";
      sat = 0.96 - 0.30 * fading;
      bri = 1.00 - 0.16 * fading;
      con = 1.02 - 0.04 * fading;
      veil = 0.06 + 0.10 * fading;
      veilTone = "fade";
    } else if (done > 0.01) {
      kind = "partial";
      sat = 0.24;
      bri = 0.70;
      con = 0.98;
      veil = 0.20;
      veilTone = "pending";
    } else if (unstarted && (isCurrent || isFirst)) {
      kind = "todo";
      sat = 0.72;
      bri = 0.92;
      con = 1.02;
      veil = 0.08;
      veilTone = "invite";
      invite = true;
    }

    if (isCurrent && kind === "todo" && !invite) {
      sat = 0.42;
      bri = 0.78;
      con = 1.0;
      veil = 0.14;
    }

    const r = x => Math.round(x * 100) / 100;
    return {
      kind,
      done,
      fading,
      current: !!isCurrent,
      invite,
      saturate: r(sat),
      brightness: r(bri),
      contrast: r(con),
      filter: `saturate(${r(sat)}) brightness(${r(bri)}) contrast(${r(con)})`,
      veil: r(veil),
      veilTone,
    };
  }

  function stateLabel(slice, vis, lang) {
    const es = lang === "es";
    if (slice.state === "updated") return es ? "Actualizado" : "Updated";
    if (vis.kind === "fading") {
      return slice.due > 0
        ? (es ? (slice.due === 1 ? "Pide repaso · 1 tarjeta" : `Pide repaso · ${slice.due} tarjetas`) : (slice.due === 1 ? "Needs review · 1 card" : `Needs review · ${slice.due} cards`))
        : (es ? "Pide repaso" : "Needs review");
    }
    if (vis.kind === "done") return es ? "Encendido" : "Lit";
    if (vis.kind === "partial") return es ? `A medias · ${Math.round(slice.done * 100)}\u00a0%` : `In progress · ${Math.round(slice.done * 100)}%`;
    if (vis.current || slice.state === "next" || vis.invite) return es ? "Siguiente" : "Up next";
    return es ? "Pendiente" : "To do";
  }

  function formatMinutes(min, lang) {
    const m = Math.round(min || 0);
    if (m <= 0) return "";
    if (m < 60) return `${m} min`;
    const h = Math.floor(m / 60);
    const rem = m % 60;
    return rem ? `${h} h ${rem} min` : `${h} h`;
  }

  function sliceDetail(slice, vis, lang) {
    const parts = [];
    if (slice.detail) parts.push(slice.detail);
    else if (slice.due > 0 && vis.kind !== "fading") {
      parts.push(lang === "es"
        ? (slice.due === 1 ? "1 repaso" : `${slice.due} repasos`)
        : (slice.due === 1 ? "1 review" : `${slice.due} reviews`));
    }
    if (slice.minutes > 0) parts.push(formatMinutes(slice.minutes, lang));
    return parts.join(" · ");
  }

  function sliceClip(box, idx, total, shear) {
    if (total <= 1) return "none";
    const s = shear || 0;
    const x1 = idx === 0 ? 0 : Math.max(0, box.left + s);
    const x2 = idx === total - 1 ? 100 : Math.min(100, box.right + s);
    const x3 = idx === total - 1 ? 100 : Math.max(0, box.right - s);
    const x4 = idx === 0 ? 0 : Math.min(100, box.left - s);
    const f = n => `${Math.round(n * 1000) / 1000}%`;
    return `polygon(${f(x1)} 0%, ${f(x2)} 0%, ${f(x3)} 100%, ${f(x4)} 100%)`;
  }

  function transition(fn) {
    if (typeof fn !== "function") return null;
    if (calm() || typeof document === "undefined" || typeof document.startViewTransition !== "function") {
      fn();
      return null;
    }
    try {
      const vt = document.startViewTransition(() => { fn(); });
      // The page may change again before it ends: the change is made, only the movement is lost.
      for (const step of [vt.ready, vt.finished, vt.updateCallbackDone]) step?.catch?.(() => {});
      return vt;
    } catch {
      fn();
      return null;
    }
  }

  function living(host, initialOpts = {}) {
    if (!host) throw new TypeError("living() requires a host element");
    let opts = { ...initialOpts };
    let rootEl = null;
    let stageEl = null;
    let captionEl = null;
    let slicesData = [];
    let sliceEls = [];
    let hitEls = [];
    let seamEls = [];
    let revealTimers = [];
    let enterTimer = 0;
    let sweepTimer = 0;
    let parallaxRaf = 0;
    let parallaxCleanup = null;
    let hasMountedOnce = false;
    let destroyed = false;

    function matchesId(slice, targetId) {
      if (targetId == null || targetId === "") return false;
      const needle = String(targetId);
      return slice.id === needle || slice.memberIds.includes(needle);
    }

    function detachParallax() {
      if (parallaxCleanup) { parallaxCleanup(); parallaxCleanup = null; }
      if (parallaxRaf) {
        if (typeof root.cancelAnimationFrame === "function") root.cancelAnimationFrame(parallaxRaf);
        parallaxRaf = 0;
      }
    }

    function attachParallax(size) {
      detachParallax();
      if (size !== "hero" || opts.parallax === false || calm() || !rootEl) return;
      const target = opts.parallaxHost || rootEl;
      if (!target || typeof target.addEventListener !== "function") return;
      const onMove = e => {
        if (!stageEl || destroyed) return;
        const rect = target.getBoundingClientRect ? target.getBoundingClientRect() : null;
        if (!rect || !rect.width || !rect.height) return;
        const nx = clamp((e.clientX - rect.left) / rect.width, 0, 1) * 2 - 1;
        const ny = clamp((e.clientY - rect.top) / rect.height, 0, 1) * 2 - 1;
        const px = Math.round(nx * -7 * 10) / 10;
        const py = Math.round(ny * -5 * 10) / 10;
        const raf = typeof root.requestAnimationFrame === "function" ? root.requestAnimationFrame.bind(root) : (cb => cb());
        if (parallaxRaf && typeof root.cancelAnimationFrame === "function") root.cancelAnimationFrame(parallaxRaf);
        parallaxRaf = raf(() => {
          if (stageEl && !destroyed) {
            stageEl.style.setProperty("--living-px", `${px}px`);
            stageEl.style.setProperty("--living-py", `${py}px`);
          }
        });
      };
      const onLeave = () => {
        if (stageEl && !destroyed) {
          stageEl.style.setProperty("--living-px", "0px");
          stageEl.style.setProperty("--living-py", "0px");
        }
      };
      target.addEventListener("pointermove", onMove, { passive: true });
      target.addEventListener("pointerleave", onLeave, { passive: true });
      parallaxCleanup = () => {
        if (typeof target.removeEventListener === "function") {
          target.removeEventListener("pointermove", onMove);
          target.removeEventListener("pointerleave", onLeave);
        }
      };
    }

    function describeSlice(idx) {
      const slice = slicesData[idx];
      if (!slice) return null;
      const lang = opts.lang === "en" ? "en" : "es";
      const unstarted = slicesData.every(s => s.done <= 0.01);
      const isCur = matchesId(slice, opts.current);
      const vis = visual(slice, isCur, unstarted, idx === 0);
      const rawTotal = Array.isArray(opts.pieces) ? opts.pieces.length : slicesData.length;
      const posLabel = slice.count > 1 && slice.range
        ? `${slice.range[0]}–${slice.range[1]} / ${rawTotal}`
        : `${idx + 1} / ${slicesData.length}`;
      return {
        slice,
        vis,
        posLabel,
        stateText: stateLabel(slice, vis, lang),
        detailText: sliceDetail(slice, vis, lang),
      };
    }

    function setActive(indexOrId, announce = true) {
      if (!slicesData.length) return;
      let idx = typeof indexOrId === "number"
        ? indexOrId
        : slicesData.findIndex(s => matchesId(s, indexOrId));
      if (idx < 0 || idx >= slicesData.length) idx = 0;

      for (let i = 0; i < sliceEls.length; i++) {
        const on = i === idx;
        sliceEls[i].classList.toggle("is-active", on);
        if (hitEls[i]) hitEls[i].classList.toggle("is-active", on);
      }
      for (const seam of seamEls) {
        const a = Number(seam.dataset.left);
        const b = Number(seam.dataset.right);
        seam.classList.toggle("is-lit", a === idx || b === idx);
      }

      const info = describeSlice(idx);
      if (captionEl && info) {
        const meta = makeEl("div", "living-cap-meta",
          makeEl("span", "living-cap-idx", info.posLabel),
          makeEl("span", `living-cap-state is-${info.vis.kind}${info.vis.invite ? " is-invite" : ""}`, info.stateText),
          info.detailText ? makeEl("span", "living-cap-detail", info.detailText) : null
        );
        const titleNode = makeEl("div", "living-cap-title", info.slice.title || opts.title || "");
        captionEl.replaceChildren(meta, titleNode);
        captionEl.dataset.state = info.vis.kind;
      }
      if (announce && typeof opts.onActive === "function" && info) opts.onActive(info.slice, idx, info);
    }

    function clearRevealTimers() {
      for (const id of revealTimers) clearTimeout(id);
      revealTimers = [];
    }

    function runReveal(ids, stepMs = 0) {
      if (!Array.isArray(ids) || !ids.length || destroyed) return;
      const targets = [];
      for (let i = 0; i < slicesData.length; i++) {
        if (ids.some(id => matchesId(slicesData[i], id))) targets.push(i);
      }
      if (!targets.length || calm()) return;

      clearRevealTimers();
      for (const i of targets) {
        sliceEls[i].classList.add("is-reveal-from");
        sliceEls[i].classList.remove("is-reveal-to");
      }
      const raf = typeof root.requestAnimationFrame === "function"
        ? root.requestAnimationFrame.bind(root)
        : (cb => setTimeout(cb, 16));
      const stagger = Math.max(0, Number(stepMs) || 0);
      if (stagger > 0 && targets.length > 1) {
        targets.forEach((sliceIdx, order) => {
          const tOn = setTimeout(() => {
            if (destroyed || !sliceEls[sliceIdx]) return;
            sliceEls[sliceIdx].classList.add("is-reveal-to");
            sliceEls[sliceIdx].classList.remove("is-reveal-from");
            const tOff = setTimeout(() => {
              if (!destroyed) sliceEls[sliceIdx]?.classList.remove("is-reveal-to");
            }, 720);
            revealTimers.push(tOff);
          }, order * stagger + 32);
          revealTimers.push(tOn);
        });
        return;
      }
      raf(() => {
        raf(() => {
          if (destroyed) return;
          for (const i of targets) {
            if (!sliceEls[i]) continue;
            sliceEls[i].classList.add("is-reveal-to");
            sliceEls[i].classList.remove("is-reveal-from");
          }
          const tOff = setTimeout(() => {
            if (destroyed) return;
            for (const i of targets) sliceEls[i]?.classList.remove("is-reveal-to");
          }, 700);
          revealTimers.push(tOff);
        });
      });
    }

    function render(mode = "initial") {
      const size = ["hero", "band", "mini"].includes(opts.size) ? opts.size : "hero";
      const lang = opts.lang === "en" ? "en" : "es";
      const interactive = opts.interactive !== false && size !== "mini";
      const showCaption = opts.caption !== false && size !== "mini";
      const color = opts.color || DEFAULT_COLOR;
      const photoInfo = resolvePhoto(opts.photo, size);
      const focus = opts.focus || photoInfo.focus;
      const maxSlices = size === "mini" ? 12 : 16;
      const rawPieces = Array.isArray(opts.pieces) ? opts.pieces : [];
      slicesData = group(rawPieces, maxSlices, lang);
      const boxes = layout(slicesData, { size });
      const shear = size === "mini" || slicesData.length <= 1 ? 0 : (size === "band" ? 1.1 : 1.75);
      const unstarted = slicesData.length > 0 && slicesData.every(s => s.done <= 0.01);

      const isStill = typeof document !== "undefined" && !!document.body?.classList?.contains("still");
      const animateEnter = mode === "initial" && !hasMountedOnce && size !== "mini" && !calm() && !isStill && opts.animateEnter !== false;
      const isSweep = mode === "sweep" && !calm() && !isStill && size !== "mini";

      // Capture previous slice layers before swapping when sweeping between courses.
      let outgoing = null;
      if (isSweep && stageEl && sliceEls.length) {
        outgoing = makeEl("div", "living-outgoing");
        outgoing.setAttribute("aria-hidden", "true");
        for (const oldSlice of sliceEls) outgoing.append(oldSlice);
      }

      rootEl = makeEl("div", `living living--${size}${interactive ? " is-interactive" : ""}${opts.spotlight ? " is-spotlight" : ""}`);
      rootEl.style.setProperty("--living-color", color);
      if (opts.title) rootEl.setAttribute("aria-label", String(opts.title));

      stageEl = makeEl("div", "living-stage");
      if (animateEnter) stageEl.classList.add("is-entering");
      if (isSweep && outgoing) stageEl.classList.add("is-sweeping");

      sliceEls = [];
      hitEls = [];
      seamEls = [];

      if (!slicesData.length) {
        const emptyImg = makeEl("img", "living-img");
        emptyImg.src = photoInfo.src;
        emptyImg.alt = photoInfo.alt || String(opts.title || "");
        emptyImg.decoding = "async";
        emptyImg.style.objectPosition = focus;
        emptyImg.addEventListener("error", () => emptyImg.remove());
        stageEl.classList.add("is-empty");
        stageEl.append(emptyImg, makeEl("div", "living-empty-veil"));
        rootEl.append(stageEl);
        host.replaceChildren(rootEl);
        captionEl = null;
        hasMountedOnce = true;
        attachParallax(size);
        return;
      }

      if (outgoing) stageEl.append(outgoing);
      const sliceContainer = isSweep && outgoing ? makeEl("div", "living-incoming") : stageEl;
      if (sliceContainer !== stageEl) stageEl.append(sliceContainer);

      const seamSvg = slicesData.length > 1
        ? makeSvg("svg", { class: "living-seams", viewBox: "0 0 100 100", preserveAspectRatio: "none", "aria-hidden": "true" })
        : null;

      let defaultIdx = slicesData.findIndex(s => matchesId(s, opts.current));
      if (defaultIdx < 0) defaultIdx = slicesData.findIndex(s => s.state === "fading" || s.fading > 0.02);
      if (defaultIdx < 0) defaultIdx = slicesData.findIndex(s => s.done < 0.99);
      if (defaultIdx < 0) defaultIdx = 0;

      const hitsLayer = interactive ? makeEl("div", "living-hits") : null;
      if (hitsLayer) {
        hitsLayer.setAttribute("role", "group");
        hitsLayer.setAttribute("aria-label", opts.title
          ? (lang === "es" ? `Capítulos de ${opts.title}` : `Chapters of ${opts.title}`)
          : (lang === "es" ? "Capítulos del curso" : "Course chapters"));
      }

      const denom = Math.max(1, slicesData.length - 1);
      for (let i = 0; i < slicesData.length; i++) {
        const slice = slicesData[i];
        const box = boxes[i];
        const isCur = matchesId(slice, opts.current);
        const vis = visual(slice, isCur, unstarted, i === 0);
        const clip = sliceClip(box, i, slicesData.length, shear);

        const sliceNode = makeEl("div", `living-slice is-${vis.kind}${vis.current ? " is-current" : ""}${vis.invite ? " is-invite" : ""}`);
        sliceNode.dataset.id = slice.id;
        sliceNode.dataset.index = String(i);
        sliceNode.style.clipPath = clip;
        sliceNode.style.setProperty("--living-filter", vis.filter);
        sliceNode.style.setProperty("--living-veil", String(vis.veil));
        sliceNode.style.setProperty("--slice-delay", `${Math.round((i / denom) * (isSweep ? 270 : 220))}ms`);

        const baseImg = makeEl("img", "living-img");
        baseImg.src = photoInfo.src;
        baseImg.alt = "";
        baseImg.decoding = "async";
        baseImg.loading = size === "mini" ? "lazy" : "eager";
        if (size === "hero") baseImg.fetchPriority = "high";
        baseImg.style.objectPosition = focus;
        baseImg.addEventListener("error", () => baseImg.remove());
        sliceNode.append(baseImg);

        if (vis.kind === "partial") {
          const fillTop = Math.round((1 - slice.done) * 1000) / 10;
          const fillLayer = makeEl("div", "living-fill");
          fillLayer.style.clipPath = `inset(${fillTop}% 0 0 0)`;
          const litImg = makeEl("img", "living-img living-img-lit");
          litImg.src = photoInfo.src;
          litImg.alt = "";
          litImg.decoding = "async";
          litImg.style.objectPosition = focus;
          litImg.addEventListener("error", () => litImg.remove());
          fillLayer.append(litImg);
          const waterline = makeEl("span", "living-waterline");
          waterline.style.top = `${fillTop}%`;
          sliceNode.append(fillLayer, waterline);
        }

        if (vis.veil > 0) {
          sliceNode.append(makeEl("span", `living-veil living-veil--${vis.veilTone}`));
        }

        if (vis.kind === "done" || vis.kind === "fading" || vis.kind === "updated" || vis.current || vis.invite) {
          sliceNode.append(makeEl("span", "living-slice-rail"));
        }

        if (size === "hero" && (vis.current || vis.invite)) {
          sliceNode.append(makeEl("span", "living-breath"));
        }

        if (size === "hero" || size === "band") {
          sliceNode.append(makeEl("span", "living-reveal-gleam"));
        }

        sliceContainer.append(sliceNode);
        sliceEls.push(sliceNode);

        if (seamSvg && i > 0) {
          const topX = Math.max(0, box.left + shear);
          const botX = Math.max(0, box.left - shear);
          const line = makeSvg("line", {
            x1: topX, y1: 0, x2: botX, y2: 100,
            class: "living-seam",
            "vector-effect": "non-scaling-stroke",
          });
          line.dataset.left = String(i - 1);
          line.dataset.right = String(i);
          seamSvg.append(line);
          seamEls.push(line);
        }

        if (hitsLayer) {
          const tag = slice.href ? "a" : "button";
          const hit = makeEl(tag, `living-hit is-${vis.kind}${vis.current ? " is-current" : ""}`);
          hit.style.width = `${box.width}%`;
          if (tag === "a") hit.href = slice.href;
          else hit.type = "button";
          const stText = stateLabel(slice, vis, lang);
          const detText = sliceDetail(slice, vis, lang);
          const labelParts = [`${i + 1}/${slicesData.length}`, slice.title, stText, detText].filter(Boolean);
          hit.setAttribute("aria-label", labelParts.join(" · "));
          hit.dataset.id = slice.id;
          if (isCur) hit.setAttribute("aria-current", "step");

          hit.addEventListener("pointerenter", () => setActive(i, true));
          hit.addEventListener("focus", () => setActive(i, true));
          hit.addEventListener("click", e => {
            if (e.ctrlKey || e.metaKey || e.shiftKey) return;
            if (slice.onOpen) {
              e.preventDefault();
              slice.onOpen(slice, e, sliceEls[i]);
            }
          });
          hit.addEventListener("keydown", e => {
            let next = -1;
            if (e.key === "ArrowRight") next = (i + 1) % hitEls.length;
            else if (e.key === "ArrowLeft") next = (i - 1 + hitEls.length) % hitEls.length;
            else if (e.key === "Home") next = 0;
            else if (e.key === "End") next = hitEls.length - 1;
            if (next >= 0) {
              e.preventDefault();
              e.stopPropagation();
              hitEls[next].focus();
            }
          });
          hitsLayer.append(hit);
          hitEls.push(hit);
        }
      }

      if (seamSvg) stageEl.append(seamSvg);
      if (hitsLayer) stageEl.append(hitsLayer);

      if (showCaption) {
        captionEl = makeEl("div", "living-caption");
        captionEl.setAttribute("aria-live", "polite");
        stageEl.append(captionEl);
      } else {
        captionEl = null;
      }

      rootEl.append(stageEl);
      const focused = root.document?.activeElement, held = focused && host.contains?.(focused) ? focused.dataset?.id : null;
      host.replaceChildren(rootEl);
      if (held) hitEls.find(x => x.dataset.id === held)?.focus({ preventScroll: true });
      hasMountedOnce = true;
      const heldIdx = held ? hitEls.findIndex(x => x.dataset.id === held) : -1;
      setActive(heldIdx >= 0 ? heldIdx : defaultIdx, true);
      attachParallax(size);

      if (animateEnter) {
        clearTimeout(enterTimer);
        enterTimer = setTimeout(() => {
          if (!destroyed && stageEl) stageEl.classList.remove("is-entering");
        }, 560);
      }

      if (isSweep && outgoing) {
        clearTimeout(sweepTimer);
        sweepTimer = setTimeout(() => {
          if (destroyed) return;
          if (outgoing && outgoing.parentNode) outgoing.remove();
          // Painted again before the movement ended: these pieces are not on screen any more.
          if (sliceContainer !== stageEl && sliceContainer.parentNode === stageEl) sliceContainer.replaceWith(...sliceContainer.childNodes);
          if (stageEl) stageEl.classList.remove("is-sweeping");
        }, 520);
      }

      if (Array.isArray(opts.reveal) && opts.reveal.length) {
        const ids = opts.reveal;
        opts.reveal = null;  // Told once: painting again is not winning it again.
        runReveal(ids, opts.revealStep || 0);
      }
    }

    render("initial");

    return {
      get el() { return rootEl; },
      update(nextOpts = {}) {
        if (destroyed) return;
        opts = { ...opts, ...nextOpts };
        render("update");
      },
      sweepTo(nextOpts = {}) {
        if (destroyed) return;
        clearTimeout(sweepTimer);
        opts = { ...opts, ...nextOpts };
        render("sweep");
      },
      reveal(ids, stepMs = 0) {
        runReveal(ids, stepMs);
      },
      setActive(indexOrId) {
        setActive(indexOrId, false);
      },
      destroy() {
        destroyed = true;
        clearRevealTimers();
        clearTimeout(enterTimer);
        clearTimeout(sweepTimer);
        detachParallax();
        if (rootEl && rootEl.parentNode) rootEl.remove();
        rootEl = null;
        stageEl = null;
        captionEl = null;
        sliceEls = [];
        hitEls = [];
        seamEls = [];
      },
    };
  }

  living.group = group;
  living.layout = layout;
  living.visual = visual;
  living.transition = transition;
  living.resolvePhoto = resolvePhoto;
  living.deriveState = deriveState;

  root.living = living;
  root.StudyLiving = living;
})(typeof window !== "undefined" ? window : globalThis);
