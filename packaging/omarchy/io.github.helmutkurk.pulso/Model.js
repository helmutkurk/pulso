// Pure logic for the Pulso bar widget: live.json and API answers in, display strings out.
// UI text is Spanish, as requested for this widget.

var STALE_MS = 120000;
var HR_FRESH_MS = 30000;
// Keep aligned with pulso.sync_freshness: preventive daily reminder, not buffer capacity.
var SYNC_OVERDUE_HOURS = 24;
var MAX_RESPONSE = 2097152;

var PHASES = {
    live: "Conectada, midiendo en vivo",
    connecting: "Conectando…",
    syncing: "Sincronizando…",
    visible: "Al alcance",
    away: "Fuera de alcance",
    error: "Error de conexión",
    watcher_off: "Sin estado del vigilante"
};

// Pulse line, the same mark as the app icon. State is shown by colour and tooltip.
var LOGO = String.fromCodePoint(0xf0430);

var COMPLETE = ["complete", "success", "no_ack_boundary"];

var OUTCOMES = {
    idle: "sin datos nuevos",
    partial: "parcial",
    failed: "fallida",
    time_limit: "cortada por tiempo",
    disconnected: "se desconectó a medias",
    storage_failure: "fallo al guardar",
    cancelled: "cancelada",
    strap_not_found: "manilla no encontrada",
    running: "en curso"
};

var MONTHS = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"];

// The shared tooltip and buttons are not ours to configure, so strip markup characters.
function plain(value, limit) {
    if (typeof value !== "string")
        return "";
    return value.replace(/[<>&\u0000-\u001f]/g, " ").trim().slice(0, limit || 80);
}

function num(value) {
    return typeof value === "number" && isFinite(value) ? value : null;
}

function parseLive(text) {
    try {
        var data = JSON.parse(text);
        return data && data.schema === 1 && num(data.updated_ms) !== null ? data : null;
    } catch (e) {
        return null;
    }
}

function phaseOf(live, now) {
    if (!live || now - live.updated_ms > STALE_MS || !PHASES.hasOwnProperty(live.phase))
        return "watcher_off";
    return live.phase;
}

function phaseLabel(phase) {
    return PHASES[phase] || PHASES.watcher_off;
}

function span(ms) {
    var minutes = Math.round(ms / 60000);
    if (minutes < 60)
        return minutes + " min";
    var hours = Math.round(minutes / 60);
    return hours < 48 ? hours + " h" : Math.round(hours / 24) + " días";
}

function ago(ms, now) {
    return now - ms < 60000 ? "hace un momento" : "hace " + span(now - ms);
}

function until(ms, now) {
    return ms - now < 60000 ? "en menos de 1 min" : "en " + span(ms - now);
}

function outcomeNote(outcome) {
    if (!outcome || COMPLETE.indexOf(outcome) !== -1)
        return "";
    return OUTCOMES[outcome] || plain(outcome, 40);
}

function duration(minutes) {
    var total = Math.round(minutes);
    var rest = total % 60;
    return total < 60 ? total + " min" : Math.floor(total / 60) + " h " + (rest < 10 ? "0" : "") + rest + " min";
}

function decimal(value) {
    return value.toFixed(1).replace(".", ",");
}

// Rows of the connection block. `status` is GET /api/sync/status or null; it only fills
// what the watcher cannot say because it is off.
function connectionRows(live, status, now) {
    var phase = phaseOf(live, now);
    var fresh = phase !== "watcher_off";
    var stored = status && status.collection ? status.collection : {};
    var rows = [];

    var battery = live ? num(live.battery_pct) : null;
    var batteryAt = live ? num(live.battery_ms) : null;
    if (battery === null) {
        battery = num(stored.battery_pct);
        batteryAt = num(stored.battery_observed_at) === null ? null : stored.battery_observed_at * 1000;
    }
    rows.push({
        label: "Batería",
        value: battery === null ? "sin lectura" : Math.round(battery) + " %"
            + (batteryAt !== null && now - batteryAt > 600000 ? " (" + ago(batteryAt, now) + ")" : "")
    });

    var last = live ? num(live.last_sync_ms) : null;
    var note = live ? outcomeNote(live.last_sync_outcome) : "";
    var success = status ? num(status.last_success_at) : null;
    if (last === null && success !== null)
        last = success * 1000;
    var lastText = last === null ? "sin registro" : ago(last, now);
    rows.push({ label: "Última sincronización", value: note ? lastText + " · " + note : lastText });

    var next = fresh ? num(live.next_sync_ms) : null;
    rows.push({
        label: "Próxima",
        value: next !== null ? until(next, now) : fresh ? "sin programar" : "sin dato"
    });

    if (fresh && live.sync && num(live.sync.backlog_pages) !== null)
        rows.push({ label: "Pendiente", value: live.sync.backlog_pages + " páginas" });

    var bpm = fresh ? num(live.hr_bpm) : null;
    if (bpm !== null && num(live.hr_ms) !== null && now - live.hr_ms <= HR_FRESH_MS)
        rows.push({ label: "Pulso", value: Math.round(bpm) + " lpm" });

    return rows;
}

