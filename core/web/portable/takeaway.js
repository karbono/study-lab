"use strict";
// What leaves the course as a file for other programs: cards for Anki and study days for a calendar.
(root => {
  const DAYS = { 1: [6], 2: [2, 6], 3: [1, 3, 5], 4: [1, 2, 4, 5], 5: [1, 2, 3, 4, 5], 6: [1, 2, 3, 4, 5, 6], 7: [0, 1, 2, 3, 4, 5, 6] };
  const day = 86400000, at = s => Date.UTC(...s.split("-").map((n, i) => i === 1 ? n - 1 : +n)), iso = ms => new Date(ms).toISOString().slice(0, 10);
  const line = s => String(s ?? "").replace(/[\t\r\n]+/g, " ").trim();

  // Anki reads this text file on its own: the first lines say how. Its fields are HTML.
  function field(text) {
    const html = s => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
    return String(text ?? "").replace(/\r/g, "").trim().split(/(```[\s\S]*?(?:```|$))/).map((part, i) => i % 2
      ? "<pre>" + html(part.replace(/^```(?:[^\n]*\n)?|\n?```$/g, "")) + "</pre>"
      : html(part).split(/(`[^`\n]+`)/).map((x, j) => j % 2 ? "<code>" + x.slice(1, -1) + "</code>" : x.replace(/\*\*([^*\n]+)\*\*/g, "<b>$1</b>")).join("")).join("")
      .replace(/\t/g, "    ").replace(/\n/g, "<br>").replace(/^#/, "&#35;");  // a line with # is a comment there
  }
  function anki(cards, title) {
    const tag = s => line(s).replace(/["\s]+/g, "-").replace(/^-|-$/g, "");  // a quote would open a field without end
    return ["#separator:tab", "#html:true", "#notetype:Basic", "#deck:" + line(title).replace(/::+/g, ":"), "#tags column:3",
      ...cards.map(c => [field(c.question), field(c.answer), tag(c.tag)].join("\t"))].join("\n") + "\n";
  }

  // Chapters shared out among the study days, in order. The last day may be later than the date: whoever reads it decides.
  const MOST = 1000;  // days: with more than that, the pace is not a plan
  function sessions(chapters, plan, today) {
    const minutes = plan.minutes || 45, days = DAYS[plan.days] || DAYS[5], out = [];
    const rest = chapters.map(c => ({ title: c.title, minutes: Math.max(1, c.minutes || 15) }));
    for (let d = at(today); rest.length && out.length < MOST; d += day) {
      if (!days.includes(new Date(d).getUTCDay())) continue;
      let left = minutes;
      const titles = [];
      while (rest.length && left > 0) {
        const part = Math.min(left, rest[0].minutes);
        titles.push(rest[0].title);
        left -= part;
        if (!(rest[0].minutes -= part)) rest.shift();
      }
      out.push({ date: iso(d), titles, minutes });
    }
    return out;
  }
  // Lines of a calendar have 75 bytes at most, and a letter is never cut.
  function fold(text) {
    const size = new TextEncoder(), out = [];
    let now = "", room = 75;
    for (const c of text) {
      const n = size.encode(c).length;
      if (n > room) { out.push(now); now = " "; room = 74; }
      now += c; room -= n;
    }
    return [...out, now].join("\r\n");
  }
  function calendar({ id, title, rows, start, exam, stamp, words }) {
    const text = s => String(s).replace(/\\/g, "\\\\").replace(/\r\n?|\n/g, "\\n").replace(/([;,])/g, "\\$1");
    const when = (date, min) => { const [h, m] = start.split(":").map(Number); return new Date(at(date) + (h * 60 + m + min) * 60000).toISOString().slice(0, 16).replace(/[-:]/g, "") + "00"; };
    // The same identifiers every time: importing it again moves the days instead of repeating them.
    const event = (key, ...more) => ["BEGIN:VEVENT", `UID:${id}-${key}@study-lab`, "DTSTAMP:" + stamp, ...more, "END:VEVENT"];
    return ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Study Lab//EN", "CALSCALE:GREGORIAN", "X-WR-CALNAME:" + text(title),
      ...rows.flatMap((r, i) => event("day-" + (i + 1), "DTSTART:" + when(r.date, 0), "DTEND:" + when(r.date, r.minutes), "SUMMARY:" + text(title + " · " + r.titles[0] + (r.titles.length > 1 ? " +" + (r.titles.length - 1) : "")),
        "DESCRIPTION:" + text(r.titles.join("\n")), "BEGIN:VALARM", "ACTION:DISPLAY", "TRIGGER:-PT10M", "DESCRIPTION:" + text(title), "END:VALARM")),
      ...exam ? event("exam", "DTSTART;VALUE=DATE:" + exam.replace(/-/g, ""), "SUMMARY:" + text(words.exam + " · " + title)) : [],
      "END:VCALENDAR"].map(fold).join("\r\n") + "\r\n";
  }
  const api = { MOST, anki, field, sessions, calendar };
  root.StudyTake = api;
  if (typeof module !== "undefined") module.exports = api;
})(typeof window === "undefined" ? globalThis : window);
