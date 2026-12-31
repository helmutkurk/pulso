// Run with: node --test packaging/omarchy/io.github.helmutkurk.pulso/Model.test.js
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
    assert.equal(m.overdueNote(live({sync_overdue: false, last_complete_sync_ms: NOW - 3600000}), api, NOW), "");
    // A fresh watcher without a complete-sync timestamp knows nothing: the API decides.
    assert.match(m.overdueNote(live({sync_overdue: false, last_complete_sync_ms: null}), api, NOW), /50 h/);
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

const summary = (values = {}) => ({ metrics: Object.fromEntries(
    Object.entries(values).map(([id, value]) => [id, { value, quality: "low" }])) });

test("rings use estimate metrics only, keep zero and hide invalid values", () => {
    assert.deepEqual(m.gauges(null).map(g => g.text), ["sin dato", "sin dato", "sin dato"]);
    const day = summary({ recovery_estimate: 15, day_strain_estimate: 0, sleep_performance_estimate: 81 });
    assert.deepEqual(m.gauges(day).map(g => g.text), ["15 %", "0,0", "81 %"]);
    assert.equal(m.recoveryLabel(day, true), "15 %");
    assert.equal(m.recoveryLabel(day, false), "");
    assert.equal(m.recoveryLabel(summary({ readiness_score: 90 }), true), "");
    assert.equal(m.recoveryLabel(summary({ recovery_estimate: 101 }), true), "");
    assert.equal(m.recoveryLabel(summary({ recovery_estimate: NaN }), true), "");
    assert.deepEqual(m.gauges(day).map(g => g.quality), ["est. baja", "est. baja", "est. baja"]);
    day.metrics.sleep_performance_estimate.quality = "ok";
    assert.equal(m.gauges(day)[2].quality, "est. buena");
    day.metrics.day_strain_estimate.quality = "unsupported";
    assert.equal(m.gauges(day)[1].text, "sin dato");
    day.metrics.recovery_estimate.quality = "insufficient";
    assert.equal(m.recoveryLabel(day, true), "");
});

test("latest data selection is independent of response ordering", () => {
    assert.equal(m.latestDay({days: [{date:"2024-02-02",has_data:true}, {date:"2024-02-03",has_data:false},
        {date:"2024-02-01",has_data:true}, {date:"<img>",has_data:true}]}).date, "2024-02-02");
    assert.equal(m.latestDay(null), null);
});

test("HR epoch window includes yesterday, retains missing minutes and rejects future data", () => {
    const end = NOW/1000;
    const points = m.hrChart({points: {t:[end-21601,end-21600,end-120,end-60,end,end+1], bpm:[80,60,null,500,90,95]}}, NOW);
    assert.equal(points.length,4);
    assert.deepEqual(points.map(p=>p.y),[60,null,null,90]);
    assert.equal(points[0].x,0);
    assert.equal(points[3].x,1);
    assert.deepEqual(m.hrChart(null,NOW),[]);
});

test("wrist state is always qualified by last sync and has an honest unknown", () => {
    assert.match(m.wristLabel(null,NOW), /sin dato.*última sincronización/);
    assert.match(m.wristLabel({state:"on",event_at:NOW/1000-3600},NOW), /En la muñeca · hace 1 h/);
    assert.match(m.wristLabel({state:"off",event_at:NOW/1000-60},NOW), /Quitada · hace 1 min/);
    assert.match(m.wristLabel({state:"off",event_at:NOW/1000+60},NOW), /sin dato/);
});

test("buzz requires recent reachable API status and confirms only successful actions", () => {
    const status = {phase:"visible",stale:false,updated_ms:NOW};
    assert.equal(m.canBuzz(status,NOW,NOW),true);
    for (const phase of ["away","error","watcher_off","syncing","connecting"])
        assert.equal(m.canBuzz({...status,phase},NOW,NOW),false);
    assert.equal(m.canBuzz({...status,stale:true},NOW,NOW),false);
    assert.equal(m.canBuzz(status,NOW+31000,NOW),false);
    assert.equal(m.canBuzz(null,NOW,NOW),false);
    assert.equal(m.buzzNote({ok:true},200),"Vibración enviada.");
    assert.doesNotMatch(m.buzzNote({ok:false,message:'<img src="https://invalid">'},200), /<|Vibración enviada/);
});

function exchange(limit) {
    const seen = [];
    let inCallback = false;
    const request = {
        readyState: 0, status: 0, responseText: "", headers: { "Content-Length": "2" }, aborted: false,
        getResponseHeader(name) { return this.headers[name] ?? ""; },
        // Like QML, aborting reports a finished request with no status, and crashes inside a callback.
        abort() { assert.equal(inCallback, false); this.aborted = true; this.step(4, { status: 0, responseText: "" }); },
        step(readyState, fields) { Object.assign(this, fields, { readyState }); inCallback = true; this.onreadystatechange(); inCallback = false; },
    };
    const timeout = { stopped: false, stop() { this.stopped = true; }, restart() { this.restarted = true; }, destroy() {} };
    m.bounded(request, timeout, limit, (text, status) => seen.push([text, status]));
    return { seen, request, timeout };
}

test("a finished request reports its body once and stops its deadline", () => {
    const { seen, request, timeout } = exchange(10);
    request.step(2, { status: 200 });
    request.step(3, { responseText: "{}" });
    request.step(4);
    timeout.expired();
    assert.deepEqual(seen, [["{}", 200]]);
    assert.equal(timeout.stopped, true);
});

test("a stalled request is aborted at its deadline and reported once", () => {
    const { seen, request, timeout } = exchange(10);
    timeout.expired();
    assert.equal(request.aborted, true);
    assert.deepEqual(seen, [[null, 0]]);
});

test("an answer is refused at its headers unless it declares an acceptable length", () => {
    for (const headers of [{ "Content-Length": "11" }, {}]) {
        const { seen, request, timeout } = exchange(10);
        request.step(2, { status: 200, headers });
        assert.equal(timeout.restarted, true);
        assert.equal(timeout.interval, 0);
        timeout.expired();
        assert.equal(request.aborted, true);
        assert.deepEqual(seen, [[null, 200]]);
    }
});

test("a body longer than declared is aborted", () => {
    const { seen, request, timeout } = exchange(10);
    request.step(2, { status: 200 });
    request.step(3, { responseText: "x".repeat(10) });
    assert.equal(timeout.restarted, undefined);
    request.step(3, { responseText: "x".repeat(11) });
    timeout.expired();
    assert.equal(request.aborted, true);
    assert.deepEqual(seen, [[null, 200]]);
});

test("a refused connection is reported without a status", () => {
    const { seen, request } = exchange(10);
    request.step(4, { status: 0, headers: {} });
    assert.deepEqual(seen, [["", 0]]);
});

test("an unreadable body is no body", () => {
    assert.equal(m.parseBody("{"), null);
    assert.equal(m.parseBody(null), null);
    assert.deepEqual(m.parseBody('{"ok":true}'), { ok: true });
});
