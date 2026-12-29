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

  // Words the explanation shares with an example of its chapter: «640», «-n», /srv/shop, chmod.
  // Nothing is added by hand: with nothing in common, there is nothing to point at.
  const PLAIN = new Set("from with this that then else when while each into only have your more para como sobre entre desde hasta cada esta este esto cuando donde porque pero solo true false none null echo print return import name nombre".split(" "));
  const WORD = /--?[A-Za-z][\w-]*|\/?[\p{L}\d_][\p{L}\d_.\/:@+-]*/gu;
  const trim = w => w.replace(/[.:,;\/+-]+$/, "");
  const words = text => [...String(text || "").matchAll(WORD)].map(m => ({ word: trim(m[0]), at: m.index })).filter(x => x.word.length > 1);
  // A path or a pair is also its parts, each one where it is.
  function parts({ word, at }) {
    const out = [{ word, at }];
    if (/[\/:@.]/.test(word)) for (const m of word.matchAll(/[^\/:@.]+/g)) if (m[0].length > 1 && m[0] !== word) out.push({ word: m[0], at: at + m.index });
    return out;
  }
  const technical = w => /[\d_\/]/.test(w) || /^--?[a-z]/i.test(w) || /[a-z][A-Z]/.test(w) || /\w\.\w/.test(w);
  // -r and -R are not the same option. The rest is, whatever its case.
  const key = w => /^--?[A-Za-z]/.test(w) ? w : w.toLowerCase();
  function shared(text, code, most = 7) {
    const said = new Map(), clean = String(text || "").replace(/```[\s\S]*?```/g, " ").replace(/\[([^\]]+)\]\([^)]+\)/g, "$1");
    const loud = new Set();
    for (const { word } of words(clean)) {
      const k = key(word);
      said.set(k, (said.get(k) || 0) + 1);
      // OSPF in the text is ospf in the order.
      if (/^[\p{Lu}\d-]{2,}$/u.test(word) && /\p{Lu}/u.test(word)) loud.add(k);
    }
    const found = new Map();
    String(code || "").split("\n").forEach(line => {
      if (/^\s*(#|--\s|\/\/)/.test(line)) return;
      const order = line.replace(/^\s*(?:\$ )?(?:sudo )?/, "").match(/^[a-z][\w.-]*/)?.[0];
      for (const x of words(line)) for (const p of parts(x)) {
        const w = p.word, k = key(w);
        if (!said.has(k) || PLAIN.has(k)) continue;
        const rank = technical(w) || loud.has(k) ? 3 : w === order ? 2 : w.length > 3 ? 1 : 0;
        if (!rank) continue;
        if (!found.has(k)) found.set(k, { word: w, rank, at: (k === w ? clean : clean.toLowerCase()).indexOf(k) });
      }
    });
    // A word said everywhere explains nothing.
    return [...found.values()].filter(x => said.get(key(x.word)) < 9).sort((a, b) => b.rank - a.rank || a.at - b.at).slice(0, most).map(x => x.word);
  }
  // The text cut where those words are: [{text}, {text, word}].
  function cut(text, list) {
    const s = String(text), out = [], known = new Map(list.map(w => [key(w), w]));
    let from = 0;
    for (const x of words(s)) for (const p of known.has(key(x.word)) ? [x] : parts(x).slice(1)) {
      const word = known.get(key(p.word));
      if (!word || p.at < from) continue;
      if (p.at > from) out.push({ text: s.slice(from, p.at) });
      out.push({ text: p.word, word });
      from = p.at + p.word.length;
    }
    if (from < s.length) out.push({ text: s.slice(from) });
    return out;
  }
  // What the chapter says about a word, in its own sentence.
  function says(text, word) {
    const flat = String(text || "").replace(/```[\s\S]*?```/g, " ").replace(/\[([^\]]+)\]\([^)]+\)/g, "$1").replace(/[`*]/g, "");
    const all = flat.split(/\n{2,}/).flatMap(p => p.replace(/\s+/g, " ").trim().split(/(?<=[.!?])\s+(?=[\p{Lu}¿¡\d«“])/u));
    return all.find(x => cut(x, [word]).some(y => y.word)) || "";
  }

  // Only use material linked to this exercise. Similar titles can span several chapters.
  function exerciseContext(course, item) {
    const refs = new Set([item.source, ...(item.sources || [])].filter(Boolean));
    const matches = ids => ids?.some(id => refs.has(id));
    const units = course.units || [];
    const unit = item.unit ? units.find(u => u.id === item.unit) : units.find(u => matches(u.chunks));
    const lesson = course.lessons?.find(l => matches(l.sources));
    const heading = item.kind === "command" && item.title?.split(" · ").slice(1).join(" · ");
    const topic = unit?.title || heading || lesson?.title || course.title;
    const command = item.kind === "command";
    const tool = command && String(item.title || "").match(/^([\w.-]+) · /)?.[1];
    const slash = command && /^\/[\w-]+(?:\s|$)/.test(item.answer || "");
    const model = slash && item.answer.match(/^\/model\s+([\w.-]+)$/)?.[1];
    const claude = model && (/\bclaude code\b/i.test([course.title,topic,lesson?.title].join(" ")) ||
      !item.source && !item.unit && /^(opus|sonnet|haiku)$/i.test(model) && course.exercises?.some(x => /^claude · /.test(x.title) && /\bclaude code\b/i.test(x.task)));
    const before = (unit?.prereqs || []).map(id => units.find(u => u.id === id)?.title).filter(Boolean);
    const prompt = item.statement || item.task || "";
    const theory = unit?.theory?.text || "";
    const [term] = shared(theory, prompt, 1);
    const candidates = [unit?.objective, term && says(theory, term), lesson?.summary];
    // A solution may span several lines, including a single command that gives it away.
    const clean = x => String(x || "").replace(/\s+/g, " ").trim().toLowerCase();
    const answers = [item.answer, item.solution, ...(item.alt || [])].flatMap(x => String(x || "").split("\n")).map(clean).filter(Boolean);
    const explanation = candidates.find(line => line && line.length <= 320 &&
      ![topic, item.title, prompt].some(x => clean(x).includes(clean(line))) &&
      !answers.some(answer => clean(line).includes(answer)) && !line.includes("```"));
    return { topic, before, explanation, tool, slash, model, claude };
  }

  // Old packs may contain generated cards and shell comments from before import filtering.
  function usableCard(c) {
    if (/^(?:WHAT|WHERE|HOW|VERIFY)$/i.test(c.answer) && /____/.test(c.question) &&
        /\bWHAT\s*[,/]\s*WHERE\s*[,/]\s*HOW\s*[,/]\s*VERIFY\b/i.test(c.question.replace("____",c.answer))) return false;
    return !(/____/.test(c.question) && /(?:____|[\w-]+)\s*:\s*\[\s*\p{L}[^\]\n]{0,99}\](?!\()/u.test(c.question));
  }

  function usableCommand(c) {
    if (c.kind !== "command" || !/^[\w.-]+ · /.test(c.title || "")) return true;
    return !/\b(?:dans|avec|pour|tous|toutes|fichiers?|afficher|lister|copier)\b/i.test(c.task) &&
      !/^\w+ (?:the|el|la) (?:service|servicio|app|application|aplicación|server|servidor|container|contenedor)$/i.test(c.task);
  }

  return { usableCard, usableCommand, exerciseContext, shared, cut, says, fade, light, progress, step, won, gained, hook, clamp };
})();
