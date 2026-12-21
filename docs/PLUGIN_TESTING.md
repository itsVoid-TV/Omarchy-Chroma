# Testing Omarchy Chroma Studio 0.6.0

The plugin is available from `main` and [listed in the Marketplace](https://omarchyplugins.com/plugin.html?id=io.github.itsvoid-tv.command-chroma).
The [maintainer approved commit `7b04ed1`](https://github.com/omacom/omarchy-plugin-marketplace/issues/8501#issuecomment-5889406917)
on 29 September 2026. That listing decision applies to that snapshot; native
Omarchy/Wayland acceptance remains pending. The repository is still
`itsVoid-TV/Omarchy-Chroma`.

## Try the plugin on Omarchy Quattro

```bash
omarchy plugin add https://github.com/itsVoid-TV/Omarchy-Chroma.git --enable
```

Then open the Chroma logo and choose **Set up in terminal**. Existing installations
should update instead of running add again; see the sections below.

Review the source first. Omarchy plugins run unsandboxed in your desktop shell.
As an alternative, download and extract the
[main ZIP](https://github.com/itsVoid-TV/Omarchy-Chroma/archive/refs/heads/main.zip),
then open a terminal inside its folder:

```bash
./setup
```

Use `python3 setup` if the executable bit was lost while extracting. The
bootstrap displays the local source, asks before copying, validates the staged
manifest/files, refuses existing directories or duplicate IDs, and enables the
widget. It copies an independent snapshot without Git metadata; no repository
code is downloaded. The extracted folder can be deleted afterwards. Snapshot
updates require an explicit replacement as described below. Interactive setup then
continues into the Bash installer **in the same terminal**, with a second consent
prompt. `./setup --yes` installs only the widget and never bypasses Bash consent.

If the widget is already present, click the Chroma logo and **Set up in terminal**,
or run `./setup --bash` inside its checkout. Every setup screen is English and
runs in the terminal, including the animated Chroma logo (`ttfx`, then `tte` as
a fallback), review, confirmation, progress and result. The review shows the
destination, `.bashrc` loader, backup policy and optional dependency. Enter skips
the intro; Escape cancels. At the review, only `y` installs; Enter / `n` / Escape
cancels. Confirmed setup backs up `.bashrc`, installs the bundled Bash code, and
downloads pinned ble.sh only if needed. Previous configuration is preserved.
Open a new Bash terminal after setup and run `chroma doctor`.

`./setup --preview` is safe for screenshots: neutral sample paths, no config
evaluation, no writes and no downloads. `--no-animation` disables motion;
`NO_COLOR=1` disables color and motion. Missing effects do not block installation.

No repository rename is needed to use the new display name or plugin ID.
Omarchy's add command intentionally never executes plugin hooks; the terminal
installer is opened explicitly from the panel after the widget is enabled.

## Move an existing development checkout to main

Only do this if `git branch --show-current` reports `codex/command-chroma-plugin`
inside the installed plugin directory:

```bash
cd ~/.config/omarchy/plugins/io.github.itsvoid-tv.command-chroma
git status --short
git branch --show-current
```

If `git status --short` prints local changes, preserve/review them before changing
branches. With a clean checkout, add the main tracking branch without removing
the development branch, then switch and update:

```bash
git remote set-branches --add origin main
git fetch origin
git switch main
git branch --set-upstream-to=origin/main main
git pull --ff-only
```

Git refuses conflicting local changes or a divergent update; do not reset or
force it. Then use the normal update command below.

## Update an existing plugin

For a Git checkout installed through `omarchy plugin add`:

```bash
omarchy plugin update io.github.itsvoid-tv.command-chroma
```

Review the update, then open the panel and choose **Set up in terminal** if it
shows a Bash update. Updating the widget alone never overwrites installed Bash
code. The installed copy remains usable if the widget checkout is removed.

For a ZIP snapshot installed by `./setup`, `omarchy plugin update` cannot pull
new code because the snapshot intentionally contains no `.git`. Preserve any
local widget changes, remove the widget with the following command, then either
run `./setup` from a newly downloaded and reviewed source or switch to the
Git-managed `omarchy plugin add` command above:

```bash
omarchy plugin remove io.github.itsvoid-tv.command-chroma
```

Widget removal does not uninstall the separately installed Bash code or its
configuration. After replacing the widget, run **Set up in terminal** to update
Bash as well. Never copy a lone `install.sh` or expect it to download Chroma:
use a complete reviewed local source, optionally selected with `--source DIR`.

## Acceptance checklist on a real Omarchy session

- [ ] Extracting the ZIP and running `./setup` shows the animated logo, asks
  before copying local files, enables the widget, and continues into a separate Bash review
  in the same terminal. Cancelling that review leaves `.bashrc` untouched.
- [ ] **Set up in terminal** opens the configured Omarchy terminal. It does not
  approve Bash setup on the user's behalf, and closing the panel does not kill it.
- [ ] The English terminal review shows correct paths; Escape/Enter/n cancels,
  y installs, errors remain visible and a later retry is possible.
- [ ] The actual `ttfx` beams animation works; older `tte`, missing tools,
  `--no-animation`, `NO_COLOR`, and a narrow terminal behave sensibly.
- [ ] Skipping the animation cannot approve setup; Ctrl-C / terminal-close
  restores terminal modes and stops only this installer's helper processes.
- [ ] Plugin validate, enable, disable, re-enable and remove behave correctly.
- [ ] The icon opens and closes its panel on top/bottom/left/right bars.
- [ ] Escape closes it, Tab navigates buttons, outside-click and switching to
  another panel dismiss it, and reopening after each route works.
- [ ] Multiple monitors do not duplicate a mutation; another instance sees
  updates on refresh. Removing/hiding the widget does not silently alter Bash.
- [ ] Before setup, enabling/opening the widget or launching its terminal leaves
  `.bashrc` unchanged until confirmation inside that terminal.
- [ ] Cancel setup leaves `.bashrc` unchanged. Confirm setup produces a backup
  and exactly one marked loader; existing Bash setup and symlinks survive.
- [ ] The panel and terminal remain readable in Vantablack and White, including
  narrow screens and non-default font/scale settings.
- [ ] In a new terminal, `chroma doctor` passes and `chroma legend` looks correct.
- [ ] Wrapper commands, Tab completion, Ctrl-R, and Omarchy aliases still work.
- [ ] Bracketed-pasting two harmless commands does not execute them; Enter runs
  the complete buffer. Test Emacs, Vi insert and Vi normal mode when used.
- [ ] Ctrl+C discards an unwanted MULTILINE buffer in Emacs; in Vi use Escape,
  `H`, `dG`, `i`. The next command works without closing the terminal.
- [ ] With `CHROMA_ENTER_ACCEPT=0` in config and a new terminal, Emacs/Vi insert
  Enter adds a newline and Ctrl+J submits. Remove the override to restore Chroma.
- [ ] Doctor in the affected terminal shows the Enter policy, bindings and
  bracketed-paste option; the panel Doctor identifies its isolated shell scope.
- [ ] Disable stops loading Chroma in a new terminal; re-enable restores it.
- [ ] Theme reload reaches the next prompt in already loaded 0.4+ shells.
- [ ] The Learn tab shows the bundled lessons; search ("colors.toml") narrows to
  one lesson, a tag button filters, opening a lesson shows its full text, "Mark
  complete" updates the "N of 7 complete" line, and reopening the panel keeps
  that progress. A search with no match shows the empty state.
- [ ] Dismissing the contextual hint and reopening the panel (or restarting the
  shell) does not bring the same hint back; deleting
  `~/.local/state/omarchy-chroma/hints.json` restores it.
- [ ] With a German `~/.config/omarchy/language`, panel strings and lesson
  labels render in German without renaming anything; switching back to `en`
  re-renders without a restart.
- [ ] The AI Stylist button opens a terminal and, with no runtime running, prints
  the runtime guidance instead of hanging. `chroma ai` in a new terminal does the
  same, and `chroma ai --models` lists loopback models or explains that none are
  available.
- [ ] With OpenCode installed, the first request prints the remote-provider
  notice and waits; answering `n`/EOF sends nothing, answering `y` shows the
  reply, and a follow-up continues the same session. Chroma never applies what
  OpenCode printed by itself.
- [ ] With a local runtime, a reply that proposes commands shows a dry-run list
  and asks `y` before running anything as argv; a `|`/`>` suggestion is refused.
  A fenced JSON proposal shows a diff and a backup path, writes only after `y`,
  and refuses a path outside your home.
- [ ] `install.sh` installs the pinned ble.sh without executing the downloaded
  script: after a fresh standalone setup, `~/.local/share/blesh/ble.sh` exists
  while no `.blesh-backup.*` directory is left behind.
- [ ] Failed/missing dependencies show errors; the interface does not hang.
- [ ] Remove Bash integration preserves unrelated `.bashrc` content, user color
  config, ble.sh and backups; a subsequent new terminal starts normally.

An offscreen Qt test validates the control view, not Quickshell's actual
Wayland positioning, host lifecycle, multiple monitors, or your terminal setup.
Do not mark these items done solely from unit-test results.

## Recovery and removal

Use **Remove Bash integration…**, confirm, then:

```bash
omarchy plugin remove io.github.itsvoid-tv.command-chroma
```

If the panel cannot load, the standalone uninstaller remains available:

```bash
bash "${XDG_DATA_HOME:-$HOME/.local/share}/omarchy-chroma/uninstall.sh"
```

Open a fresh terminal afterwards. If Bash startup itself is broken, start
`bash --norc` first. Backups live under
`${XDG_STATE_HOME:-$HOME/.local/state}/omarchy-chroma/backups/`; inspect and compare
them before restoring so newer, unrelated `.bashrc` edits are not lost.

## Automated tests

```bash
bash tests/run.bash
```

Python 3 and Node run the bridge/model tests without third-party packages.
The bootstrap tests use local sources plus a simulated Omarchy host to cover
exact local copies, no remote fetches, cancel, validation, collisions and recovery.
Standalone regressions trap network tools and verify detached/incomplete input
fails before installation changes. Real ble.sh PTY tests cover protected paste,
Emacs/Vi acceptance, opt-out, delayed keymaps, continuation, Ctrl+C and Doctor.
Terminal tests use real PTYs for consent, Escape, Ctrl-C, mode restoration and
successful setup in isolated paths. CI builds `ttfx` at a pinned commit and tests
the actual effect command and terminal flow, without installing it on a user's machine.
ShellCheck, the pinned ble.sh and the pinned upstream palettes enable further
checks. `omarchy-plugin-validate` runs as a gate when it is installed, and a
grep guard fails on any unqualified `Color.`/`Style.`/`Util.` QML reference
(Qt 6.12 makes a bare `Color.` ambiguous).
`CHROMA_BENCH=1` additionally runs `tests/bench_parser.bash`; set
`CHROMA_BENCH_MAX_MS` to make the parser benchmark a hard budget.
Qt rendering tests require Qt 6 Quick/Controls/Layouts/QtTest modules:

```bash
CHROMA_QMLTESTRUNNER=/usr/lib/qt6/bin/qmltestrunner bash tests/run.bash
```

The Qt test writes `chroma-dark.png`, `chroma-light.png`, `chroma-narrow.png`,
`chroma-first-run.png` and `chroma-learn.png`. These are control-panel fixtures,
not live Omarchy screenshots.
CI additionally captures the real installer in an xterm under Xvfb using
`xvfb-run -a python3 tests/capture_terminal.py`. Its `chroma-terminal-installer.png`
is an actual terminal screenshot in safe preview mode, not a generated mockup;
it still does not replace the native Omarchy / Wayland acceptance checks.

`tests/capture_highlighting.py` opens isolated real Bash/ble.sh sessions under
xterm/Xvfb and types a literal example without Return. The Catppuccin, Vantablack
and White captures contain no executed example commands or user history.
The Catppuccin palette is copied from Omarchy commit
`493067741e081c3b09082da6bfd51e99ec24ef00`; the other two use the existing test fixtures.
Reproduce them with `CHROMA_BLESH_PATH=/path/to/ble.sh xvfb-run -a python3 tests/capture_highlighting.py`.
Required capture tools are xterm, Xvfb, xauth, xdotool, xwininfo, ImageMagick and
DejaVu Sans Mono. They are test tools, not plugin runtime dependencies.
