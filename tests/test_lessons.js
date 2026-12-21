const assert = require("node:assert/strict");
const Lessons = require("../ui/Lessons.js");

const all = Lessons.all();
assert.equal(all.length, 7);
assert.equal(Lessons.byId("L04").id, "L04");
assert.equal(Lessons.byId("nope"), null);

// Every lesson carries the fields the panel renders.
for (const lesson of all) {
  assert.match(lesson.id, /^L[0-9]{2}$/);
  assert.ok(lesson.title.length > 3);
  assert.ok(lesson.summary.length > 10);
  assert.ok(lesson.body.length > 80);
  assert.ok(Array.isArray(lesson.tags) && lesson.tags.length >= 1);
}

// Search covers id, title, summary, tags and body, case-insensitively.
assert.equal(Lessons.filter("", "").length, 7);
assert.deepEqual(Lessons.filter("colors.toml", "").map((l) => l.id), ["L03"]);
assert.deepEqual(Lessons.filter("", "ai").map((l) => l.id), ["L06"]);
assert.deepEqual(Lessons.filter("COLORS.TOML", "").map((l) => l.id), ["L03"]);
assert.deepEqual(Lessons.filter("zzz", "").map((l) => l.id), []);
assert.equal(Lessons.filter("no-such-token", "").length, 0);
// A tag that no lesson carries yields nothing.
assert.equal(Lessons.filter("", "missing-tag").length, 0);
// Query and tag combine (AND).
assert.equal(Lessons.filter("doctor", "debug").length, 1);

const tags = Lessons.tagList();
assert.ok(tags.includes("setup") && tags.includes("ai"));
assert.equal(new Set(tags).size, tags.length);

// Completion helpers are pure over the persisted id list.
assert.equal(Lessons.isComplete("L01", ["L01"]), true);
assert.equal(Lessons.isComplete("L02", ["L01"]), false);
assert.equal(Lessons.isComplete("L01", null), false);
assert.equal(Lessons.completedCount(["L01", "L03", "L99"]), 2);
assert.equal(Lessons.nextIncomplete(["L01"]).id, "L02");
assert.equal(Lessons.nextIncomplete(all.map((l) => l.id)), null);
assert.equal(Lessons.nextIncomplete([]).id, "L01");

// Catalogs stay in sync and every panel lookup has a catalog entry.
const fs = require("node:fs");
const path = require("node:path");
const en = JSON.parse(fs.readFileSync(path.join(__dirname, "../i18n/en.json"), "utf8"));
const de = JSON.parse(fs.readFileSync(path.join(__dirname, "../i18n/de.json"), "utf8"));
assert.deepEqual(Object.keys(de).sort(), Object.keys(en).sort());
for (const [key, value] of Object.entries(en)) {
  assert.equal(typeof value, "string", key);
  assert.ok(value.length > 0, key);
}
const qml = fs.readFileSync(path.join(__dirname, "../ui/ControlView.qml"), "utf8");
const used = new Set([...qml.matchAll(/root\.t\(\s*"([^"]+)"/g)].map((m) => m[1]));
assert.ok(used.size > 10);
for (const key of used) assert.ok(en[key], "missing i18n catalog entry: " + key);

console.log("ok - bundled lesson model, search, tags, progress helpers and i18n catalogs");
