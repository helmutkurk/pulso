// Stored dashboard and passive watcher status through the local API only.
import QtQuick
import Quickshell
import qs.Commons
import qs.Commons as Commons
import qs.Ui as Ui
import "Model.js" as Model

Ui.BarWidget {
    id: root
    moduleName: "io.github.helmutkurk.pulso"

    readonly property string api: "http://127.0.0.1:8765/api/"
    property var live: null
    property var syncStatus: null
    property double syncStatusObservedMs: 0
    property var days: null
    property var summary: null
    property var hr: null
    property var wrist: null
    property double liveObservedMs: 0
    property bool buzzRunning: false
    property string buzzMessage: ""
    property bool buzzConfirm: false
    property int refreshId: 0
    readonly property var rings: Model.gauges(summary)
    readonly property var chartPoints: Model.hrChart(hr, now)
    readonly property bool reachable: Model.canBuzz(live, now, liveObservedMs)
    readonly property bool chartAvailable: chartPoints.some(function (p) {
        return p.y !== null;
    })
    property double now: Date.now()
    property bool popupOpen: false
    property string serverNote: ""
    property string syncNote: ""

    readonly property string overdue: Model.overdueNote(live, syncStatus, now, syncStatusObservedMs)
    readonly property color warningColor: "#eec372"
    readonly property string phase: Model.phaseOf(live, now)
    readonly property var dayBlock: Model.dayBlock(days, Qt.formatDate(new Date(now), "yyyy-MM-dd"))
    readonly property bool busy: phase === "syncing" || (syncStatus !== null && syncStatus.state === "running")
    readonly property color barColor: bar ? bar.barForeground : Commons.Color.foreground

    Component {
        id: deadline
        Timer {
            property var expired
            interval: 15000
            onTriggered: expired()
        }
    }

    function get(path, done) {
        var request = new XMLHttpRequest();
        var completed = false;
        var timeout;
        var finish = function (body, status) {
            if (completed)
                return;
            completed = true;
            timeout.stop();
            timeout.destroy();
            done(body, status);
        };
        timeout = deadline.createObject(root, {
            expired: function () {
                request.abort();
                finish(null, 0);
            }
        });
        request.onreadystatechange = function () {
            if (request.readyState !== XMLHttpRequest.DONE)
                return;
            var body = null;
            if (request.status === 200 && request.responseText.length < 2097152) {
                try {
                    body = JSON.parse(request.responseText);
                } catch (e) {
                    body = null;
                }
            }
            finish(body, request.status);
        };
        request.open("GET", api + path);
        timeout.start();
        request.send();
    }

    function refreshSyncStatus() {
        get("sync/status", function (body, status) {
            root.syncStatusObservedMs = Date.now();
            root.syncStatus = body;
            root.serverNote = body ? "" : status === 0 ? "Pulso no está abierto: sin cifras del día." : "El servidor de Pulso no puede leer los datos (error " + status + ").";
        });
    }

    function refresh() {
        refreshSyncStatus();
        get("live/status", function (body) {
            root.live = body;
            root.liveObservedMs = Date.now();
        });
        var generation = ++root.refreshId;
        get("days?latest=true", function (body) {
            if (generation !== root.refreshId)
                return;
            root.days = body;
            var latest = Model.latestDay(body);
            if (!latest) {
                root.summary = null;
                return;
            }
            get("days/" + latest.date, function (detail) {
                if (generation === root.refreshId)
                    root.summary = detail;
            });
            if (root.popupOpen) {
                // The HR API accepts explicit epoch bounds spanning midnight in one query.
                var end = Math.floor(Date.now() / 1000);
                get("days/" + body.to + "/hr?from=" + (end - 21600) + "&to=" + end + "&step=60", function (series) {
                    if (generation === root.refreshId)
                        root.hr = series;
                });
            }
        });
        if (root.popupOpen)
            get("devices", function (body) {
                var devices = body && Array.isArray(body.devices) ? body.devices : [];
                var name = root.syncStatus && root.syncStatus.collection ? root.syncStatus.collection.name : "";
                var matching = devices.filter(function (d) {
                    return d.name === name;
                });
                if (matching.length)
                    devices = matching;
                devices.sort(function (a, b) {
                    return b.last_seen - a.last_seen;
                });
                if (!devices.length || !/^device-[0-9]+$/.test(devices[0].id)) {
                    root.wrist = null;
                    return;
                }
                get("devices/" + devices[0].id + "/wrist", function (body) {
                    root.wrist = body;
                });
            });
    }

    function startSync() {
        var request = new XMLHttpRequest();
        request.onreadystatechange = function () {
            if (request.readyState !== XMLHttpRequest.DONE)
                return;
            root.syncNote = request.status === 202 ? "Sincronización pedida." : "No se pudo iniciar la sincronización (" + (request.status || "sin respuesta") + ").";
            root.refresh();
        };
        request.open("POST", api + "sync");
        request.setRequestHeader("Content-Type", "application/json");
        // Confirm blocks to the strap only if automatic collection, which already does, is on.
        request.send(JSON.stringify({
            ack: !!(syncStatus && syncStatus.collection && syncStatus.collection.watch_running === true)
        }));
    }

    function findStrap() {
        if (!reachable || busy || buzzRunning)
            return;
        buzzRunning = true;
        buzzConfirm = false;
        buzzMessage = "Enviando vibración…";
        var request = new XMLHttpRequest();
        request.onreadystatechange = function () {
            if (request.readyState !== XMLHttpRequest.DONE)
                return;
            var body = null;
            try {
                body = JSON.parse(request.responseText.slice(0, 4096));
            } catch (e) {}
            root.buzzMessage = Model.buzzNote(body, request.status);
            root.buzzRunning = false;
            root.refresh();
        };
        request.open("POST", api + "alarms/test");
        request.send();
    }

    function openApp() {
        Quickshell.execDetached(["sh", "-c", "PATH=\"$HOME/.local/bin:$PATH\" exec pulso open"]);
        close();
    }

    function open() {
        syncNote = "";
        buzzConfirm = false;
        now = Date.now();
        popupOpen = true;
        refresh();
    }

    function close() {
        popupOpen = false;
    }

    implicitWidth: button.implicitWidth
    implicitHeight: button.implicitHeight

    Timer {
        interval: 5000
        running: true
        repeat: true
        onTriggered: {
            root.now = Date.now();
        }
    }

    Timer {
        interval: root.busy ? 5000 : 30000
        running: true
        repeat: true
        onTriggered: root.refresh()
    }

    Component.onCompleted: refresh()

    Ui.BarIconButton {
        id: button
        anchors.fill: parent
        bar: root.bar
        text: Model.LOGO
        labelText: Model.recoveryLabel(root.summary, root.setting("showRecovery", true))
        foreground: root.phase === "error" ? (root.bar ? root.bar.urgent : Commons.Color.urgent) : root.overdue !== "" ? root.warningColor : root.phase === "live" || root.phase === "syncing" || root.phase === "connecting" ? Commons.Color.accent : root.barColor
        tooltipText: root.popupOpen ? "" : Model.tooltip(root.live, root.syncStatus, root.now, root.syncStatusObservedMs)
        onPressed: function (b) {
            if (b === Qt.MiddleButton)
                root.openApp();
            else if (root.popupOpen)
                root.close();
            else
                root.open();
        }
    }

    component Line: Text {
        textFormat: Text.PlainText
        width: parent ? parent.width : 0
        color: Commons.Color.popups.text
        font.family: Style.font.family
        font.pixelSize: Style.font.body
        wrapMode: Text.WordWrap
    }

    component Field: Item {
        property string label: ""
        property string value: ""
        width: parent ? parent.width : 0
        implicitHeight: Math.max(labelText.implicitHeight, valueText.implicitHeight)

        Line {
            id: labelText
            width: implicitWidth
            opacity: 0.65
            text: parent.label
        }

        Line {
            id: valueText
            anchors.right: parent.right
            width: parent.width - labelText.width - Style.space(12)
            horizontalAlignment: Text.AlignRight
            text: parent.value
        }
    }

    Ui.PopupCard {
        id: popup
        anchorItem: button
        owner: root
        bar: root.bar
        open: root.popupOpen
        contentWidth: popup.fittedContentWidth(Style.space(340))
        contentHeight: popup.fittedContentHeight(column.implicitHeight)

        Flickable {
            anchors.fill: parent
            contentHeight: column.implicitHeight
            contentWidth: width
            flickableDirection: Flickable.VerticalFlick
            clip: true
            boundsBehavior: Flickable.StopAtBounds

            Column {
                id: column
                width: parent.width
                spacing: Style.space(6)

                Line {
                    text: Model.deviceName(root.live, root.syncStatus)
                    font.pixelSize: Style.font.title
                    font.bold: true
                }

                Line {
                    text: root.summary ? "Estimaciones · " + root.summary.date : "Estimaciones · sin dato"
                    opacity: 0.7
                }

                Row {
                    width: parent.width
                    Repeater {
                        model: root.rings
                        Column {
                            id: gauge
                            required property var modelData
                            width: column.width / 3
                            spacing: Style.space(3)
                            Canvas {
                                id: ring
                                width: parent.width
                                height: Style.space(76)
                                property real fraction: gauge.modelData.fraction
                                property color ink: gauge.modelData.color
                                onFractionChanged: requestPaint()
                                onInkChanged: requestPaint()
                                onPaint: {
                                    var c = getContext("2d");
                                    c.reset();
                                    var r = Math.min(width, height) / 2 - 6;
                                    c.lineWidth = 5;
                                    c.strokeStyle = Commons.Color.popups.text;
                                    c.globalAlpha = 0.15;
                                    c.beginPath();
                                    c.arc(width / 2, height / 2, r, 0, Math.PI * 2);
                                    c.stroke();
                                    c.globalAlpha = 1;
                                    c.strokeStyle = ink;
                                    if (fraction > 0) {
                                        c.beginPath();
                                        c.arc(width / 2, height / 2, r, -Math.PI / 2, -Math.PI / 2 + fraction * Math.PI * 2);
                                        c.stroke();
                                    }
                                }
                                Line {
                                    anchors.centerIn: parent
                                    horizontalAlignment: Text.AlignHCenter
                                    text: gauge.modelData.text
                                }
                            }
                            Line {
                                text: gauge.modelData.label
                                horizontalAlignment: Text.AlignHCenter
                            }
                            Line {
                                text: "estimación · " + gauge.modelData.quality
                                font.pixelSize: Style.font.body * 0.8
                                horizontalAlignment: Text.AlignHCenter
                            }
                        }
                    }
                }
                Line {
                    text: "Estimaciones experimentales; no son diagnósticos. Esfuerzo: carga cardiovascular, puede infravalorar la fuerza. Método, fuentes, entradas y límites: Abrir Pulso → métrica."
                    opacity: 0.65
                    font.pixelSize: Style.font.body * 0.85
                }
                Line {
                    text: "Pulso guardado · últimas 6 h · lpm"
                }
                Canvas {
                    id: hrChart
                    width: parent.width
                    height: Style.space(85)
                    property var points: root.chartPoints
                    property color ink: Commons.Color.accent
                    onPointsChanged: requestPaint()
                    onInkChanged: requestPaint()
                    onPaint: {
                        var c = getContext("2d");
                        c.reset();
                        var valid = points.filter(function (p) {
                            return p.y !== null;
                        });
                        if (!valid.length)
                            return;
                        var lo = Math.floor(Math.min.apply(null, valid.map(function (p) {
                            return p.y;
                        })) / 10) * 10 - 5;
                        var hi = Math.ceil(Math.max.apply(null, valid.map(function (p) {
                            return p.y;
                        })) / 10) * 10 + 5;
                        c.fillStyle = Commons.Color.popups.text;
                        c.font = Math.round(Style.font.body * 0.8) + "px sans-serif";
                        c.fillText(String(hi), 0, 12);
                        c.fillText(String(lo), 0, height - 2);
                        c.strokeStyle = ink;
                        c.fillStyle = ink;
                        c.lineWidth = 1.5;
                        var previous = null;
                        points.forEach(function (p) {
                            if (p.y === null) {
                                previous = null;
                                return;
                            }
                            var x = 30 + p.x * (width - 32), y = 5 + (hi - p.y) / (hi - lo) * (height - 10);
                            c.beginPath();
                            c.arc(x, y, 1, 0, Math.PI * 2);
                            c.fill();
                            if (previous && p.x - previous.t < 90 / 21600) {
                                c.beginPath();
                                c.moveTo(previous.x, previous.y);
                                c.lineTo(x, y);
                                c.stroke();
                            }
                            previous = {
                                x: x,
                                y: y,
                                t: p.x
                            };
                        });
                    }
                    Line {
                        anchors.centerIn: parent
                        visible: !root.chartAvailable
                        text: "sin dato guardado en estas 6 h"
                        horizontalAlignment: Text.AlignHCenter
                    }
                }
                Field {
                    label: "hace 6 h"
                    value: "ahora"
                }
                Ui.Button {
                    text: root.buzzRunning ? "Buscando…" : "Buscar pulsera"
                    enabled: root.reachable && !root.busy && !root.buzzRunning
                    bordered: true
                    focusable: true
                    foreground: Commons.Color.popups.text
                    onClicked: root.buzzConfirm = true
                }
                Line {
                    visible: !root.reachable || root.busy
                    text: root.busy ? "Espera a que termine la sincronización." : "Sin alcance confirmado por Pulso. Acerca la pulsera al PC."
                }
                Line {
                    visible: root.buzzConfirm
                    text: "¿Hacer vibrar la pulsera una vez?"
                }
                Row {
                    visible: root.buzzConfirm
                    spacing: Style.space(8)
                    Ui.Button {
                        text: "Sí, vibrar"
                        enabled: root.reachable && !root.busy && !root.buzzRunning
                        onClicked: root.findStrap()
                    }
                    Ui.Button {
                        text: "Cancelar"
                        onClicked: root.buzzConfirm = false
                    }
                }
                Line {
                    visible: text !== ""
                    text: root.buzzMessage
                }
                Line {
                    text: Model.wristLabel(root.wrist, root.now)
                }

                Line {
                    text: Model.phaseLabel(root.phase)
                    color: root.phase === "error" ? Commons.Color.urgent : Commons.Color.popups.text
                }

                Line {
                    visible: text !== ""
                    opacity: 0.65
                    text: root.phase === "error" && root.live ? Model.plain(root.live.message, 160) : ""
                }

                Line {
                    visible: root.overdue !== ""
                    text: root.overdue
                    color: root.warningColor
                }

                Ui.PanelSeparator {
                    width: parent.width
                    foreground: Commons.Color.popups.text
                }

                Repeater {
                    model: Model.connectionRows(root.live, root.syncStatus, root.now)
                    Field {
                        required property var modelData
                        label: modelData.label
                        value: modelData.value
                    }
                }

                Ui.PanelSeparator {
                    width: parent.width
                    foreground: Commons.Color.popups.text
                    visible: root.dayBlock !== null || root.serverNote !== ""
                }

                Line {
                    visible: root.dayBlock !== null
                    text: root.dayBlock ? root.dayBlock.title : ""
                    font.bold: true
                }

                Repeater {
                    model: root.dayBlock ? root.dayBlock.rows.filter(function (r) {
                        return r.label === "Tiempo puesta" || r.label === "Sueño";
                    }) : []
                    Field {
                        required property var modelData
                        label: modelData.label
                        value: modelData.value
                    }
                }

                Line {
                    visible: text !== ""
                    opacity: 0.65
                    text: root.serverNote
                }

                Line {
                    visible: text !== ""
                    opacity: 0.65
                    text: root.syncNote
                }

                Row {
                    spacing: Style.space(8)
                    topPadding: Style.space(6)

                    Ui.Button {
                        text: "Abrir Pulso"
                        bordered: true
                        focusable: true
                        foreground: Commons.Color.popups.text
                        onClicked: root.openApp()
                    }

                    Ui.Button {
                        visible: root.syncStatus !== null && root.syncStatus.collection !== undefined && !root.busy
                        enabled: !root.buzzRunning
                        text: "Sincronizar ahora"
                        bordered: true
                        focusable: true
                        foreground: Commons.Color.popups.text
                        onClicked: root.startSync()
                    }
                }
            }
        }
    }
}
