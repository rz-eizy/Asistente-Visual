import QtQuick
import Quickshell
import Quickshell.Io
import qs.Common
import qs.Modules.Plugins

PluginComponent {
    id: root

    property string agentCommand: "dms-visual-agent"
    property string stateValue: "idle"
    property string stateText: ""
    property bool stateAlert: false
    property string stateError: ""
    property bool busyAction: false
    property bool actionStarted: false
    property string actionError: ""
    property string lastRawState: ""

    readonly property var validStates: ["idle", "active", "processing", "response", "error"]
    readonly property string statePath: (Quickshell.env("XDG_RUNTIME_DIR") || "/tmp")
                                           + "/dms-visual-agent/state.json"

    pillIcon: iconForState()
    pillText: labelForState()
    pillIconColor: colorForState()
    pillTextColor: colorForState()
    pillSpinning: stateValue === "processing"
    pillActive: stateValue !== "idle"
    pillClickAction: () => root.handlePillClick()

    function hasActionError() {
        return actionError !== "";
    }

    function iconForState() {
        if (hasActionError())
            return "error";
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
        if (hasActionError())
            return Theme.error;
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
        if (hasActionError())
            return "ERR";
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
        if (!obj || typeof obj !== "object")
            return false;
        if (typeof obj.state !== "string" || validStates.indexOf(obj.state) === -1)
            return false;
        stateValue = obj.state;
        stateText = typeof obj.text === "string" ? obj.text : "";
        stateAlert = obj.alert === true;
        stateError = typeof obj.error === "string" ? obj.error : "";
        if (stateValue === "error" && stateError !== "")
            console.warn("dmsVisualAgent: state error: " + stateError);
        return true;
    }

    function applyStateText(raw) {
        if (!raw || !raw.trim())
            return;
        if (raw === lastRawState)
            return;
        lastRawState = raw;
        try {
            const obj = JSON.parse(raw);
            if (!applyState(obj))
                console.warn("dmsVisualAgent: ignoring state with invalid schema");
        } catch (e) {
            console.warn("dmsVisualAgent: ignoring malformed state JSON");
        }
    }

    function applyMissingState() {
        lastRawState = "";
        stateValue = "idle";
        stateText = "";
        stateAlert = false;
        stateError = "";
    }

    function handlePillClick() {
        if (busyAction)
            return;
        if (hasActionError() || stateValue === "response" || stateValue === "error"
                || stateValue === "active")
            runAgent(["reset"]);
        else if (stateValue === "idle")
            runAgent(["toggle"]);
    }

    function runAgent(args) {
        if (busyAction)
            return;
        busyAction = true;
        actionStarted = false;
        actionError = "";
        actionProc.command = [agentCommand].concat(args);
        actionProc.running = true;
        actionStartTimer.restart();
    }

    function finishAction(exitCode, exitStatus, failureMessage) {
        actionStartTimer.stop();
        actionSettleTimer.stop();
        if (!busyAction)
            return;
        busyAction = false;
        actionStarted = false;
        const failed = failureMessage !== "" || exitCode !== 0 || exitStatus !== 0;
        if (failed) {
            if (failureMessage !== "")
                actionError = failureMessage;
            else if (actionError === "")
                actionError = agentCommand + " exited with code " + exitCode;
            console.warn("dmsVisualAgent: " + actionError);
        } else {
            actionError = "";
        }
        stateFile.reload();
    }

    FileView {
        id: stateFile
        path: root.statePath
        watchChanges: true
        printErrors: false

        onLoaded: root.applyStateText(text())
        onFileChanged: reload()
        onLoadFailed: error => {
            if (error === FileViewError.FileNotFound)
                root.applyMissingState();
        }
    }

    // FileView watch may not follow atomic temp-file renames; this cheap reload
    // is file I/O only (no subprocesses) and reconciles states written by CLI.
    Timer {
        interval: 500
        running: true
        repeat: true
        onTriggered: stateFile.reload()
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
                    // Non-JSON output: state file reload will reconcile.
                }
            }
        }
        stderr: SplitParser {
            onRead: line => {
                const text = (line || "").trim();
                if (text)
                    root.actionError = text;
            }
        }
        onStarted: {
            root.actionStarted = true;
            actionStartTimer.stop();
        }
        onRunningChanged: {
            if (!actionProc.running && root.busyAction) {
                if (!root.actionStarted)
                    root.finishAction(-1, 1, "could not start " + root.agentCommand);
                else
                    actionSettleTimer.restart();
            }
        }
        onExited: (exitCode, exitStatus) => {
            root.finishAction(exitCode, exitStatus, "");
        }
    }

    // Supported Process signals in this Quickshell version are started, exited and
    // runningChanged (there is no errorOccurred QML signal). These timers ensure
    // busyAction is released and failures are surfaced if a command cannot start
    // or an exit notification is missed.
    Timer {
        id: actionStartTimer
        interval: 1500
        repeat: false
        onTriggered: {
            if (root.busyAction && !root.actionStarted && !actionProc.running)
                root.finishAction(-1, 1, "could not start " + root.agentCommand);
        }
    }

    Timer {
        id: actionSettleTimer
        interval: 150
        repeat: false
        onTriggered: {
            if (root.busyAction)
                root.finishAction(-1, 1, root.agentCommand + " did not report exit status");
        }
    }

    Component.onCompleted: stateFile.reload()
}
