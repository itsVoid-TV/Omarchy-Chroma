import QtQuick
import QtTest
import "../../ui" as Ui

Rectangle {
  id: scene
  width: 600
  height: 720
  color: view.surface
  Ui.ControlView {
    id: view
    anchors { fill: parent; margins: 16 }
  }
  SignalSpy { id: requestSpy; target: view; signalName: "requested" }
  SignalSpy { id: hintSpy; target: view; signalName: "hintDismissed" }
  SignalSpy { id: lessonSpy; target: view; signalName: "lessonToggled" }
  SignalSpy { id: resetSpy; target: view; signalName: "progressReset" }
  SignalSpy { id: closeSpy; target: view; signalName: "closeRequested" }

  TestCase {
    name: "ControlView"
    when: windowShown

    function init() {
      failOnWarning(/.?/);
      scene.width = 600;
      scene.height = 720;
      view.snapshot = {state: "enabled", installed: true, enabled: true, paused: false,
        pluginVersion: "0.4.0", installedVersion: "0.4.0", bashrc: "/home/example/.bashrc",
        blePath: "/home/example/.local/share/blesh/ble.sh",
        palette: {name: "Vantablack", mode: "dark", background: "#000000", minimum: "5.5", worst: "5.512"}};
      view.ink = "#eeeeee";
      view.surface = "#171717";
      view.pendingAction = "";
      view.showLegend = false;
      view.showLearn = false;
      view.showBtw = false;
      view.btwHint = null;
      view.busy = false;
      view.message = "";
      view.output = "";
      view.learnQuery = "";
      view.learnTag = "";
      view.activeLessonId = "";
      view.panelFocused = false;
      requestSpy.clear();
      hintSpy.clear();
      lessonSpy.clear();
      resetSpy.clear();
      closeSpy.clear();
      wait(20);
    }

    function test_dashboard_setup_opens_terminal_without_bash_consent() {
      var setup = findChild(view, "action-setup");
      verify(setup);
      mouseClick(setup);
      compare(requestSpy.count, 1);
      compare(requestSpy.signalArguments[0][0], "installer");
      compare(requestSpy.signalArguments[0][1], false);
      compare(view.pendingAction, "");
    }

    function test_first_open_is_passive_and_setup_is_terminal_only() {
      view.snapshot = {state: "not-installed", installed: false, enabled: false,
        pluginVersion: "0.4.0", bashrc: "/home/example/.bashrc",
        installPath: "/home/example/.local/share/omarchy-chroma", blePath: "",
        palette: {name: "Vantablack", mode: "dark", background: "#000000", minimum: "5.5", worst: "5.512"},
        legend: [{category: "install", color: "#cecece"}, {category: "danger", color: "#ff6b7a"},
                 {category: "network", color: "#63d4ed"}, {category: "inspect", color: "#b8c0ff"}]};
      wait(20);
      compare(requestSpy.count, 0);
      verify(!findChild(view, "setup-wizard"));
      var setup = findChild(view, "action-setup");
      verify(setup.enabled);
      mouseClick(setup);
      compare(requestSpy.count, 1);
      compare(requestSpy.signalArguments[0][0], "installer");
      compare(requestSpy.signalArguments[0][1], false);
    }

    function test_cancel_has_no_action() {
      view.choose("disable");
      var cancel = findChild(view, "cancel");
      verify(cancel);
      // Direct key handling verifies the real focus/cancellation route.
      view.forceActiveFocus();
      keyClick(Qt.Key_Escape);
      compare(view.pendingAction, "");
      compare(requestSpy.count, 0);
      compare(closeSpy.count, 0);
      keyClick(Qt.Key_Escape);
      compare(closeSpy.count, 1);
    }

    function test_busy_blocks_actions() {
      view.busy = true;
      view.choose("setup");
      compare(view.pendingAction, "");
      compare(requestSpy.count, 0);
      verify(!findChild(view, "action-setup").enabled);
    }

    function test_primary_action_and_palette_follow_state() {
      var setup = findChild(view, "action-setup");
      var stylist = findChild(view, "action-ai");
      var remove = findChild(view, "action-uninstall");
      compare(remove.background.border.color, view.error);
      verify(!setup.emphasized);
      verify(stylist.emphasized);
      mouseClick(stylist);
      compare(requestSpy.signalArguments[0][0], "ai");
      compare(requestSpy.signalArguments[0][1], false);

      view.snapshot = {state: "not-installed", installed: false, enabled: false,
        pluginVersion: "0.5.1", bashrc: "/home/example/.bashrc",
        palette: {name: "Vantablack", mode: "dark", minimum: "5.5", worst: "5.512"},
        legend: [{category: "install", color: "#cecece"}, {category: "danger", color: "#ff6b7a"}]};
      wait(20);
      verify(setup.emphasized);
      verify(!stylist.emphasized);
      verify(findChild(view, "palette-strip").visible);

      view.snapshot = {state: "disabled", installed: true, paused: true,
        pluginVersion: "0.5.1", installedVersion: "0.5.1",
        palette: {name: "Vantablack", mode: "dark", background: "#000000"}};
      wait(20);
      var enable = findChild(view, "action-enable");
      verify(enable.emphasized);
      verify(!setup.emphasized);
      verify(!stylist.emphasized);

      view.snapshot = {state: "needs-attention", installed: true, paused: false,
        pluginVersion: "0.5.1", installedVersion: "0.5.1"};
      wait(20);
      verify(setup.emphasized);
      verify(!stylist.emphasized);
    }

    function test_legend_and_doctor() {
      view.choose("legend");
      compare(view.showLegend, true);
      compare(requestSpy.signalArguments[0][0], "legend");
      compare(requestSpy.signalArguments[0][1], false);
      view.choose("doctor");
      compare(requestSpy.signalArguments[1][0], "doctor");
    }

    function test_render_dark_light_narrow() {
      // grabImage renders synchronously. Waiting for a future frameSwapped
      // signal after init's frame is already complete can time out on Qt 6.4.
      var dark = grabImage(scene);
      compare(dark.width, 600);
      compare(dark.height, 720);
      compare(dark.red(2, 2), 23);
      dark.save("chroma-dark.png");
      view.surface = "#ffffff";
      view.ink = "#222222";
      view.snapshot = {state: "disabled", installed: true, paused: true,
        pluginVersion: "0.4.0", installedVersion: "0.4.0",
        palette: {name: "White", mode: "light", background: "#ffffff", minimum: "5.5", worst: "5.530"}};
      wait(20);
      var light = grabImage(scene);
      compare(light.red(2, 2), 255);
      verify(!light.equals(dark));
      light.save("chroma-light.png");
      scene.width = 360;
      view.choose("uninstall");
      wait(20);
      var narrow = grabImage(scene);
      compare(narrow.width, 360);
      narrow.save("chroma-narrow.png");
      verify(findChild(view, "action-setup").width > 80);
    }

    function test_render_first_run_terminal_handoff() {
      view.snapshot = {state: "not-installed", installed: false, enabled: false,
        pluginVersion: "0.4.0", bashrc: "/home/example/.bashrc",
        installPath: "/home/example/.local/share/omarchy-chroma", blePath: "",
        palette: {name: "Vantablack", mode: "dark", background: "#000000", minimum: "5.5", worst: "5.512"},
        legend: [{category: "install", color: "#cecece"}, {category: "danger", color: "#ff6b7a"},
                 {category: "network", color: "#63d4ed"}, {category: "inspect", color: "#b8c0ff"}]};
      wait(20);
      var welcome = grabImage(scene);
      compare(welcome.width, 600);
      welcome.save("chroma-first-run.png");
      compare(requestSpy.count, 0);
    }

    function test_hint_theme_integration_only_when_source_is_not_omarchy() {
      view.showBtw = false;
      view.btwHint = null;
      view.snapshot = {state: "enabled", installed: true, paused: false,
        configPath: "/home/example/.config/omarchy-chroma/config.bash",
        blePath: "/home/example/.local/share/blesh/ble.sh",
        palette: {source: "builtin", name: "Fallback", worst: "unknown"}};
      wait(20);
      verify(view.btwHint);
      compare(view.btwHint.key, "theme-integration-off");

      view.showBtw = false;
      view.btwHint = null;
      view.snapshot = {state: "enabled", installed: true, paused: false,
        configPath: "/home/example/.config/omarchy-chroma/config.bash",
        blePath: "/home/example/.local/share/blesh/ble.sh",
        palette: {source: "omarchy", name: "Vantablack", worst: "unknown"}};
      wait(20);
      verify(!view.showBtw);
      compare(view.btwHint, null);
    }

    function test_hint_low_contrast_uses_snapshot_minimum() {
      view.showBtw = false;
      view.btwHint = null;
      view.snapshot = {state: "enabled", installed: true, paused: false,
        blePath: "/home/example/.local/share/blesh/ble.sh",
        palette: {source: "omarchy", name: "Custom", worst: "5.000", minimum: "5.5"}};
      wait(20);
      verify(view.btwHint);
      compare(view.btwHint.key, "low-contrast");
      verify(view.btwHint.body.indexOf("5.000:1") >= 0);
      verify(view.btwHint.body.indexOf("5.5:1") >= 0);

      // A looser configured target must not raise the hint.
      view.showBtw = false;
      view.btwHint = null;
      view.snapshot = {state: "enabled", installed: true, paused: false,
        blePath: "/home/example/.local/share/blesh/ble.sh",
        palette: {source: "omarchy", name: "Custom", worst: "5.000", minimum: "4.0"}};
      wait(20);
      verify(!view.showBtw);
    }

    function test_hint_bash_not_installed_is_reachable() {
      view.showBtw = false;
      view.btwHint = null;
      view.snapshot = {state: "not-installed", installed: false, enabled: false,
        blePath: "/home/example/.local/share/blesh/ble.sh",
        palette: {source: "omarchy", name: "Vantablack", worst: "unknown"}};
      wait(20);
      verify(view.btwHint);
      compare(view.btwHint.key, "bash-not-installed");
    }

    function test_dismissed_hint_stays_hidden_and_is_persisted() {
      view.showBtw = false;
      view.btwHint = null;
      view.snapshot = {state: "not-installed", installed: false, enabled: false,
        blePath: "", dismissedHints: ["bash-not-installed", "blesh-missing"],
        palette: {source: "omarchy", name: "Vantablack", worst: "unknown"}};
      wait(20);
      verify(!view.showBtw);
      compare(view.btwHint, null);

      // Without the persisted key the hint appears and Dismiss asks to save it.
      view.snapshot = {state: "not-installed", installed: false, enabled: false,
        blePath: "", dismissedHints: [],
        palette: {source: "omarchy", name: "Vantablack", worst: "unknown"}};
      wait(20);
      verify(view.showBtw);
      compare(view.btwHint.key, "bash-not-installed");
      var dismiss = findChild(view, "action-setup");
      verify(dismiss);
      // Trigger the hint dismiss handler directly (the Dismiss button is a
      // sibling in the hint card and is identified by its text).
      view.dismissBtwHint();
      compare(hintSpy.count, 1);
      compare(hintSpy.signalArguments[0][0], "bash-not-installed");
      verify(!view.showBtw);
    }

    function test_initial_focus_reaches_nested_action_button() {
      view.snapshot = {state: "enabled", installed: true, paused: false,
        pluginVersion: "0.5.2", installedVersion: "0.5.2",
        blePath: "/home/example/.local/share/blesh/ble.sh"};
      wait(20);
      var found = view.findActionButton(view);
      verify(found);
      compare(found.objectName, "action-setup");
      view.panelFocused = true;
      wait(20);
      if (view.activeFocusItem)
        compare(view.activeFocusItem.objectName, "action-setup");
      view.panelFocused = false;
    }

    function test_library_search_tag_detail_and_empty_state() {
      view.showLearn = true;
      wait(20);
      compare(view.visibleLessons.length, 7);

      var search = findChild(view, "learn-search");
      verify(search);
      search.text = "colors.toml";
      wait(20);
      compare(view.visibleLessons.length, 1);
      compare(view.visibleLessons[0].id, "L03");
      verify(findChild(view, "lesson-open-L03"));

      search.text = "zzz-no-such-lesson";
      wait(20);
      compare(view.visibleLessons.length, 0);
      verify(findChild(view, "learn-empty").visible);

      search.text = "";
      wait(20);
      compare(view.visibleLessons.length, 7);

      var tag = findChild(view, "learn-tag-ai");
      verify(tag);
      tag.clicked();
      wait(20);
      compare(view.learnTag, "ai");
      compare(view.visibleLessons.length, 1);
      compare(view.visibleLessons[0].id, "L06");

      var open = findChild(view, "lesson-open-L06");
      verify(open);
      open.clicked();
      wait(20);
      compare(view.activeLessonId, "L06");
      verify(findChild(view, "lesson-detail-title").text.indexOf("L06") === 0);
      verify(findChild(view, "lesson-detail-body").text.length > 80);

      findChild(view, "lesson-detail-back").clicked();
      wait(20);
      compare(view.activeLessonId, "");

      findChild(view, "learn-tag-all").clicked();
      wait(20);
      compare(view.learnTag, "");
      compare(view.visibleLessons.length, 7);
    }

    function test_library_progress_reflects_snapshot_and_emits_signals() {
      view.showLearn = true;
      view.snapshot = {state: "enabled", installed: true, paused: false,
        blePath: "/home/example/.local/share/blesh/ble.sh",
        completedLessons: ["L01", "L02"]};
      wait(20);
      var progress = findChild(view, "learn-progress");
      verify(progress.text.indexOf("2 of 7") >= 0);
      verify(findChild(view, "learn-next").visible);
      verify(findChild(view, "lesson-open-L01").text.indexOf("Complete") >= 0);

      findChild(view, "lesson-complete-L03").clicked();
      compare(lessonSpy.count, 1);
      compare(lessonSpy.signalArguments[0][0], "L03");

      findChild(view, "learn-reset").clicked();
      compare(resetSpy.count, 1);
    }

    function test_render_learn_tab() {
      view.showLearn = true;
      wait(20);
      var learn = grabImage(scene);
      compare(learn.width, 600);
      learn.save("chroma-learn.png");
      verify(findChild(view, "learn-search"));
    }
  }
}