function deviceName(live, status) {
    return plain(live ? live.device_name : "", 40)
        || plain(status && status.collection ? status.collection.name : "", 40)
        || "Manilla";
}

// The newest day with data from GET /api/days, or null.
function dayBlock(listing, today) {
    var days = listing && Array.isArray(listing.days) ? listing.days : [];
    for (var i = days.length - 1; i >= 0; i--) {
        var day = days[i];
        if (!day || !day.has_data || !/^\d{4}-\d\d-\d\d$/.test(day.date))
            continue;
        var parts = day.date.split("-");
        var rows = [];
        var add = function (label, value, format) {
            rows.push({ label: label, value: num(value) === null ? "no disponible" : format(value) });
        };
        add("Preparación", day.readiness_score, function (v) { return String(Math.round(v)); });
        add("Esfuerzo", day.daily_strain, decimal);
        add("Sueño", day.sleep_duration_min, duration);
        add("Tiempo puesta", day.wear_minutes, duration);
        return {
            title: day.date === today ? "Hoy" : "Último día con datos: " + Number(parts[2]) + " " + MONTHS[parts[1] - 1],
            rows: rows
        };
    }
    return null;
}

function overdueNote(live, status, now, statusObservedMs) {
    // The watcher only knows the clock after its first refresh (or an older watcher never
    // publishes it): without a timestamp, fall back to the API's database answer.
    var source = phaseOf(live, now) !== "watcher_off" && typeof live.sync_overdue === "boolean"
        && num(live.last_complete_sync_ms) !== null ? live : status;
    // A complete timestamp stays meaningful after the watcher stops. Prefer the
    // API when available; otherwise age the retained timestamp just as the API does.
    if (!source && live) source = live;
    var hours = source ? num(source.hours_since_complete_sync) : null;
    var overdue = source && source.sync_overdue === true;
    if (source && source === live && num(live.last_complete_sync_ms) !== null) {
        hours = (now - live.last_complete_sync_ms) / 3600000;
        overdue = hours > SYNC_OVERDUE_HOURS;
    }
    if (source && source === status && hours !== null && num(statusObservedMs) !== null) {
        hours += Math.max(0, now - statusObservedMs) / 3600000;
        overdue = hours > SYNC_OVERDUE_HOURS;
    }
    if (!overdue || hours === null || hours < 0)
        return "";
    return "La pulsera lleva " + Math.floor(hours)
        + " h sin sincronizar del todo. Acércala al PC.";
}

function tooltip(live, status, now, statusObservedMs) {
    var phase = phaseOf(live, now);
    var lines = ["Pulso · " + deviceName(live, status), phaseLabel(phase)];
    connectionRows(live, status, now).forEach(function (row) {
        if (row.label === "Batería" || row.label === "Última sincronización" || row.label === "Pulso")
            lines.push(row.label + ": " + row.value);
    });
    var overdue = overdueNote(live, status, now, statusObservedMs);
    if (overdue) lines.push(overdue);
    return lines.join("\n");
}

if (typeof module !== "undefined")
    module.exports = { MAX_RESPONSE, bounded, parseBody, latestDay, gauges, recoveryLabel, hrChart, wristLabel, canBuzz, buzzNote,  overdueNote, plain, parseLive, phaseOf, phaseLabel, connectionRows, deviceName, dayBlock, tooltip, outcomeNote };

function latestDay(listing) {
    var days = listing && Array.isArray(listing.days) ? listing.days : [];
    return days.filter(function(d) {
        return d && d.has_data === true && /^\d{4}-\d\d-\d\d$/.test(d.date);
    }).sort(function(a, b) { return b.date.localeCompare(a.date); })[0] || null;
}

