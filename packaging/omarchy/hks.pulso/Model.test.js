// Run with: node --test packaging/omarchy/hks.pulso/Model.test.js
const test = require("node:test");
const assert = require("node:assert");
const m = require("./Model.js");

const NOW = 1_800_000_000_000;
const live = (extra) => ({ schema: 1, updated_ms: NOW, phase: "live", device_name: "Strap", ...extra });
const value = (rows, label) => rows.find((r) => r.label === label)?.value;

test("missing, broken or stale state reads as watcher off", () => {
    assert.equal(m.parseLive("not json"), null);
    assert.equal(m.phaseOf(null, NOW), "watcher_off");
    assert.equal(m.phaseOf(live({ updated_ms: NOW - 121_000 }), NOW), "watcher_off");
    assert.equal(m.phaseOf(live(), NOW), "live");
});

test("heart rate shows only while fresh", () => {
    const rows = (age) => m.connectionRows(live({ hr_bpm: 61, hr_ms: NOW - age }), null, NOW);
    assert.equal(value(rows(1000), "Pulso"), "61 lpm");
    assert.equal(value(rows(60_000), "Pulso"), undefined);
});

test("an incomplete sync states its outcome", () => {
    const rows = m.connectionRows(live({ last_sync_ms: NOW - 7_200_000, last_sync_outcome: "disconnected" }), null, NOW);
    assert.equal(value(rows, "Última sincronización"), "hace 2 h · se desconectó a medias");
    assert.equal(m.outcomeNote("complete"), "");
});

test("stored values fill in when the watcher is off", () => {
    const status = { last_success_at: NOW / 1000 - 3600, collection: { name: "Mine", battery_pct: 80, battery_observed_at: NOW / 1000 } };
    const rows = m.connectionRows(null, status, NOW);
    assert.equal(value(rows, "Batería"), "80 %");
    assert.equal(value(rows, "Última sincronización"), "hace 1 h");
    assert.equal(value(rows, "Próxima"), "sin dato");
    assert.equal(m.deviceName(null, status), "Mine");
});

test("markup in untrusted text is neutralised", () => {
    const text = m.tooltip(live({ device_name: '<img src="https://example.invalid/t">' }), null, NOW);
    assert.ok(!text.includes("<") && !text.includes(">"));
});

test("the newest day with data is shown, with unavailable values named", () => {
    const block = m.dayBlock({ days: [
        { date: "2030-01-01", has_data: true, readiness_score: null, daily_strain: 7.25, sleep_duration_min: 431, wear_minutes: 30 },
        { date: "2030-01-02", has_data: false },
    ] }, "2030-01-02");
    assert.equal(block.title, "Último día con datos: 1 ene");
    assert.deepEqual(block.rows.map((r) => r.value), ["no disponible", "7,3", "7 h 11 min", "30 min"]);
    assert.equal(m.dayBlock({ days: [] }, "2030-01-02"), null);
});
