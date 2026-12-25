# Marketplace review

The accepted submission is [omacom/omarchy-plugin-marketplace#8501](https://github.com/omacom/omarchy-plugin-marketplace/issues/8501).
The published listing name is **Command Chroma**; the repository uses **Omarchy-Chroma** and the manifest uses
**Command Chroma** and permanent ID `io.github.itsvoid-tv.command-chroma`.
These identify the same terminal-highlighting project. No repository or ID
rename is part of this fix.

## Listing decision — September 29, 2026

The [maintainer accepted](https://github.com/omacom/omarchy-plugin-marketplace/issues/8501#issuecomment-5889406917)
the bounded helper output, pinned/checksummed and size-bounded download, and
reported capabilities for exact commit `7b04ed1ce21ade3ac75d7aad483b3d99f0c38d0d`.
The [bot confirmed publication](https://github.com/omacom/omarchy-plugin-marketplace/issues/8501#issuecomment-5889554687)
as Command Chroma. The issue is closed with `listed`, `approved-and-verified`
and `manual-setup`; Bash setup remains an explicit terminal action. New commits
do not inherit approval of that snapshot. Native Omarchy/Wayland acceptance
remains open.

## Verification status — 0.6.0

The verify request [#18982](https://github.com/omacom/omarchy-plugin-marketplace/issues/18982)
was retargeted to the merged `main` commit
`898adf13c08818e709c2a6b8ff2ee5d1270cda01` (0.6.0 plus the #13 backup-path
fix). The automated security baseline reported **no findings** and the update
validation reported Quattro compatibility at that commit. A marketplace
maintainer then applied `approved-and-verified`; the bot confirmed the
publication on `2026-12-23T11:54:18Z` and closed the request as completed:

> Updated and verified **Omarchy Chroma Studio**: https://omarchyplugins.com/plugin.html?id=io.github.itsvoid-tv.command-chroma
>
> Verification method: `maintainer-reviewed`. Verification applies only to the exact marketplace snapshot and is not a security audit.

Verification is bound to that exact snapshot. The follow-up lessons fix
needs its own verify request after it is merged, because a newer upstream
commit does not inherit the snapshot's verification.

The listing keeps its `manual-setup` note, and that stays true for the reason
below: `omarchy plugin add` installs and enables the *widget* through the
standard path, while the Bash integration is deliberately a separate, reviewed
terminal step (backup, review, explicit `y`). Omarchy's `default/bash/rc`
sources only `$OMARCHY_PATH/default/bash/*` — there is no user-owned directory
that an interactive shell picks up automatically — and `omarchy plugin enable`
only registers and places a plugin without running hooks. Automating `.bashrc`
changes would therefore mean silently editing the user's shell startup, which is
exactly what the 0.5.1 review blocked and what SECURITY.md promises not to do.

## Revision 0.6.0

Adds the panel/library truth pass, parser correctness and performance work, and
a structured, bounded AI Stylist without weakening the 0.5.2 consent contract:

- The ControlView hint predicates are corrected (theme hint only when the
  palette source is not `omarchy`, low-contrast compared against the configured
  `palette.minimum`, `installed !== true` for the not-installed hint), the
  dismissed hint now persists in `~/.local/state/omarchy-chroma/hints.json`
  through the same atomic, symlink-guarded `write_state` path, and initial
  focus searches the full action subtree.
- The Learn tab is backed by a bundled `ui/Lessons.js` model with search, tag
  filters, a detail view and an empty state; lesson completion persists in
  `~/.local/state/omarchy-chroma/library.json` (schema-versioned,
  corruption-tolerant) and survives plugin updates. Panel strings come from
  Omarchy's own `Commons.Translations` with `i18n/en.json` and `i18n/de.json`.
- The AI Stylist no longer runs model text through a shell: commands are
  `shlex`-parsed and executed as argv with a timeout, a 64 KiB combined output
  cap and process-group kill, and shell-dependent suggestions are refused.
  Models may answer with a fenced JSON proposal that Chroma validates (paths
  inside `$HOME`, no symlink escapes, ≤12 files, ≤64 KiB each, `colors.toml`
  shape and raw contrast), diffs, backs up and applies only after an explicit
  `y`. `CHROMA_AI_JSON=1` requests the schema from local runtimes.
- OpenCode runs with `--format json`; Chroma reads the session ID and reply
  text from the events (no more title lookup), surfaces `error` events, keeps
  `--agent plan`, never passes `--auto`, and still never executes OpenCode
  output. `CHROMA_AI_MODEL`, `CHROMA_AI_TIMEOUT` and `chroma-ai --models` were
  added.
- Parser: double-quoted `"$(...)"` is classified, heredoc bodies are
  suppressed, `CHROMA_EXTRA_*_COMMANDS` match case-insensitively, shell
  interpreters are marked without interpreting `-c` text, and classification is
  substantially faster (bulk word scanning, append-ordered spans, cached render
  styles, C locale for ASCII input with character-correct offsets for
  non-ASCII).
- `install.sh` extracts the pinned, checksum-verified, size-bounded ble.sh
  archive directly and activates it atomically instead of executing the
  downloaded `ble.sh --install` script, so no downloaded script is ever run.
  Whether this alone clears the previously reported `curl-pipe-shell` finding
  must be confirmed by a fresh baseline run. The standalone install also ships
  the `scripts/` AI files, and the Bash integration exposes `chroma ai`.
- Qt 6.12: QML uses `import qs.Commons as Commons` with `Commons.Color.*` /
  `Commons.Style.*`; a `tests/run.bash` grep guard blocks bare references.
  `omarchy-plugin-validate` runs as a gate and ShellCheck covers every Bash
  file.

## Revision 0.5.2

Restores optional OpenCode CLI delegation through the informed-consent path
requested in the 0.5.1 review:

- `chroma-ai-agent.py` prefers OpenCode when the `opencode` executable is
  available. Before the first `opencode run --agent plan`, it prints a notice
  that OpenCode may send Chroma's prompt and the user's requests to its
  configured remote/cloud provider and requires explicit `y` consent once per
  Stylist session; declining sends nothing. That consent covers follow-up
  messages in the same OpenCode session (targeted by session ID) until exit.
- Interactive follow-ups reuse the session ID created for the Stylist instead
  of continuing an arbitrary last OpenCode session; if the ID cannot be
  determined, follow-ups are not sent. `--` separates message text from CLI
  flags.
- Chroma does not automatically execute commands from OpenCode replies; the
  user reviews and runs suggestions. Loopback runtimes retain Chroma's dry-run
  confirmation path. `CHROMA_AI_RUNTIME=auto|local|opencode` is validated
  (unknown values exit 2) with runtime-specific no-runtime guidance, and local
  Ollama, LM Studio and loopback OpenAI-compatible runtimes retain the existing
  proxy-isolated, redirect-refusing loopback path.
- README, manifest, prompt, UI copy, SECURITY and CHANGELOG no longer claim all
  AI processing is local; they disclose the OpenCode remote-consent path while
  keeping local runtimes loopback-only. No curl-pipe install commands are added.

## Revision 0.5.1

The maintainer review of `131f9cee52aa5d840b753fdbdd3bc1c7d224f3c2`
(issue #15854) found five blockers; this revision addresses them:

- The AI Stylist now detects only verified loopback runtimes (Ollama, LM Studio,
  local OpenAI-compatible endpoints). Cloud-capable CLI agents are no longer
  auto-detected or invoked, and documentation no longer advertises them as
  local.
- The ControlView AI Stylist button routes through `scripts/chroma-control ai`
  rather than passing the Bash wrapper to Python.
- `chroma-ai-agent.py --interactive` prompts for an initial request when none
  is supplied, so the helper launch path no longer exits immediately.
- The detector's `done`/`fi` syntax error is gone; the broken Oh My Posh branch
  was removed with the local-only restriction.
- The README still explicitly documents that Bash integration requires the
  separate terminal setup and explicit `y` confirmation. The catalog's
  existing manual-installation note remains necessary and accurate.

## Revision 0.4.3

The maintainer found that the mandatory pinned ble.sh download still lacked a
response-size bound. `install.sh` now caps that response at 8 MiB while it is
received: curl rejects known or streaming oversize responses, and `head`
limits the temporary file to at most 8 MiB plus one byte even with older curl.
The installer checks the final byte count before the unchanged SHA-256
verification, then extracts only the verified archive. Oversized or failed
transfers abort before activation, preserve the original `.bashrc`, and clean
the temporary file. A local no-Content-Length streaming server exercises both
the current curl path and a shim emulating older curl behavior.

Omarchy's stock `starship.toml` separately enables `add_newline`, which creates
an empty line before the first terminal prompt. The README gives the one-line
user configuration change; the plugin does not silently change Starship.

## Revision 0.4.2

The maintainer's follow-up identified unbounded `Popen.communicate()` output
in the Python control bridge. It now reads stdout and stderr incrementally with
a shared 64 KiB cap and a deadline. On excess output or timeout it stops the
entire helper process group, closes both pipes and reports an error. Regression
tests cover a looping `config.bash`, stderr floods and ordinary small output.
The earlier installer fix remains in place.

## Revision 0.4.1

The maintainer blocked the previous revision because `setup` and the fallback
in `install.sh` cloned mutable `main`. Both remote Chroma-fetch paths are removed:

- `setup` copies the local source without Git metadata, validates the staged
  snapshot and enables that copy. It preserves consent, collision checks and
  activation recovery. ZIP snapshots require explicit replacement; use
  Omarchy's `plugin add` command for Git-managed updates.
- `install.sh` requires complete local sources beside itself or via `--source
  DIR`. Missing, detached and incomplete sources fail before installation
  changes; there is no remote fallback.
- Missing ble.sh remains the only installer download: its existing immutable
  asset name and SHA-256 verification are unchanged.
- Enter accepts multiline input in Emacs and Vi keymaps, configurable through
  `CHROMA_ENTER_ACCEPT`. Bracketed paste remains enabled; Doctor and README
  explain the settings and Ctrl+C recovery.

See [the verification and fork audit](REVIEW-2026-09-19.md),
[security boundaries](../SECURITY.md), and [native test checklist](PLUGIN_TESTING.md).
The original 0.4.0 submission draft is retained in `MARKETPLACE_SUBMISSION.md`
for history; it is not the current review evidence.

## Historical review handoff (completed for `7b04ed1`)

The owner posted the tested 40-character commit SHA, CI run and both fixes in
the existing issue; the maintainer subsequently approved that snapshot.
Any future listing review remains the maintainer's decision. Automated test success does not
establish native Omarchy/Wayland acceptance or a security certification.

No sudo, system package installation, telemetry, or terminal-history access is
introduced. Enabling the widget does not install the Bash integration. The
terminal installer still requires its separate confirmation and retains
configuration, disabled state, backups and unrelated `.bashrc` contents.