function gauges(summary) {
    return [
        ["Recuperación", "recovery_estimate", 100, " %", "#83c99a"],
        ["Esfuerzo /21", "day_strain_estimate", 21, "", "#eec372"],
        ["Sueño", "sleep_performance_estimate", 100, " %", "#93b6ee"]
    ].map(function(spec) {
        var metric = summary && summary.metrics ? summary.metrics[spec[1]] : null;
        var value = metric ? num(metric.value) : null;
        // API quality vocabulary: ok | low | insufficient | unsupported (no high/medium).
        if (value !== null && (value < 0 || value > spec[2] || (metric.quality !== "ok" && metric.quality !== "low"))) value = null;
        return { label: spec[0], value: value, fraction: value === null ? 0 : value / spec[2],
            text: value === null ? "sin dato" : (spec[2] === 21 ? decimal(value) : Math.round(value)) + spec[3],
            color: spec[4], quality: value === null ? "sin dato" : metric.quality === "ok" ? "est. buena" : "est. baja" };
    });
}

function recoveryLabel(summary, enabled) {
    return enabled === false || gauges(summary)[0].value === null ? "" : gauges(summary)[0].text;
}

// Explicit epoch window works across midnight and profile/system timezone differences.
// Keep gaps: a missing minute must never become an interpolated observation.
function hrChart(series, now) {
    var points = series && series.points;
    var result = [];
    if (!points || !Array.isArray(points.t) || !Array.isArray(points.bpm)) return result;
    var end = Math.floor(now / 1000), start = end - 21600;
    for (var i = 0; i < Math.min(points.t.length, points.bpm.length, 1500); i++) {
        var t = num(points.t[i]), bpm = num(points.bpm[i]);
        if (t === null || t < start || t > end) continue;
        result.push({ x: (t - start) / 21600, y: bpm !== null && bpm >= 20 && bpm <= 250 ? bpm : null });
    }
    return result;
}

function wristLabel(wrist, now) {
    var at = wrist ? num(wrist.event_at) : null;
    if (!wrist || ["on", "off"].indexOf(wrist.state) === -1 || at === null || at * 1000 > now)
        return "Muñeca: sin dato · según la última sincronización";
    return (wrist.state === "on" ? "En la muñeca" : "Quitada") + " · " + ago(at * 1000, now)
        + " · según la última sincronización";
}

function canBuzz(status, now, observedMs) {
    return !!(status && status.stale === false && num(status.updated_ms) !== null
        && now - status.updated_ms >= 0 && now - status.updated_ms <= STALE_MS
        && now - observedMs <= 30000 && ["visible", "live"].indexOf(status.phase) !== -1);
}

function buzzNote(body, status) {
    return status === 200 && body && body.ok === true ? "Vibración enviada."
        : status === 409 ? "Pulsera ocupada o sin configurar. Inténtalo después."
        : "No se pudo confirmar la vibración. Acerca la pulsera e inténtalo de nuevo.";
}

// Reports a request once: when it ends, at its deadline (status 0), or refused at its headers.
// Qt can buffer megabytes before the first body callback, so the length must be declared up
// front (the Pulso API always does); the received size is only a second check.
// Aborting inside onreadystatechange crashes Qt 6.12, so only the timer ever aborts.
function bounded(request, timeout, limit, done) {
    var closed = false;
    function settle(text, status) {
        closed = true;
        timeout.stop();
        timeout.destroy();
        done(text, status);
    }
    function abortWith(status) {
        closed = true;
        request.abort();
        settle(null, status);
    }
    timeout.expired = function() { if (!closed) abortWith(0); };
    request.onreadystatechange = function() {
        if (closed || request.readyState < 2) return;
        var status = request.status, declared = request.getResponseHeader("Content-Length");
        if ((status !== 0 && (!/^\d+$/.test(declared) || Number(declared) > limit))
                || (request.readyState > 2 && request.responseText.length > limit)) {
            closed = true;
            timeout.expired = function() { abortWith(status); };
            timeout.interval = 0;
            timeout.restart();
        } else if (request.readyState === 4) settle(request.responseText, status);
    };
}

function parseBody(text) {
    try {
        return JSON.parse(text);
    } catch (e) {
        return null;
    }
}
