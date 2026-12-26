"use strict";
// Pure session rules: how a piece fades, how a miss comes back, what today turned on.
// No DOM. The full-screen layer lives in flow.js.
window.StudySession = (() => {
  const DAY = 86400000;
  const GAPS = [0, 1, 3, 7, 16, 35];

  function clamp(n, a = 0, b = 1) {
    n = Number(n);
    if (!Number.isFinite(n)) return a;
    return Math.min(b, Math.max(a, n));
  }

  // Colour lost because a card is due. Same gaps as grade(): 0, 1, 3, 7, 16, 35 days.
  function fade(stat, now) {
    if (!stat || !Number.isFinite(stat.level)) return 0;
    if (stat.level <= 0) return 1;
    if (!Number.isFinite(stat.due) || !Number.isFinite(now) || now <= stat.due) return 0;
    const span = GAPS[Math.min(GAPS.length - 1, stat.level)] * DAY;
    if (!span) return 1;
    return clamp((now - stat.due) / span);
  }

  function light(piece) {
    const done = clamp(piece?.done);
    const fading = done > 0 ? clamp(piece?.fading) : 0;
    return done * (1 - fading);
  }

  // read: the chapter itself is marked done. cards: its real questions. No cards → the mark alone.
  function progress({ read = false, cards = [], stats = {}, now = Date.now() } = {}) {
    const rows = (cards || []).filter(c => c && c.key);
    if (!rows.length) return { done: read ? 1 : 0, fading: 0 };
    let learned = 0, fadeSum = 0, known = 0;
    for (const c of rows) {
      const stat = stats[c.key];
      if (!stat || !Number.isFinite(stat.level)) continue;
      known++;
      if (stat.level >= 1) learned++;
      fadeSum += fade(stat, now);
    }
    const done = read ? 1 : learned / rows.length;
    const fading = done > 0 && known ? fadeSum / known : 0;
    return { done, fading };
  }

  // A miss returns once, after the cards still waiting. The last card, or a second miss, leaves the round.
  // It is already due again in the saved progress. Nothing here punishes or loops.
  function step(pending, misses, ok) {
    const queue = Array.isArray(pending) ? pending : [];
    const seen = misses && typeof misses === "object" ? { ...misses } : {};
    if (!queue.length) return { pending: [], misses: seen };
    const [cur, ...rest] = queue;
    if (ok) return { pending: rest, misses: seen };
    const times = seen[cur] || 0;
    seen[cur] = times + 1;
    if (times >= 1 || !rest.length) return { pending: rest, misses: seen };
    return { pending: [...rest, cur], misses: seen };
  }

  function won(before, pieces) {
    const ids = [];
    for (const p of pieces || []) {
      if (!p || p.id == null) continue;
      const was = before?.[p.id] || { done: 0, light: 0 };
      const done = clamp(p.done);
      if (light(p) > (Number(was.light) || 0) + 0.02 || (done >= 1 && (Number(was.done) || 0) < 1)) ids.push(p.id);
    }
    return ids;
  }

  function gained(before, pieces) {
    const fresh = [], restored = [], moved = [];
    for (const p of pieces || []) {
      if (!p || p.id == null) continue;
      const was = before?.[p.id] || { done: 0, light: 0 };
      const wasDone = clamp(was.done), wasLight = clamp(was.light);
      const done = clamp(p.done), now = light(p);
      if (done >= 1 && wasDone < 1) fresh.push(p.title || "");
      else if (now > wasLight + 0.02 && done <= wasDone + 0.02) restored.push(p.title || "");
      else if (done > wasDone + 0.02) moved.push(p.title || "");
    }
    return { fresh: fresh.filter(Boolean), restored: restored.filter(Boolean), moved: moved.filter(Boolean) };
  }

  // The first real question of a chapter that is still open. Nothing invented, and no empty slot.
  function hook(chapters) {
    for (const c of chapters || []) {
      if (!c || clamp(c.done) >= 1) continue;
      const questions = (c.questions || []).map(q => String(q || "").trim()).filter(Boolean);
      if (!questions.length) continue;
      return { id: c.id, title: c.title || "", question: questions[0] };
    }
    return null;
  }

  return { fade, light, progress, step, won, gained, hook, clamp };
})();
