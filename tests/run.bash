#!/usr/bin/env bash
set -euo pipefail

root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)

for file in \
  "$root/chromarchy.bash" \
  "$root/install.sh" \
  "$root/uninstall.sh" \
  "$root/config/defaults.bash" \
  "$root/config/config.example.bash" \
  "$root/lib/parser.bash" \
  "$root/lib/layer.bash" \
  "$root/lib/theme.bash" \
  "$root/scripts/palette.bash" \
  "$root/scripts/doctor.rc" \
  "$root/scripts/chroma-ai" \
  "$root/scripts/detect-local-ai.sh" \
  "$root/tests/test_config.bash" \
  "$root/tests/test_parser.bash" \
  "$root/tests/test_theme.bash" \
  "$root/tests/test_install.bash" \
  "$root/tests/test_ble_integration.bash"; do
  bash -n "$file"
done

# Qt 6.12 exposes a QtQuick.Color type, so an unqualified `Color.` (or a bare
# Style/Util singleton) is ambiguous and the marketplace flags it. Every
# qs.Commons singleton must be reached through its alias.
if grep -rnE '(^|[^.[:alnum:]_])(Color|Style|Util)\.' --include='*.qml' "$root"; then
  printf 'error: unqualified Color./Style./Util. reference in QML; use Commons.<Name>. instead\n' >&2
  exit 1
fi

bash "$root/tests/test_config.bash"
bash "$root/tests/test_parser.bash"
bash "$root/tests/test_theme.bash"
bash "$root/tests/test_install.bash"
python3 "$root/tests/test_plugin.py"
python3 "$root/tests/test_ai_stylist.py"
python3 "$root/tests/test_setup.py"
python3 "$root/tests/test_local_install.py"
python3 "$root/tests/test_blesh_download.py"
python3 "$root/tests/test_terminal_installer.py"
node "$root/tests/test_model.js"
node "$root/tests/test_lessons.js"

if [[ ${CHROMA_QMLTESTRUNNER:-} ]]; then
  QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software QT_QUICK_CONTROLS_STYLE=Basic \
    "$CHROMA_QMLTESTRUNNER" -input "$root/tests/qml"
else
  printf 'note: CHROMA_QMLTESTRUNNER unset; Qt control-view render tests skipped\n'
fi

if command -v omarchy-plugin-validate >/dev/null; then
  omarchy-plugin-validate "$root" >/dev/null
  printf 'ok - omarchy plugin validate\n'
else
  printf 'note: omarchy-plugin-validate not installed; plugin validation skipped\n'
fi

if [[ ${CHROMA_BLESH_PATH:-} ]]; then
  bash "$root/tests/test_ble_integration.bash"
  python3 "$root/tests/test_input.py"
else
  printf 'note: CHROMA_BLESH_PATH is unset; real ble.sh integration pass skipped\n'
fi

if [[ ${CHROMA_BENCH:-} ]]; then
  bash "$root/tests/bench_parser.bash"
fi

if command -v shellcheck >/dev/null; then
  shellcheck -x \
    "$root/chromarchy.bash" \
    "$root/install.sh" \
    "$root/uninstall.sh" \
    "$root/config/defaults.bash" \
    "$root/config/config.example.bash" \
    "$root/lib/parser.bash" \
    "$root/lib/layer.bash" \
    "$root/lib/theme.bash" \
    "$root/scripts/palette.bash" \
    "$root/scripts/doctor.rc" \
    "$root/scripts/chroma-ai" \
    "$root/scripts/detect-local-ai.sh" \
    "$root/tests/"*.bash
else
  printf 'note: shellcheck not installed; static ShellCheck pass skipped\n'
fi
