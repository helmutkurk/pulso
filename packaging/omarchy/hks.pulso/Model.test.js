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
    assert.equal(m.overdueNote(null, null, NOW), "");
    assert.match(m.tooltip(null, null, NOW), /Sin estado del vigilante/);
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


test("overdue warning survives partial sync and uses the API when watcher is stale", () => {
    const overdue = live({sync_overdue: true, hours_since_complete_sync: 48.7, last_sync_outcome: "partial"});
    assert.match(m.overdueNote(overdue, null, NOW), /48 h/);
    assert.match(m.tooltip(overdue, null, NOW), /Acércala al PC/);
    const api = {sync_overdue: true, hours_since_complete_sync: 50};
    assert.match(m.overdueNote({...overdue, updated_ms: NOW - 121000}, api, NOW), /50 h/);
    assert.equal(m.overdueNote(live({sync_overdue: false}), api, NOW), "");
    assert.equal(m.overdueNote(live(), null, NOW), "");
    assert.equal(m.overdueNote(null, {sync_overdue: false, hours_since_complete_sync: null}, NOW), "");
});


test("retained complete time ages without the API and clears for a newer API completion", () => {
    const old = live({ updated_ms: NOW - 121000, last_complete_sync_ms: NOW - 49 * 3600000,
        sync_overdue: false, hours_since_complete_sync: 23 });
    assert.match(m.overdueNote(old, null, NOW), /49 h/);
    assert.equal(m.overdueNote(old, {sync_overdue: false, hours_since_complete_sync: 0}, NOW), "");
    assert.equal(m.overdueNote(live({last_complete_sync_ms: NOW + 1000}), null, NOW), "");
});

test("only the complete timestamp controls the daily boundary", () => {
    const snapshot = live({
        last_complete_sync_ms: NOW - 24 * 3600000,
        last_sync_ms: NOW,
        last_sync_outcome: "no_ack_boundary",
        sync_overdue: false,
        hours_since_complete_sync: 24
    });
    assert.equal(m.overdueNote(snapshot, null, NOW), "");
    assert.match(m.overdueNote(snapshot, null, NOW + 1000), /24 h/);
});


test("cached API freshness keeps aging after the popup closes", () => {
    const api = {sync_overdue: false, hours_since_complete_sync: 24};
    assert.equal(m.overdueNote(null, api, NOW, NOW), "");
    assert.match(m.overdueNote(null, api, NOW + 3600000, NOW), /25 h/);
    assert.match(m.tooltip(null, api, NOW + 3600000, NOW), /25 h/);
    assert.equal(m.overdueNote(null, {sync_overdue: false, hours_since_complete_sync: null}, NOW + 3600000, NOW), "");
});
