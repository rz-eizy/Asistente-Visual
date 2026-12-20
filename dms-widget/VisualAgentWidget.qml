import QtQuick
import Quickshell
import Quickshell.Io
import qs.Common
import qs.Services
import qs.Widgets
import qs.DCommon.Widgets
import qs.Modules.Plugins

PluginComponent {
    id: root

    property string agentCommand: "dms-visual-agent"
    property string stateValue: "idle"
    property string stateText: ""
    property bool stateAlert: false
    property string stateError: ""
    property bool busyAction: false

    function iconForState() {
        if (stateValue === "active")
            return "visibility";
        if (stateValue === "processing")
            return "hourglass_top";
        if (stateValue === "response")
            return stateAlert ? "priority_high" : "check_circle";
        if (stateValue === "error")
            return "error";
        return "visibility_off";
    }

    function colorForState() {
        if (stateValue === "active")
            return Theme.primary;
        if (stateValue === "processing")
            return Theme.warning;
        if (stateValue === "response")
            return stateAlert ? Theme.warning : Theme.success;
        if (stateValue === "error")
            return Theme.error;
        return Theme.surfaceVariantText;
    }

    function labelForState() {
        if (stateValue === "response")
            return stateAlert ? "!" : (stateText || "OK");
        if (stateValue === "error")
            return "ERR";
        if (stateValue === "processing")
            return "...";
        if (stateValue === "active")
            return "ON";
        return "";
    }

    function applyState(obj) {
        if (!obj || !obj.state)
            return;
        stateValue = obj.state;
        stateText = obj.text || "";
        stateAlert = !!obj.alert;
        stateError = obj.error || "";
    }

    function runAgent(args) {
        if (busyAction)
            return;
        busyAction = true;
        actionProc.command = [agentCommand].concat(args);
        actionProc.running = true;
    }

    function refreshStatus() {
        if (statusProc.running)
            return;
        statusProc.running = true;
    }

    Timer {
        interval: root.stateValue === "idle" ? 2000 : 400
        running: true
        repeat: true
        onTriggered: root.refreshStatus()
    }

    Process {
        id: statusProc
        command: [root.agentCommand, "status"]
        stdout: SplitParser {
            onRead: line => {
                const text = (line || "").trim();
                if (!text)
                    return;
                try {
                    root.applyState(JSON.parse(text));
                } catch (e) {
                    // ignore malformed line; next poll will retry
                }
            }
        }
        onExited: () => {}
    }

    Process {
        id: actionProc
        stdout: SplitParser {
            onRead: line => {
                const text = (line || "").trim();
                if (!text)
                    return;
                try {
                    const obj = JSON.parse(text);
                    if (obj && obj.state)
                        root.applyState(obj);
                } catch (e) {
                    // command may print plain text; status poll will reconcile
                }
            }
        }
        onExited: () => {
            root.busyAction = false;
            root.refreshStatus();
        }
    }

    Component.onCompleted: refreshStatus()

    horizontalBarPill: Component {
        Row {
            spacing: Theme.spacingXS
            anchors.verticalCenter: parent.verticalCenter

            DIcon {
                name: root.iconForState()
                size: Theme.barIconSize(root.barThickness, undefined, root.barConfig?.maximizeWidgetIcons, root.barConfig?.iconScale)
                color: root.colorForState()
                anchors.verticalCenter: parent.verticalCenter
            }

            StyledText {
                visible: root.labelForState() !== ""
                text: root.labelForState()
                font.pixelSize: Theme.barTextSize(root.barThickness, root.barConfig?.fontScale, root.barConfig?.maximizeWidgetText)
                color: Theme.widgetTextColor
                anchors.verticalCenter: parent.verticalCenter
            }

            MouseArea {
                anchors.fill: parent
                cursorShape: Qt.PointingHandCursor
                onClicked: {
                    if (root.stateValue === "response" || root.stateValue === "error")
                        root.runAgent(["reset"]);
                    else if (root.stateValue === "idle")
                        root.runAgent(["toggle"]);
                }
            }
        }
    }

    verticalBarPill: Component {
        Column {
            spacing: Theme.hairline(root.dpr)
            anchors.horizontalCenter: parent.horizontalCenter

            DIcon {
                name: root.iconForState()
                size: Theme.barIconSize(root.barThickness, undefined, root.barConfig?.maximizeWidgetIcons, root.barConfig?.iconScale)
                color: root.colorForState()
                anchors.horizontalCenter: parent.horizontalCenter
            }

            StyledText {
                visible: root.labelForState() !== ""
                text: root.labelForState()
                font.pixelSize: Theme.barTextSize(root.barThickness, root.barConfig?.fontScale, root.barConfig?.maximizeWidgetText)
                color: Theme.widgetTextColor
                anchors.horizontalCenter: parent.horizontalCenter
            }

            MouseArea {
                anchors.fill: parent
                cursorShape: Qt.PointingHandCursor
                onClicked: {
                    if (root.stateValue === "response" || root.stateValue === "error")
                        root.runAgent(["reset"]);
                    else if (root.stateValue === "idle")
                        root.runAgent(["toggle"]);
                }
            }
        }
    }

    popoutContent: Component {
        PopoutComponent {
            headerText: "DMS Visual Agent"
            detailsText: root.stateValue
            showCloseButton: true

            Column {
                width: parent.width
                spacing: Theme.spacingM

                StyledText {
                    width: parent.width
                    wrapMode: Text.WordWrap
                    color: Theme.surfaceText
                    text: root.stateValue === "response"
                          ? (root.stateAlert ? "Respuesta larga: ver notificación" : ("Respuesta: " + (root.stateText || "")))
                          : root.stateValue === "error"
                            ? ("Error: " + (root.stateError || "desconocido"))
                            : root.stateValue === "processing"
                              ? "Procesando imagen/prompt..."
                              : root.stateValue === "active"
                                ? "Captura activa. Selecciona la región o cancela."
                                : "Listo. Clic para capturar."
                }

                DButton {
                    text: root.stateValue === "response" || root.stateValue === "error" ? "Reset" : "Capturar"
                    enabled: !root.busyAction && (root.stateValue === "idle" || root.stateValue === "response" || root.stateValue === "error")
                    onClicked: {
                        if (root.stateValue === "response" || root.stateValue === "error")
                            root.runAgent(["reset"]);
                        else
                            root.runAgent(["toggle"]);
                    }
                }
            }
        }
    }
}
