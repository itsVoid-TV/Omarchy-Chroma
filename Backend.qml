import QtQuick
import Quickshell.Io
import "Model.js" as Model

Item {
  id: root
  visible: false
  property var snapshot: ({})
  property bool busy: false
  property bool failed: false
  property string message: ""
  property string output: ""
  property string action: ""
  property bool timedOut: false
  property bool inspectPending: false
  readonly property string helper: decodeURIComponent(
    Qt.resolvedUrl("scripts/chroma-control").toString().replace(/^file:\/\//, ""))

  function request(name, confirmed) {
    if (["status", "inspect", "installer", "ai", "enable", "disable", "reload", "doctor", "legend", "uninstall"].indexOf(name) < 0) return;
    if (Model.needsConfirmation(name) && !confirmed) return;
    if (root.busy) {
      // Opening during the initial passive check must still load the palette.
      if (name === "inspect" && root.action === "status") root.inspectPending = true;
      return;
    }
    root.action = name;
    root.busy = true;
    root.timedOut = false;
    if (name !== "status") {
      root.failed = false;
      if (name === "installer") {
        root.message = "Opening the installer in your terminal…";
      } else if (name === "ai") {
        root.message = "Opening the AI Stylist in your terminal…";
      } else {
        root.message = "Working…";
      }
      root.output = "";
    }
    var argv = ["python3", root.helper, name];
    if (confirmed || name === "reload") argv.push("--confirm");
    runner.command = argv;
    watchdog.interval = 30000;
    watchdog.restart();
    runner.running = true;
  }

  // Panel-local state (dismissed hints, lesson progress) is saved through the
  // same fixed-argv helper. These actions never change the Bash integration, so
  // they run quietly in the background and refresh the passive status after.
  function dismissHint(key) {
    if (!key) return;
    runLocal(["python3", root.helper, "dismiss", "--key", key]);
  }

  function toggleLesson(lessonId) {
    if (!lessonId) return;
    runLocal(["python3", root.helper, "lesson", "--lesson", lessonId]);
  }

  function resetLessonProgress() {
    runLocal(["python3", root.helper, "progress"]);
  }

  function runLocal(argv) {
    localRunner.command = argv;
    localRunner.running = true;
  }

  function finish(code, text, errorText) {
    watchdog.stop();
    root.busy = false;
    if (root.timedOut) { root.inspectPending = false; return; }
    try {
      var reply = JSON.parse(text);
      if (!Model.validReply(reply)) throw new Error("Invalid helper response");
      if (reply.data) {
        // Cheap background checks must not discard the last palette inspection.
        if (["status", "installer", "ai"].indexOf(root.action) >= 0 && root.snapshot.palette) {
          reply.data.palette = root.snapshot.palette;
          reply.data.legend = root.snapshot.legend;
          reply.data.paletteError = root.snapshot.paletteError;
        }
        root.snapshot = reply.data;
      }
      if (root.action !== "status" || !reply.ok) {
        root.failed = !reply.ok || code !== 0;
        root.message = reply.message;
        root.output = String(reply.output || "").slice(0, 16000);
      }
    } catch (error) {
      root.failed = true;
      root.message = "Could not read the Chroma helper response. Check that Python 3 and Bash are installed.";
      root.output = String(errorText || text || error).slice(0, 16000);
    }
    if (root.inspectPending) {
      root.inspectPending = false;
      Qt.callLater(function() { root.request("inspect", false); });
    }
  }

  Process {
    id: runner
    stdout: StdioCollector { id: stdoutCollector; waitForEnd: true }
    stderr: StdioCollector { id: stderrCollector; waitForEnd: true }
    onExited: function(code) { root.finish(code, stdoutCollector.text, stderrCollector.text); }
  }

  Process {
    id: localRunner
    stdout: StdioCollector { id: localStdout; waitForEnd: true }
    stderr: StdioCollector { id: localStderr; waitForEnd: true }
    onExited: function(code) {
      if (code === 0) { root.request("status", false); return; }
      // A stale snapshot must not hide the failure; show it in the panel.
      try {
        var reply = JSON.parse(localStdout.text);
        root.message = reply && reply.message ? reply.message : "Could not save the panel state.";
      } catch (error) {
        root.message = "Could not save the panel state.";
      }
      root.failed = true;
    }
  }

  Timer {
    id: watchdog
    repeat: false
    onTriggered: {
      root.timedOut = true;
      runner.running = false;
      root.busy = false;
      root.failed = true;
      root.message = "The helper did not finish. Check the installation status before retrying.";
    }
  }
}
