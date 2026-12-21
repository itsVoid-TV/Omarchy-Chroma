import QtQuick
import qs.Commons as Commons
import qs.Ui as Ui
import "ui" as ChromaUi

Ui.Panel {
  id: root
  moduleName: "io.github.itsvoid-tv.command-chroma"
  manageIpc: false
  property var anchorItem: null
  property var hostWidget: null
  property var backend: null

  // Panel strings come from the plugin's own flat JSON catalogs, falling back
  // to English. The shell's language setting drives it without a restart.
  Commons.Translations {
    id: translations
    directory: Qt.resolvedUrl("i18n")
  }

  function open() {
    view.pendingAction = "";
    root.controller.show();
    if (root.backend) root.backend.request("inspect", false);
  }

  function close() {
    view.pendingAction = "";
    root.controller.hide();
  }

  Ui.KeyboardPanel {
    id: panel
    anchorItem: root.anchorItem
    owner: root.hostWidget || root
    bar: root.bar
    open: root.opened
    focusTarget: view
    contentWidth: panel.fittedContentWidth(Commons.Style.space(600))
    contentHeight: panel.cappedContentHeight(Commons.Style.space(650))

    ChromaUi.ControlView {
      id: view
      anchors.fill: parent
      snapshot: root.backend ? root.backend.snapshot : ({})
      busy: root.backend ? root.backend.busy : false
      failed: root.backend ? root.backend.failed : false
      message: root.backend ? root.backend.message : ""
      output: root.backend ? root.backend.output : ""
      strings: translations
      ink: Commons.Color.popups.text
      surface: Commons.Color.popups.background
      accent: Commons.Color.accent
      fontFamily: Commons.Style.font.family
      fontSize: Commons.Style.font.body
      onRequested: function(action, confirmed) {
        if (root.backend) root.backend.request(action, confirmed);
      }
      onHintDismissed: function(key) {
        if (root.backend) root.backend.dismissHint(key);
      }
      onLessonToggled: function(lessonId) {
        if (root.backend) root.backend.toggleLesson(lessonId);
      }
      onProgressReset: {
        if (root.backend) root.backend.resetLessonProgress();
      }
      onCloseRequested: root.close()
    }
  }
}
