"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const { pace, DEFAULTS } = require("../core/web/survey.js");
const TODAY = "2026-12-22";
const plan = extra => ({ ...DEFAULTS, minutes: 30, ...extra });

test("nobody has to know how much time they will have", () => {
  assert.equal(DEFAULTS.minutes, null);
  const free = pace(plan({ minutes: null }), 300, TODAY);
  assert.deepEqual([free.fits, free.finish, free.minutes, free.over], ["open", null, null, false]);
  // With a date it says what it takes each day, without blaming anybody.
  const dated = pace(plan({ minutes: null, date: "2027-01-01" }), 300, TODAY);
  assert.deepEqual([dated.fits, dated.minutes, dated.move], ["open", 40, null]);
  assert.equal(pace(plan({ minutes: null, date: TODAY }), 300, TODAY).minutes, Infinity);
  assert.equal(pace(plan({ minutes: null, date: "2026-12-21" }), 300, TODAY).over, true);
  assert.deepEqual([pace(plan({ minutes: null, hours: 2 }), 200, TODAY).fits, pace(plan({ minutes: null, hours: 9 }), 200, TODAY).fits], ["no", "yes"]);
});
test("without a date or a limit it only says when it would end", () => {
  const p = pace(plan({ minutes: 30, days: 7 }), 300, TODAY);
  assert.equal(p.fits, "open");
  assert.equal(p.finish, "2027-01-01");
  assert.equal(pace(null, 300, TODAY), null);
});
test("the date decides between yes, just about and no", () => {
  const at = need => pace(plan({ minutes: 60, days: 7, date: "2027-01-01" }), need, TODAY);
  assert.equal(at(0).have, 600);
  assert.equal(at(510).fits, "yes");
  assert.equal(at(511).fits, "tight");
  assert.equal(at(601).fits, "no");
});
test("an hour limit counts even when the date is far", () => {
  const p = pace(plan({ hours: 2, date: "2027-12-01" }), 200, TODAY);
  assert.deepEqual([p.have, p.fits, p.limit], [120, "no", true]);
  assert.equal(pace(plan({ hours: 2 }), 100, TODAY).fits, "yes");
});
test("today and past dates leave no time", () => {
  assert.deepEqual([pace(plan({ date: TODAY }), 10, TODAY).have, pace(plan({ date: TODAY }), 10, TODAY).over], [0, false]);
  assert.equal(pace(plan({ date: "2026-12-21" }), 10, TODAY).over, true);
});
test("every suggested change is enough by itself", () => {
  for (const minutes of [10, 30, 45, 120]) for (const days of [1, 3, 5, 7]) for (const need of [40, 205, 1700]) for (const date of ["2026-12-25", "2027-01-20", "2027-06-01"]) {
    const base = plan({ minutes, days, date }), p = pace(base, need, TODAY);
    if (p.fits === "yes") continue;
    const say = JSON.stringify({ minutes, days, need, date, p });
    assert.equal(pace({ ...base, date: p.move }, need, TODAY).fits, "yes", "date " + say);
    if (p.minutes) assert.equal(pace({ ...base, minutes: p.minutes }, need, TODAY).fits, "yes", "minutes " + say);
    if (p.days) assert.equal(pace({ ...base, days: p.days }, need, TODAY).fits, "yes", "days " + say);
  }
});
