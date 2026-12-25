import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../Model.js" as Model
import "Lessons.js" as Lessons

FocusScope {
  id: root
  property var snapshot: ({})
  property bool busy: false
  property bool failed: false
  property string message: ""
  property string output: ""
  property color ink: "#eeeeee"
  property color surface: "#171717"
  property color accent: "#a970ff"
  property color accentHover: "#b88aff"
  property color accentPressed: "#8b55e6"
  property color success: "#4ade80"
  property color warning: "#fbbf24"
  property color error: "#f87171"
  property color border: withAlpha(root.ink, 0.12)
  property color focusRing: "#a970ff"
  property string fontFamily: "sans-serif"
  property int fontSize: 13
  property int spacingUnit: 8
  property string pendingAction: ""
  property bool showLegend: false
  property bool showLearn: false
  // BTW Hint system
  property var btwHint: null
  property bool showBtw: false
  // Optional translation object (qs.Commons Translations). Null in tests and
  // any host without the shell catalogs, in which case the English fallback
  // passed to t() is used.
  property var strings: null
  // Learn & library state. Lesson data comes from the bundled Lessons.js model.
  property string learnQuery: ""
  property string learnTag: ""
  property string activeLessonId: ""
  // Learn scroll state. learnListScrollY is -1 when the lesson was not opened
  // from a visible list (for example via a BTW hint); closing then brings the
  // library heading/first card into view instead of the dashboard.
  property real learnListScrollY: -1
  property real pendingRestoreY: 0
  // Programmatic scroll intent across layout passes: "lesson" reveals the
  // open lesson detail, "restore" restores the list scroll position, and
  // "learn" brings the library into view. Cleared when the lesson closes or,
  // for list/learn targets, once the layout has settled.
  property string scrollIntent: ""
  property int scrollIntentGen: 0
  readonly property var paletteInfo: snapshot.palette || ({})
  readonly property var dismissedHints: (root.snapshot && root.snapshot.dismissedHints) || []
  readonly property var completedLessons: (root.snapshot && root.snapshot.completedLessons) || []
  readonly property var visibleLessons: Lessons.filter(root.learnQuery, root.learnTag)
  readonly property var lessonTags: Lessons.tagList()
  readonly property var activeLesson: Lessons.byId(root.activeLessonId)
  signal requested(string action, bool confirmed)
  signal hintDismissed(string key)
  signal lessonToggled(string lessonId)
  signal progressReset()
  signal closeRequested()

  // Translation lookup with a plain English fallback so the panel, the
  // headless QML tests and any host without a catalog all render real text.
  function t(key, fallback) {
    if (root.strings && typeof root.strings.t === "function")
      return root.strings.t(key, fallback);
    return fallback;
  }

  // Replace %1, %2, ... without depending on QML string formatting.
  function fill(template, values) {
    var out = String(template);
    for (var i = 0; i < values.length; i++)
      out = out.split("%" + (i + 1)).join(String(values[i]));
    return out;
  }

  function isLessonComplete(lessonId) {
    return Lessons.isComplete(lessonId, root.completedLessons);
  }

  function openLesson(lessonId, fromList) {
    if (!Lessons.byId(lessonId)) return;
    if (root.activeLessonId === "") {
      if (fromList === undefined)
        fromList = root.showLearn && root.activeLesson === null;
      var flick = scroll.contentItem;
      root.learnListScrollY = (fromList && flick) ? flick.contentY : -1;
    }
    root.activeLessonId = lessonId;
    root.scrollIntent = "lesson";
    root.scheduleScroll();
  }

  // The detail view lives above the list inside one long ScrollView. New
  // geometry is only final after the ColumnLayout has been polished, so the
  // scroll is re-applied whenever content height/y changes (the generation
  // guard drops stale callLater passes). Keeping the "lesson" intent active
  // while the detail is open also compensates for a hint card above it being
  // added or removed after a snapshot refresh.
  function scheduleScroll() {
    if (root.scrollIntent === "") return;
    var gen = ++root.scrollIntentGen;
    Qt.callLater(function() {
      if (gen !== root.scrollIntentGen) return;
      var intent = root.scrollIntent;
      if (intent === "") return;
      var flick = scroll.contentItem;
      if (!flick) return;
      var content = flick.contentItem || flick;
      var maxY = Math.max(0, flick.contentHeight - flick.height);
      var targetY = 0;
      if (intent === "lesson") {
        if (!root.activeLesson) return;
        var top = lessonDetail.mapToItem(content, 0, 0).y;
        targetY = Math.min(Math.max(0, top - 12), maxY);
      } else if (intent === "restore") {
        targetY = Math.min(Math.max(0, root.pendingRestoreY), maxY);
      } else if (intent === "learn") {
        if (!root.showLearn || root.activeLesson) return;
        var learnTop = learnSection.mapToItem(content, 0, 0).y;
        targetY = Math.min(Math.max(0, learnTop - 12), maxY);
      } else {
        return;
      }
      flick.contentY = targetY;
      if (intent !== "lesson") scrollSettle.restart();
    });
  }

  function handleContentLayoutChanged() {
    if (root.scrollIntent !== "") root.scheduleScroll();
  }

  function closeLesson() {
    var restoreY = root.learnListScrollY;
    root.activeLessonId = "";
    root.learnListScrollY = -1;
    root.scrollIntent = restoreY >= 0 ? "restore" : "learn";
    root.pendingRestoreY = Math.max(0, restoreY);
    root.scheduleScroll();
  }

  function closeLearn() {
    root.activeLessonId = "";
    root.learnListScrollY = -1;
    root.scrollIntent = "";
    root.scrollIntentGen++;
    root.showLearn = false;
  }

  function toggleLesson(lessonId) {
    root.lessonToggled(lessonId);
  }

  function withAlpha(colorValue, opacity) {
    var value = Qt.darker(colorValue, 1.0);
    return Qt.rgba(value.r, value.g, value.b, opacity);
  }

  onSnapshotChanged: {
    root.maybeShowBtwHint();
  }

  onActiveLessonIdChanged: {
    if (root.activeLesson === null && root.scrollIntent === "lesson") {
      root.scrollIntent = "";
      root.scrollIntentGen++;
    }
  }

  function maybeShowBtwHint() {
    if (root.showBtw || root.busy) return;
    var hints = [];
    var s = root.snapshot;
    if (!s) return;

    // Hint: Theme integration disabled but theme exists
    if (s.palette && s.palette.source !== "omarchy" && s.configPath) {
      hints.push({
        title: root.t("hint.themeOff.title", "Theme integration is off"),
        body: root.fill(root.t("hint.themeOff.body",
          "Your Omarchy theme (%1) isn't being used for highlighting. Enable it in config.bash."),
          [(s.palette.name || "current")]),
        lesson: "L02",
        action: "learn",
        key: "theme-integration-off"
      });
    }

    // Hint: Low contrast detected, measured against the configured minimum
    if (s.palette && s.palette.worst && s.palette.worst !== "unknown") {
      var worst = parseFloat(s.palette.worst);
      var target = parseFloat(s.palette.minimum || 5.5);
      if (!isNaN(worst) && !isNaN(target) && worst < target) {
        hints.push({
          title: root.t("hint.lowContrast.title", "Low contrast detected"),
          body: root.fill(root.t("hint.lowContrast.body",
            "Worst contrast is %1:1 (target %2:1). Chroma can auto-lift colors, or you can set custom styles."),
            [Number(worst).toFixed(3), Number(target).toFixed(1)]),
          lesson: "L02",
          action: "learn",
          key: "low-contrast"
        });
      }
    }

    // Hint: widget active but the Bash integration is not installed
    if (s.installed !== true) {
      hints.push({
        title: root.t("hint.notInstalled.title", "Bash integration not installed"),
        body: root.t("hint.notInstalled.body",
          "The widget is active but semantic highlighting won't work until you run Set up in terminal."),
        lesson: "L01",
        action: "setup",
        key: "bash-not-installed"
      });
    }

    // Hint: Update available
    if (s.updateAvailable === true) {
      hints.push({
        title: root.t("hint.update.title", "Bash update available"),
        body: root.t("hint.update.body",
          "Plugin updated but Bash code is outdated. Run Set up in terminal to get the latest highlighting rules."),
        lesson: "L01",
        action: "setup",
        key: "bash-update-available"
      });
    }

    // Hint: ble.sh missing
    if (s.blePath === "" || s.blePath === undefined) {
      hints.push({
        title: root.t("hint.blesh.title", "ble.sh not found"),
        body: root.t("hint.blesh.body",
          "The line editor dependency is missing. Set up in terminal downloads a pinned, verified build automatically."),
        lesson: "L01",
        action: "setup",
        key: "blesh-missing"
      });
    }

    // Hint: Malformed .bashrc
    if (s.malformed === true) {
      hints.push({
        title: root.t("hint.malformed.title", "Malformed .bashrc loader"),
        body: root.t("hint.malformed.body",
          "The Chroma block in .bashrc is corrupted. Run Set up in terminal to repair it safely."),
        lesson: "L01",
        action: "setup",
        key: "bashrc-malformed"
      });
    }

    // Hint: Disabled but installed
    if (s.paused === true && s.installed === true) {
      hints.push({
        title: root.t("hint.paused.title", "Chroma is paused"),
        body: root.t("hint.paused.body",
          "Highlighting is disabled for new terminals. Click Enable to turn it back on."),
        lesson: "L01",
        action: "enable",
        key: "chroma-paused"
      });
    }

    if (hints.length === 0) return;

    // A dismissed hint stays dismissed across sessions. Read the persisted
    // keys from the new snapshot directly: the derived `dismissedHints`
    // binding may not have re-evaluated yet when this handler runs.
    var dismissed = (s.dismissedHints && s.dismissedHints.length) ? s.dismissedHints : [];
    var pending = [];
    for (var h = 0; h < hints.length; h++) {
      if (dismissed.indexOf(hints[h].key) < 0) pending.push(hints[h]);
    }
    if (pending.length === 0) return;

    // Pick one hint (could add randomization or priority later)
    var hint = pending[0];
    root.btwHint = hint;
    root.showBtw = true;
  }

  onDismissedHintsChanged: root.maybeShowBtwHint()

  function dismissBtwHint() {
    if (root.btwHint && root.btwHint.key) root.hintDismissed(root.btwHint.key);
    root.showBtw = false;
    root.btwHint = null;
  }

  function doBtwAction() {
    if (!root.btwHint) return;
    var action = root.btwHint.action;
    var lessonId = root.btwHint.lesson;
    root.dismissBtwHint();
    if (action === "setup") root.beginSetup();
    else if (action === "learn") {
      root.showLearn = true;
      root.showLegend = false;
      if (lessonId) root.openLesson(lessonId, false);
    }
    else root.choose(action);
  }

  function beginSetup() {
    if (root.busy || root.pendingAction) return;
    root.requested("installer", false);
  }

  function choose(action) {
    if (root.busy) return;
    if (action === "setup") { root.beginSetup(); return; }
    if (Model.needsConfirmation(action)) {
      root.pendingAction = action;
      Qt.callLater(function() { cancelButton.forceActiveFocus(); });
    } else {
      if (action === "legend") root.showLegend = true;
      else if (action === "learn") root.showLearn = true;
      root.requested(action, false);
    }
  }

  function confirmPending() {
    if (!root.pendingAction || root.busy) return;
    var action = root.pendingAction;
    root.pendingAction = "";
    root.requested(action, true);
  }

  Keys.priority: Keys.BeforeItem
  Keys.onEscapePressed: function(event) {
    if (root.pendingAction) {
      root.pendingAction = "";
      root.forceActiveFocus();
    }
    else if (root.showLegend) root.showLegend = false;
    else if (root.activeLessonId !== "") root.closeLesson();
    else if (root.showLearn) root.closeLearn();
    else if (root.showBtw) root.dismissBtwHint();
    else root.closeRequested();
    event.accepted = true;
  }

  // Focus management for keyboard navigation
  property bool panelFocused: false
  onPanelFocusedChanged: {
    if (root.panelFocused && !root.busy) {
      // The action buttons live under GridLayout > Repeater, so search the
      // whole subtree rather than only the column's direct children.
      var firstAction = root.findActionButton(root);
      if (firstAction) firstAction.forceActiveFocus();
    }
  }

  function findActionButton(item) {
    if (!item) return null;
    var kids = item.children || [];
    for (var i = 0; i < kids.length; i++) {
      var child = kids[i];
      if (!child) continue;
      if (child.objectName && child.objectName.indexOf("action-") === 0
          && child.enabled !== false && child.visible !== false && child.width > 0)
        return child;
      var nested = root.findActionButton(child);
      if (nested) return nested;
    }
    return null;
  }

  Timer {
    id: scrollSettle
    interval: 120
    repeat: false
    onTriggered: {
      if (root.scrollIntent !== "" && root.scrollIntent !== "lesson") {
        root.scrollIntent = "";
        root.scrollIntentGen++;
      }
    }
  }

  ScrollView {
    id: scroll
    objectName: "scroll"
    anchors.fill: parent
    clip: true
    contentWidth: availableWidth
    ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
    ScrollBar.vertical.policy: ScrollBar.AsNeeded

    ColumnLayout {
      id: contentColumn
      width: scroll.availableWidth
      spacing: 16
      Layout.leftMargin: 16
      Layout.rightMargin: 16
      Layout.topMargin: 16
      Layout.bottomMargin: 16
      onHeightChanged: root.handleContentLayoutChanged()

      // Header
      RowLayout {
        Layout.fillWidth: true
        spacing: 12
        BrandMark {
          Layout.preferredWidth: 34
          Layout.preferredHeight: 34
          foreground: root.ink
          surface: root.surface
          violet: root.accent
        }
        ColumnLayout {
          Layout.fillWidth: true
          spacing: 2
          Text {
            Layout.fillWidth: true
            text: "Chroma Studio"
            textFormat: Text.PlainText
            color: root.ink
            font.family: root.fontFamily
            font.pixelSize: root.fontSize + 8
            font.weight: Font.DemiBold
          }
          Text {
            Layout.fillWidth: true
            text: "Terminal colors, themes and AI Stylist for Omarchy."
            textFormat: Text.PlainText
            color: Qt.rgba(root.ink.r, root.ink.g, root.ink.b, 0.65)
            font.family: root.fontFamily
            font.pixelSize: root.fontSize
            wrapMode: Text.WordWrap
          }
        }
      }

      // Setup notice
      Text {
        Layout.fillWidth: true
        visible: root.snapshot.installed !== true || root.snapshot.updateAvailable === true
        text: "Setup runs in your terminal with the Chroma text animation. Review and confirm there; opening this panel never installs anything."
        textFormat: Text.PlainText
        color: Qt.rgba(root.ink.r, root.ink.g, root.ink.b, 0.55)
        font { family: root.fontFamily; pixelSize: root.fontSize - 1 }
        wrapMode: Text.WordWrap
      }

      // Status and the actual semantic palette
      Rectangle {
        Layout.fillWidth: true
        implicitHeight: statusColumn.implicitHeight + 28
        radius: 10
        color: Qt.rgba(root.ink.r, root.ink.g, root.ink.b, 0.045)
        border { color: root.border; width: 1 }
        ColumnLayout {
          id: statusColumn
          anchors { left: parent.left; right: parent.right; top: parent.top; margins: 14 }
          spacing: 12
          RowLayout {
            Layout.fillWidth: true
            Rectangle {
              Layout.preferredWidth: 8
              Layout.preferredHeight: 8
              Layout.alignment: Qt.AlignVCenter
              radius: 4
              color: root.snapshot.enabled ? root.success : (root.snapshot.paused ? root.warning : root.error)
              visible: root.snapshot.installed === true
            }
            Text {
              Layout.fillWidth: true
              text: Model.statusLabel(root.snapshot)
              textFormat: Text.PlainText
              color: root.ink
              font { family: root.fontFamily; pixelSize: root.fontSize + 2; weight: Font.DemiBold }
              wrapMode: Text.WordWrap
            }
          }
          RowLayout {
            objectName: "palette-strip"
            Layout.fillWidth: true
            Layout.preferredHeight: 6
            spacing: 3
            visible: (root.snapshot.legend || []).length > 0
            Repeater {
              model: root.snapshot.legend || []
              Rectangle {
                required property var modelData
                Layout.fillWidth: true
                Layout.preferredHeight: 6
                radius: 3
                color: modelData.color || root.accent
              }
            }
          }
          RowLayout {
            Layout.fillWidth: true
            spacing: 20
            ColumnLayout {
              Layout.fillWidth: true
              spacing: 2
              Text {
                text: "Theme"
                color: Qt.rgba(root.ink.r, root.ink.g, root.ink.b, 0.55)
                font { family: root.fontFamily; pixelSize: root.fontSize - 1 }
              }
              Text {
                Layout.fillWidth: true
                text: (root.paletteInfo.name || "Not inspected")
                      + (root.paletteInfo.mode && root.paletteInfo.mode !== "unknown" ? " · " + root.paletteInfo.mode : "")
                color: root.ink
                font { family: root.fontFamily; pixelSize: root.fontSize; weight: Font.Medium }
                wrapMode: Text.WordWrap
              }
            }
            ColumnLayout {
              Layout.fillWidth: true
              spacing: 2
              Text {
                text: "Weakest contrast"
                color: Qt.rgba(root.ink.r, root.ink.g, root.ink.b, 0.55)
                font { family: root.fontFamily; pixelSize: root.fontSize - 1 }
              }
              Text {
                text: (root.paletteInfo.worst && root.paletteInfo.worst !== "unknown" ? root.paletteInfo.worst + ":1" : "—")
                      + "  /  " + (root.paletteInfo.minimum || "5.5") + ":1 target"
                color: root.ink
                font { family: root.fontFamily; pixelSize: root.fontSize; weight: Font.Medium }
              }
            }
          }
          Text {
            Layout.fillWidth: true
            text: "Theme-managed foregrounds only; custom styles are excluded."
            textFormat: Text.PlainText
            color: Qt.rgba(root.ink.r, root.ink.g, root.ink.b, 0.55)
            font { family: root.fontFamily; pixelSize: root.fontSize - 1 }
            wrapMode: Text.WordWrap
          }
          Text {
            Layout.fillWidth: true
            text: "Plugin " + (root.snapshot.pluginVersion || "—") + "  ·  Bash " + (root.snapshot.installedVersion || "not installed")
                  + (root.snapshot.updateAvailable ? "  ·  Update available" : "")
            textFormat: Text.PlainText
            color: Qt.rgba(root.ink.r, root.ink.g, root.ink.b, 0.55)
            font { family: root.fontFamily; pixelSize: root.fontSize - 1 }
            wrapMode: Text.WordWrap
          }
        }
      }

      // Palette/Config warnings
      Text {
        Layout.fillWidth: true
        visible: String(root.snapshot.paletteError || root.paletteInfo.warnings || "").length > 0
        text: String(root.snapshot.paletteError || root.paletteInfo.warnings || "")
        textFormat: Text.PlainText
        color: root.warning
        font { family: root.fontFamily; pixelSize: root.fontSize - 1 }
        wrapMode: Text.WrapAnywhere
      }

      // Contextual next step
      Rectangle {
        Layout.fillWidth: true
        visible: root.showBtw && root.btwHint
        implicitHeight: btwColumn.implicitHeight + 24
        radius: 8
        color: Qt.rgba(root.accent.r, root.accent.g, root.accent.b, 0.07)
        border { color: root.border; width: 1 }
        ColumnLayout {
          id: btwColumn
          anchors { left: parent.left; right: parent.right; top: parent.top; margins: 12 }
          spacing: 8
          RowLayout {
            Layout.fillWidth: true
            Text {
              Layout.fillWidth: true
              text: root.btwHint ? root.btwHint.title : ""
              textFormat: Text.PlainText
              color: root.ink
              font { family: root.fontFamily; pixelSize: root.fontSize; weight: Font.DemiBold }
              wrapMode: Text.WordWrap
            }
            ActionButton {
              objectName: "hint-dismiss"
              text: root.t("hint.dismiss", "Dismiss")
              Layout.preferredHeight: 32
              font { family: root.fontFamily; pixelSize: root.fontSize - 1 }
              ink: root.ink; surface: root.surface; accent: root.accent
              onClicked: root.dismissBtwHint()
              Accessible.name: "Dismiss hint"
            }
          }
          Text {
            Layout.fillWidth: true
            text: root.btwHint ? root.btwHint.body : ""
            textFormat: Text.PlainText
            color: Qt.rgba(root.ink.r, root.ink.g, root.ink.b, 0.75)
            font { family: root.fontFamily; pixelSize: root.fontSize - 1 }
            wrapMode: Text.WordWrap
          }
          ActionButton {
            objectName: "hint-action"
            Layout.alignment: Qt.AlignLeft
            Layout.preferredHeight: 32
            text: root.btwHint
                  ? (root.btwHint.action === "learn"
                      ? root.fill(root.t("hint.openLesson", "Open lesson %1"), [root.btwHint.lesson])
                      : (root.btwHint.action === "enable"
                          ? root.t("hint.enableChroma", "Enable Chroma")
                          : root.t("hint.openSetup", "Open setup")))
                  : ""
            font { family: root.fontFamily; pixelSize: root.fontSize - 1 }
            ink: root.ink; surface: root.surface; accent: root.accent
            onClicked: root.doBtwAction()
          }
        }
      }

      // Actions: one visual primary, quiet secondary controls
      ColumnLayout {
        Layout.fillWidth: true
        spacing: 8
        Text {
          text: root.t("panel.actions", "Actions")
          color: root.ink
          font { family: root.fontFamily; pixelSize: root.fontSize; weight: Font.DemiBold }
        }
        GridLayout {
          Layout.fillWidth: true
          columns: root.width >= 420 ? 2 : 1
          rowSpacing: 8
          columnSpacing: 8
          Repeater {
            model: [
              {action: "setup", key: "panel.setup", en: "Set up in terminal"},
              {action: "toggle", key: "", en: ""},
              {action: "reload", key: "panel.reload", en: "Reload theme"},
              {action: "doctor", key: "panel.doctor", en: "Run diagnostics"},
              {action: "legend", key: "panel.legend", en: "Color legend"},
              {action: "inspect", key: "panel.inspect", en: "Refresh status"},
              {action: "ai", key: "panel.ai", en: "Open AI Stylist"},
              {action: "learn", key: "panel.learn", en: "Learn & library"}
            ]
            ActionButton {
              required property var modelData
              objectName: "action-" + (modelData.action === "toggle" ? (root.snapshot.paused ? "enable" : "disable") : modelData.action)
              Layout.fillWidth: true
              Layout.preferredWidth: 1
              Layout.minimumHeight: 40
              text: modelData.action === "toggle"
                    ? (root.snapshot.paused
                        ? root.t("panel.enable", "Enable highlighting")
                        : root.t("panel.disable", "Pause highlighting"))
                    : root.t(modelData.key, modelData.en)
              ink: root.ink
              surface: root.surface
              accent: root.accent
              accentHover: root.accentHover
              accentPressed: root.accentPressed
              emphasized: (modelData.action === "setup" && (root.snapshot.installed !== true || root.snapshot.updateAvailable === true || root.snapshot.state === "needs-attention"))
                          || (modelData.action === "toggle" && root.snapshot.installed === true && root.snapshot.paused === true && root.snapshot.updateAvailable !== true && root.snapshot.state !== "needs-attention")
                          || (modelData.action === "ai" && root.snapshot.installed === true && root.snapshot.paused !== true && root.snapshot.updateAvailable !== true && root.snapshot.state !== "needs-attention")
              font { family: root.fontFamily; pixelSize: root.fontSize }
              enabled: !root.busy && !root.pendingAction && (root.snapshot.installed || ["setup", "legend", "inspect", "ai", "learn"].indexOf(modelData.action) >= 0)
              onClicked: {
                if (modelData.action === "setup") root.beginSetup();
                else if (modelData.action === "toggle") root.choose(root.snapshot.paused ? "enable" : "disable");
                else root.choose(modelData.action);
              }
            }
          }
        }
      }

      // Confirmation Dialog
      Rectangle {
        Layout.fillWidth: true
        visible: root.pendingAction.length > 0
        implicitHeight: confirmColumn.implicitHeight + 28
        radius: 8
        color: root.surface
        border { color: root.ink; width: 1 }
        ColumnLayout {
          id: confirmColumn
          anchors { left: parent.left; right: parent.right; top: parent.top; margins: 16 }
          spacing: 16
          Text {
            Layout.fillWidth: true
            text: Model.confirmation(root.pendingAction, root.snapshot)
            textFormat: Text.PlainText
            color: root.ink
            font { family: root.fontFamily; pixelSize: root.fontSize }
            wrapMode: Text.Wrap
          }
          RowLayout {
            Layout.fillWidth: true
            spacing: 10
            ActionButton {
              id: cancelButton
              objectName: "cancel"
              Layout.fillWidth: true
              text: "Cancel"
              ink: root.ink; surface: root.surface; accent: root.accent
              font { family: root.fontFamily; pixelSize: root.fontSize }
              onClicked: root.pendingAction = ""
              Accessible.name: "Cancel " + root.pendingAction
            }
            ActionButton {
              objectName: "confirm"
              Layout.fillWidth: true
              text: "Confirm"
              ink: root.ink; surface: root.surface; accent: root.accent
              accentHover: root.accentHover
              accentPressed: root.accentPressed
              font { family: root.fontFamily; pixelSize: root.fontSize }
              enabled: !root.busy
              emphasized: true
              onClicked: root.confirmPending()
              Accessible.name: "Confirm " + root.pendingAction
            }
          }
        }
      }

      // Message/Output Area
      ColumnLayout {
        Layout.fillWidth: true
        spacing: 8
        visible: root.message.length > 0 || root.output.length > 0
        Text {
          Layout.fillWidth: true
          visible: root.message.length > 0
          text: (root.failed ? "Error: " : "") + root.message
          textFormat: Text.PlainText
          color: root.failed ? root.error : root.accent
          font { family: root.fontFamily; pixelSize: root.fontSize; bold: root.failed }
          wrapMode: Text.WrapAnywhere
        }
        TextArea {
          Layout.fillWidth: true
          visible: root.output.length > 0
          text: root.output
          textFormat: TextEdit.PlainText
          readOnly: true
          selectByMouse: true
          color: root.ink
          font { family: "monospace"; pixelSize: root.fontSize - 1 }
          wrapMode: TextEdit.WrapAnywhere
          background: Rectangle {
            color: Qt.rgba(root.ink.r, root.ink.g, root.ink.b, 0.05)
            radius: 6
            border { color: root.border; width: 1 }
          }
          padding: 10
          Layout.maximumHeight: 300
          Accessible.name: "Command output"
        }
      }

      // Color Legend
      ColumnLayout {
        Layout.fillWidth: true
        visible: root.showLegend
        spacing: 10
        RowLayout {
          Layout.fillWidth: true
          Text {
            Layout.fillWidth: true
            text: "Color legend"
            textFormat: Text.PlainText
            color: root.ink
            font { family: root.fontFamily; pixelSize: root.fontSize; bold: true }
            wrapMode: Text.WordWrap
          }
          ActionButton {
            text: "× Close"
            Layout.preferredHeight: 32
            Layout.minimumWidth: 80
            font { family: root.fontFamily; pixelSize: root.fontSize - 1 }
            ink: root.ink; surface: root.surface; accent: root.accent
            onClicked: root.showLegend = false
            Accessible.name: "Close legend"
          }
        }
        Repeater {
          model: root.snapshot.legend || []
          Rectangle {
            required property var modelData
            Layout.fillWidth: true
            implicitHeight: legendColumn.implicitHeight + 16
            radius: 6
            color: /^#[0-9a-fA-F]{6}$/.test(root.paletteInfo.background || "") ? root.paletteInfo.background : root.surface
            border { color: root.border; width: 1 }
            ColumnLayout {
              id: legendColumn
              anchors { left: parent.left; right: parent.right; top: parent.top; margins: 12 }
              spacing: 4
              RowLayout {
                Layout.fillWidth: true
                Text {
                  Layout.fillWidth: true
                  text: String(modelData.category || "other").toUpperCase() + "  ·  " + String(modelData.example || "")
                  textFormat: Text.PlainText
                  color: modelData.color || root.ink
                  font { family: "monospace"; pixelSize: root.fontSize; bold: true; underline: String(modelData.style || "").indexOf("underline") >= 0 }
                  wrapMode: Text.WordWrap
                }
                Text {
                  text: (modelData.ratio && modelData.ratio !== "unknown") ? modelData.ratio + ":1" : "—"
                  textFormat: Text.PlainText
                  color: root.withAlpha(modelData.color || root.ink, 0.7)
                  font { family: root.fontFamily; pixelSize: root.fontSize - 1; bold: true }
                }
              }
              Text {
                Layout.fillWidth: true
                text: (modelData.style || "plain") + (modelData.ratio && modelData.ratio !== "unknown" ? " · " + modelData.ratio + ":1" : " · custom/indexed style")
                textFormat: Text.PlainText
                color: root.withAlpha(modelData.color || root.ink, 0.65)
                font { family: root.fontFamily; pixelSize: root.fontSize - 1 }
                wrapMode: Text.WrapAnywhere
              }
            }
          }
        }
        // Empty state
        Text {
          Layout.fillWidth: true
          visible: !root.snapshot.legend || root.snapshot.legend.length === 0
          text: "No legend data available. Run 'chroma doctor' or click Refresh status."
          textFormat: Text.PlainText
          color: Qt.rgba(root.ink.r, root.ink.g, root.ink.b, 0.45)
          font { family: root.fontFamily; pixelSize: root.fontSize - 1 }
          wrapMode: Text.WordWrap
        }
      }

      // Learn / Library
      ColumnLayout {
        id: learnSection
        objectName: "learn-section"
        Layout.fillWidth: true
        visible: root.showLearn
        spacing: 10
        RowLayout {
          Layout.fillWidth: true
          Text {
            Layout.fillWidth: true
            text: root.t("learn.title", "Learn & library")
            textFormat: Text.PlainText
            color: root.ink
            font { family: root.fontFamily; pixelSize: root.fontSize; bold: true }
            wrapMode: Text.WordWrap
          }
          ActionButton {
            objectName: "learn-close"
            text: root.t("learn.close", "\u00d7 Close")
            Layout.preferredHeight: 32
            Layout.minimumWidth: 80
            font { family: root.fontFamily; pixelSize: root.fontSize - 1 }
            ink: root.ink; surface: root.surface; accent: root.accent
            onClicked: root.closeLearn()
            Accessible.name: "Close library"
          }
        }
        Text {
          Layout.fillWidth: true
          text: root.t("learn.intro", "Short lessons for setup, themes, semantic highlighting and plugin development.")
          textFormat: Text.PlainText
          color: Qt.rgba(root.ink.r, root.ink.g, root.ink.b, 0.6)
          font { family: root.fontFamily; pixelSize: root.fontSize - 1 }
          wrapMode: Text.WordWrap
        }
        RowLayout {
          Layout.fillWidth: true
          Text {
            objectName: "learn-progress"
            Layout.fillWidth: true
            text: root.fill(root.t("learn.progress", "%1 of %2 lessons complete"),
                            [Lessons.completedCount(root.completedLessons), Lessons.all().length])
            textFormat: Text.PlainText
            color: root.ink
            font { family: root.fontFamily; pixelSize: root.fontSize - 1; bold: true }
            wrapMode: Text.WordWrap
          }
          ActionButton {
            objectName: "learn-reset"
            visible: Lessons.completedCount(root.completedLessons) > 0
            text: root.t("learn.reset", "Reset progress")
            Layout.preferredHeight: 32
            font { family: root.fontFamily; pixelSize: root.fontSize - 1 }
            ink: root.ink; surface: root.surface; accent: root.accent
            onClicked: root.progressReset()
            Accessible.name: "Reset lesson progress"
          }
        }
        Text {
          objectName: "learn-next"
          Layout.fillWidth: true
          visible: root.activeLesson === null && Lessons.nextIncomplete(root.completedLessons) !== null
          text: Lessons.nextIncomplete(root.completedLessons) !== null
                ? root.fill(root.t("learn.next", "Next up: %1"),
                            [Lessons.nextIncomplete(root.completedLessons).id + " " +
                             Lessons.nextIncomplete(root.completedLessons).title])
                : ""
          textFormat: Text.PlainText
          color: root.accent
          font { family: root.fontFamily; pixelSize: root.fontSize - 1 }
          wrapMode: Text.WordWrap
        }

        // Single-lesson detail view
        Rectangle {
          id: lessonDetail
          objectName: "lesson-detail"
          Layout.fillWidth: true
          visible: root.activeLesson !== null
          implicitHeight: detailColumn.implicitHeight + 24
          onYChanged: if (root.scrollIntent === "lesson") root.scheduleScroll()
          radius: 8
          color: Qt.rgba(root.accent.r, root.accent.g, root.accent.b, 0.07)
          border { color: root.border; width: 1 }
          ColumnLayout {
            id: detailColumn
            anchors { left: parent.left; right: parent.right; top: parent.top; margins: 14 }
            spacing: 8
            Text {
              objectName: "lesson-detail-title"
              Layout.fillWidth: true
              text: root.activeLesson ? root.activeLesson.id + "  " + root.activeLesson.title : ""
              textFormat: Text.PlainText
              color: root.ink
              font { family: root.fontFamily; pixelSize: root.fontSize + 2; bold: true }
              wrapMode: Text.WordWrap
            }
            Text {
              objectName: "lesson-detail-body"
              Layout.fillWidth: true
              text: root.activeLesson ? root.activeLesson.body : ""
              textFormat: Text.PlainText
              color: Qt.rgba(root.ink.r, root.ink.g, root.ink.b, 0.82)
              font { family: root.fontFamily; pixelSize: root.fontSize }
              wrapMode: Text.WordWrap
            }
            RowLayout {
              Layout.fillWidth: true
              spacing: 8
              ActionButton {
                objectName: "lesson-detail-complete"
                Layout.fillWidth: true
                text: root.activeLesson && root.isLessonComplete(root.activeLesson.id)
                      ? root.t("learn.markIncomplete", "Mark unfinished")
                      : root.t("learn.markComplete", "Mark complete")
                font { family: root.fontFamily; pixelSize: root.fontSize - 1 }
                ink: root.ink; surface: root.surface; accent: root.accent
                onClicked: { if (root.activeLesson) root.toggleLesson(root.activeLesson.id); }
                Accessible.name: "Toggle lesson completion"
              }
              ActionButton {
                objectName: "lesson-detail-back"
                Layout.fillWidth: true
                text: root.t("learn.back", "Back to list")
                font { family: root.fontFamily; pixelSize: root.fontSize - 1 }
                ink: root.ink; surface: root.surface; accent: root.accent
                onClicked: root.closeLesson()
                Accessible.name: "Back to lesson list"
              }
            }
          }
        }

        // Search and tag filter
        TextField {
          id: learnSearch
          objectName: "learn-search"
          Layout.fillWidth: true
          visible: root.activeLesson === null
          placeholderText: root.t("learn.search", "Search lessons, tags or text")
          selectByMouse: true
          color: root.ink
          font { family: root.fontFamily; pixelSize: root.fontSize }
          background: Rectangle {
            color: Qt.rgba(root.ink.r, root.ink.g, root.ink.b, 0.05)
            radius: 6
            border { color: root.border; width: 1 }
          }
          onTextChanged: root.learnQuery = text
          Accessible.name: "Search lessons"
        }
        Flow {
          Layout.fillWidth: true
          visible: root.activeLesson === null
          spacing: 6
          Repeater {
            model: [""].concat(root.lessonTags)
            ActionButton {
              required property var modelData
              objectName: "learn-tag-" + (modelData === "" ? "all" : modelData)
              text: modelData === "" ? root.t("learn.allTags", "All") : "#" + modelData
              emphasized: root.learnTag === modelData
              ink: root.ink; surface: root.surface; accent: root.accent
              font { family: root.fontFamily; pixelSize: root.fontSize - 2 }
              onClicked: root.learnTag = modelData
              Accessible.name: "Filter by tag " + modelData
            }
          }
        }

        // Lesson cards
        ColumnLayout {
          Layout.fillWidth: true
          visible: root.activeLesson === null
          spacing: 8
          Repeater {
            model: root.visibleLessons
            Rectangle {
              required property var modelData
              Layout.fillWidth: true
              implicitHeight: cardColumn.implicitHeight + 16
              radius: 8
              color: Qt.rgba(root.ink.r, root.ink.g, root.ink.b, 0.035)
              border { color: root.border; width: 1 }
              ColumnLayout {
                id: cardColumn
                anchors { left: parent.left; right: parent.right; top: parent.top; margins: 14 }
                spacing: 6
                RowLayout {
                  Layout.fillWidth: true
                  ActionButton {
                    objectName: "lesson-open-" + modelData.id
                    Layout.fillWidth: true
                    Layout.minimumHeight: 36
                    text: modelData.id + "  " + modelData.title
                          + (root.isLessonComplete(modelData.id)
                              ? "  " + root.t("learn.completeBadge", "\u2713 Complete") : "")
                    emphasized: root.isLessonComplete(modelData.id)
                    ink: root.ink; surface: root.surface; accent: root.accent
                    font { family: root.fontFamily; pixelSize: root.fontSize; bold: true }
                    onClicked: root.openLesson(modelData.id)
                    Accessible.name: "Open lesson " + modelData.id
                  }
                  ActionButton {
                    objectName: "lesson-complete-" + modelData.id
                    Layout.preferredHeight: 36
                    text: root.isLessonComplete(modelData.id)
                          ? root.t("learn.markIncomplete", "Mark unfinished")
                          : root.t("learn.markComplete", "Mark complete")
                    ink: root.ink; surface: root.surface; accent: root.accent
                    font { family: root.fontFamily; pixelSize: root.fontSize - 2 }
                    onClicked: root.toggleLesson(modelData.id)
                    Accessible.name: "Toggle lesson " + modelData.id
                  }
                }
                Text {
                  Layout.fillWidth: true
                  text: modelData.summary
                  textFormat: Text.PlainText
                  color: Qt.rgba(root.ink.r, root.ink.g, root.ink.b, 0.55)
                  font { family: root.fontFamily; pixelSize: root.fontSize - 1 }
                  wrapMode: Text.WordWrap
                }
                RowLayout {
                  spacing: 8
                  Repeater {
                    model: modelData.tags
                    Text {
                      text: "#" + modelData
                      textFormat: Text.PlainText
                      color: Qt.rgba(root.ink.r, root.ink.g, root.ink.b, 0.55)
                      font { family: root.fontFamily; pixelSize: root.fontSize - 2 }
                    }
                  }
                }
              }
            }
          }
        }

        // Empty state
        Text {
          objectName: "learn-empty"
          Layout.fillWidth: true
          visible: root.activeLesson === null && root.visibleLessons.length === 0
          text: root.t("learn.empty", "No lessons match your search.")
          textFormat: Text.PlainText
          color: Qt.rgba(root.ink.r, root.ink.g, root.ink.b, 0.45)
          font { family: root.fontFamily; pixelSize: root.fontSize - 1 }
          wrapMode: Text.WordWrap
        }
        Rectangle {
          Layout.fillWidth: true
          height: 1
          color: root.border
        }
        Text {
          Layout.fillWidth: true
          text: root.t("learn.footer", "Full lesson book: the repository README. Contribute a lesson with a pull request.")
          textFormat: Text.PlainText
          color: root.accent
          font { family: root.fontFamily; pixelSize: root.fontSize - 1 }
          wrapMode: Text.WordWrap
        }
      }

      // Scope and destructive lifecycle action
      Text {
        Layout.fillWidth: true
        text: "Enable and pause apply to new terminals. Reload theme updates loaded Chroma shells at their next prompt."
        textFormat: Text.PlainText
        color: Qt.rgba(root.ink.r, root.ink.g, root.ink.b, 0.55)
        font { family: root.fontFamily; pixelSize: root.fontSize - 1 }
        wrapMode: Text.WordWrap
      }
      Text {
        Layout.fillWidth: true
        visible: root.snapshot.installed === true
        text: "The widget and Bash integration are removed separately."
        textFormat: Text.PlainText
        color: Qt.rgba(root.ink.r, root.ink.g, root.ink.b, 0.55)
        font { family: root.fontFamily; pixelSize: root.fontSize - 1 }
        wrapMode: Text.WordWrap
      }
      ActionButton {
        objectName: "action-uninstall"
        Layout.fillWidth: true
        visible: root.snapshot.installed === true
        text: "Remove Bash integration…"
        ink: root.ink; surface: root.surface; accent: root.accent
        destructive: true
        font { family: root.fontFamily; pixelSize: root.fontSize }
        enabled: !root.busy && !root.pendingAction
        onClicked: root.choose("uninstall")
        Accessible.name: "Remove Bash integration"
      }
    }
  }
}
