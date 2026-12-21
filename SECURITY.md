# Security

## Reporting

Please report a suspected vulnerability privately through GitHub's security advisory feature for this repository. Do not include secrets or real command history in a public issue.

## Security model

Omarchy Chroma is presentation software, not a command sandbox. A color never guarantees that a command is safe, and an uncolored command is not necessarily harmless.

The parser does not call `eval`, execute the typed line, launch a subprocess,
send telemetry, or make network requests. Omarchy's `colors.toml` is parsed as
data and is never sourced.

The installer modifies only user-owned paths, stages a complete release before
activation, preserves the previous installation until the `.bashrc` update
succeeds, and never follows malformed loader markers past a verified closing
marker. It pins the downloaded `ble.sh` archive and verifies its SHA-256
checksum before extraction. GitHub Actions dependencies are pinned to immutable
revisions.

The shipped `setup` and `install.sh` never fetch Chroma source. `setup` copies
the local source, omits Git metadata, validates the staged snapshot and enables
that exact copy. `install.sh` requires complete local files beside the script or
in an explicit `--source DIR`, failing closed if they are absent. Neither falls
back to a mutable remote branch. Users acquire/review source separately (for
example through Omarchy's plugin manager); validation does not sandbox code.

## Command Chroma plugin boundary

The QML widget and Bash integration are separate. Enabling the widget performs
only passive local status checks. Setup, enable/disable and removal require an
explicit confirmation; setup uses the bundled checkout and saves a `.bashrc`
backup. No plugin action calls sudo or installs system packages. Setup can
download the pinned, SHA-256-verified ble.sh archive from GitHub when missing.

Omarchy's `plugin add` intentionally never executes plugin hooks. Chroma does
not bypass that boundary: the panel only opens an English terminal installer,
without passing `--yes`. The user reviews the changes and presses `y` in that
terminal before Bash setup begins. The `./setup` development bootstrap first
copies the local files, validates and enables the widget, then (when interactive) hands off to
the same terminal installer with a separate confirmation. `./setup --yes`
confirms only the widget. `./setup --bash --yes` explicitly confirms Bash setup.

Bracketed paste remains enabled by default. Pasting multiline text inserts it
for review; it does not submit commands. Chroma changes the explicit Enter
binding to accept multiline input. `CHROMA_ENTER_ACCEPT=0` leaves upstream/user
bindings alone in new terminals. Ctrl+C cancels in Emacs; Vi retains its native
cancel/mode bindings (see the README for whole-buffer recovery). Existing user
overrides of ble.sh's paste settings remain visible in Doctor; Chroma does not
disable bracketed paste or speed-based detection to implement this feature.

The optional logo animation uses an existing `ttfx` or `tte` binary with fixed
arguments and the bundled logo file. It never starts the screensaver, downloads
an effects engine, changes desktop cursor/background settings or uses global
process-name killing. Animation is time-bounded and terminal modes are restored
on exit. `--preview` does not read user config or run the helper. Dynamic paths
and diagnostics are stripped of terminal-control sequences before display.

The Python bridge invokes fixed argv lists, serializes mutations with a lock,
and bounds helper execution time and combined stdout/stderr to 64 KiB while
reading. It stops the helper process group when either limit is reached, before
collecting any further output. It removes BASH_ENV/ENV from helper
environments and never sources `.bashrc`. Palette inspection and the explicit
Doctor **do** execute the user's trusted Chroma `config.bash`. It is executable
Bash configuration, not an untrusted data format or a sandbox boundary.

The panel collects no command history, terminal contents, credentials or
telemetry. Legend examples are display-only. Doctor uses a fresh PTY and does
not introspect other terminal processes. Custom styles are excluded from the
reported theme-managed contrast minimum.

The optional AI Stylist's local runtime path connects only to verified loopback
HTTP endpoints, ignores proxy environment variables and refuses redirects.
When an `opencode` CLI is installed, the wrapper may delegate the prompt to
`opencode run --agent plan --format json` only after displaying a clear notice
that OpenCode's configured provider may be remote and obtaining explicit `y`
confirmation once per Stylist session before the first OpenCode run. That
confirmation covers follow-up messages in the same OpenCode session until exit;
declining sends nothing. Chroma shows OpenCode's response but does not
automatically execute commands from it. OpenCode's own permissions, provider
configuration and network behavior apply to the delegated session. Chroma adds
no telemetry and handles no API keys in either path.

Chroma never passes model output to a shell. Suggested commands are tokenised
with `shlex` and executed as argv with a timeout, a 64 KiB combined output cap
and process-group kill; a suggestion that needs shell features is refused
instead of being rewritten. A model may instead answer with a fenced JSON
proposal of whole files. Chroma validates every path (it must resolve inside the
user's home directory, symlinks are refused), the number and size of files, the
`colors.toml` shape and the raw foreground/background contrast, prints a unified
diff, saves a backup under `~/.local/state/omarchy-chroma/backups/` and writes
only after a separate explicit `y`. Both the dismiss/progress state and the
proposal backups are written through the same atomic, symlink-guarded state
path as the rest of the panel.

The pinned `ble.sh` dependency is still downloaded from GitHub, size-bounded
while being received and verified against a hard-coded SHA-256, but the
verified archive is now extracted and activated directly. The downloaded script
is never executed.

Removing the widget does not run uninstall hooks or remove the Bash integration.
Use its explicit removal action first if both should be removed. User settings,
ble.sh and `.bashrc` backups are retained. Disabling the Bash add-on affects new
shells; already open shells keep their loaded state.
