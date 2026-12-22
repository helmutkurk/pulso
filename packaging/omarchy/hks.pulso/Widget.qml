// Bar button for Pulso. Reads the watcher's live.json and the local API; it never
// writes the live-wanted heartbeat and never talks to the strap itself.
import QtQuick
import Quickshell
import Quickshell.Io
import qs.Commons
import qs.Commons as Commons
import qs.Ui as Ui
import "Model.js" as Model

Ui.BarWidget {
    id: root
    moduleName: "hks.pulso"

    readonly property string api: "http://127.0.0.1:8765/api/"
    readonly property string stateDirectory: (Quickshell.env("XDG_STATE_HOME") || Quickshell.env("HOME") + "/.local/state") + "/pulso"

    property var live: null
    property var syncStatus: null
    property double syncStatusObservedMs: 0
    property var days: null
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

    function get(path, done) {
        var request = new XMLHttpRequest();
        request.onreadystatechange = function () {
            if (request.readyState !== XMLHttpRequest.DONE)
                return;
            var body = null;
            if (request.status === 200 && request.responseText.length < 262144) {
                try {
                    body = JSON.parse(request.responseText);
                } catch (e) {
                    body = null;
                }
            }
            done(body, request.status);
        };
        request.open("GET", api + path);
        request.send();
    }

    function refreshSyncStatus() {
        get("sync/status", function (body, status) {
            root.syncStatusObservedMs = Date.now();
            root.syncStatus = body;
            root.serverNote = body ? "" : status === 0
                ? "Pulso no está abierto: sin cifras del día."
                : "El servidor de Pulso no puede leer los datos (error " + status + ").";
        });
    }

    function refresh() {
        refreshSyncStatus();
        get("days", function (body) {
            root.days = body;
        });
    }

    function startSync() {
        var request = new XMLHttpRequest();
        request.onreadystatechange = function () {
            if (request.readyState !== XMLHttpRequest.DONE)
                return;
            root.syncNote = request.status === 202 ? "Sincronización pedida."
                : "No se pudo iniciar la sincronización (" + (request.status || "sin respuesta") + ").";
            root.refresh();
        };
        request.open("POST", api + "sync");
        request.setRequestHeader("Content-Type", "application/json");
        // Confirm blocks to the strap only if automatic collection, which already does, is on.
        request.send(JSON.stringify({ ack: syncStatus.collection.watch_running === true }));
    }

    function openApp() {
        Quickshell.execDetached(["sh", "-c", "PATH=\"$HOME/.local/bin:$PATH\" exec pulso open"]);
        close();
    }

    function open() {
        syncNote = "";
        now = Date.now();
        stateFile.reload();
        refresh();
        popupOpen = true;
    }

    function close() {
        popupOpen = false;
    }

    implicitWidth: button.implicitWidth
    implicitHeight: button.implicitHeight

    FileView {
        id: stateFile
        path: root.stateDirectory + "/live.json"
        printErrors: false
        onLoaded: root.live = Model.parseLive(text())
        onLoadFailed: root.live = null
    }

    Timer {
        interval: 5000
        running: true
        repeat: true
        onTriggered: {
            root.now = Date.now();
            stateFile.reload();
        }
    }

    Timer {
        interval: root.busy ? 5000 : 30000
        running: root.popupOpen || root.phase === "watcher_off"
            || !root.live || typeof root.live.sync_overdue !== "boolean"
        repeat: true
        onTriggered: root.popupOpen ? root.refresh() : root.refreshSyncStatus()
    }

    Component.onCompleted: refreshSyncStatus()

    Ui.BarIconButton {
        id: button
        anchors.fill: parent
        bar: root.bar
        text: Model.LOGO
        foreground: root.phase === "error" ? (root.bar ? root.bar.urgent : Commons.Color.urgent)
            : root.overdue !== "" ? root.warningColor
            : root.phase === "live" || root.phase === "syncing" || root.phase === "connecting" ? Commons.Color.accent
            : root.barColor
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
                model: root.dayBlock ? root.dayBlock.rows : []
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
