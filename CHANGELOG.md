# Changelog

## Unreleased

- **Learn & library detail view**: opening a lesson from the scrolled lesson
  list now hides the list controls/cards, scrolls the detail card into the
  viewport, and restores the previous list scroll position on **Back to list**.
  The hint action **Open lesson L02** now opens that exact lesson instead of
  only switching to the Learn tab. Regression tests cover both paths, and the
  README screenshots now show the updated 0.6.0 dashboard plus the lesson list
  and lesson detail views from this fix.

## 0.6.0 — 2026-12-21

- **Panel truth and hint persistence**: the ControlView theme hint now fires
  only when Omarchy theme integration is actually off (`palette.source !==
  "omarchy"`), the low-contrast hint compares against the configured
  `palette.minimum` instead of a hardcoded 5.5, and the unreachable
  "Bash not installed" condition was replaced with the real
  `installed !== true` state. Dismissing a hint now persists in
  `~/.local/state/omarchy-chroma/hints.json` (atomic, symlink-guarded) so it
  stays hidden across sessions, and the initial panel focus walks the whole
  action subtree instead of only the column's direct children.
- **Learn & library is real**: lessons moved to a bundled `ui/Lessons.js` model
  with full text, search across title/tags/summary/body, tag filters, a detail
  view, an empty state and a "next lesson" suggestion. Completion is stored in
  `~/.local/state/omarchy-chroma/library.json` (schema-versioned, corruption
  tolerant) and survives plugin updates. The footer no longer points at a
  nonexistent `docs/lessons/`.
- **Internationalisation**: panel strings come from the official
  `Commons.Translations` mechanism with flat `i18n/en.json` and
  `i18n/de.json` catalogs and an English fallback; a test asserts every panel
  lookup has a catalog entry and that both catalogs share the same keys.
- **AI Stylist: bounded, structured, never a shell**: proposed commands are
  parsed with `shlex` and executed as argv with a timeout, a 64 KiB combined
  output cap and process-group kill; anything needing a shell is refused with
  an explanation instead of being silently altered. Models can now answer with
  a fenced JSON proposal (`kind` + `files`); Chroma validates every path
  (inside `$HOME`, no symlink escapes), size (12 files, 64 KiB each), theme
  `colors.toml` shape and raw contrast, prints a unified diff, keeps a backup
  under `~/.local/state/omarchy-chroma/backups/` and only writes after an
  explicit `y`. `CHROMA_AI_JSON=1` requests the schema from local runtimes.
- **OpenCode JSON sessions**: `opencode run --agent plan --format json` events
  are parsed for the session ID and reply text, so interactive follow-ups use
  the session the run created instead of a title lookup, and `error` events are
  surfaced. `--auto` is still never used and OpenCode replies are never executed.
- **Runtime comfort**: `CHROMA_AI_MODEL` pins a model, `CHROMA_AI_TIMEOUT`
  bounds model and command calls (validated), and `chroma-ai --models` lists
  what a verified loopback runtime offers.
- **Parser correctness**: `"$(...)"` inside double quotes is now classified
  (it used to be a false negative), heredoc bodies are suppressed so their text
  is not treated as commands, `CHROMA_EXTRA_*_COMMANDS` match
  case-insensitively (with a doctor warning for non-lowercase entries), shell
  interpreters (`bash`, `sh`, `zsh`, `fish`, …) are classified without
  interpreting their `-c` text, and shell-wrapper `docker`/`podman` style
  resolution is unchanged. 15 new parser fixtures plus multibyte-offset cases.
- **Parser performance**: plain word runs are scanned in bulk instead of
  character by character, spans are appended in the common ascending case
  instead of rebuilding arrays, the render layer caches each resolved style
  graphic until the style string changes, and classification runs under the C
  locale for ASCII input only (non-ASCII keeps character-correct offsets).
  `tests/bench_parser.bash` (via `CHROMA_BENCH=1`) measures the improvement:
  a 400-word line drops from ~31 s to ~2 s and a 20-command line from ~3.9 s to
  ~1.8 s for the same 20 iterations.
- **Dependency install without executing the download**: `install.sh` still
  downloads the pinned, checksum-verified, size-bounded ble.sh archive, but now
  extracts it directly and activates it atomically instead of running the
  downloaded `ble.sh --install` script. Tests assert the downloaded script is
  never executed and that a failed checksum leaves no ble.sh build.
- **`chroma ai`**: the Bash integration now exposes the Stylist as
  `chroma ai [REQUEST]`, and the standalone installer ships
  `scripts/chroma-ai-agent.py`, `scripts/chroma-ai`, `scripts/detect-local-ai.sh`
  and `scripts/ai-stylist-prompt.md`, so the documented command works after
  `install.sh` too.
- **Qt 6.12 / CI hardening**: QML reaches the shell singletons through
  `import qs.Commons as Commons` (`Commons.Color.*`, `Commons.Style.*`) instead
  of unqualified `Color.`/`Style.`, a `tests/run.bash` grep guard fails on any
  bare reference, `omarchy-plugin-validate` runs as a gate, ShellCheck now also
  covers `config/config.example.bash`, `scripts/chroma-ai` and
  `scripts/detect-local-ai.sh`, and the workflow caches the pinned ble.sh and
  Omarchy downloads, runs a Bash 4.4-class Arch container pass and a parser
  benchmark budget.

## 0.5.2 — 2026-12-20

- **AI Stylist — OpenCode support with explicit consent**: when `opencode` is
  installed, `chroma-ai` prefers it and delegates requests via
  `opencode run --agent plan` only after printing a clear warning and requiring
  an explicit `y` confirmation once per Stylist session that OpenCode's
  configured provider may be remote or hosted. That consent also covers
  follow-up messages in the same OpenCode session until exit; declining sends
  nothing. OpenCode responses are shown for the user to review and run;
  Chroma does not automatically apply commands from OpenCode output.
  `CHROMA_AI_RUNTIME=local` skips OpenCode in favour of loopback runtimes,
  `CHROMA_AI_RUNTIME=opencode` requires it, and unknown values are rejected.
- **Safer interactive follow-ups**: follow-up messages target the session ID
  created for the Stylist (`--session`) instead of continuing an arbitrary last
  OpenCode session, and `--` separates message text from CLI flags.
- **Honest privacy documentation**: README, manifest, system prompt, UI copy,
  SECURITY and marketplace notes now distinguish loopback-only runtimes
  (Ollama, LM Studio, OpenAI-compatible on `127.0.0.1:8080`) from consented
  OpenCode delegation instead of claiming all AI processing is local.
- **AI Stylist tests**: offline tests cover OpenCode discovery, consent
  refusal/approval once per session, plan-agent invocation, session-scoped
  interactive follow-ups, leading-dash messages, non-zero exit propagation,
  runtime override validation and unchanged local-only rejection.

## 0.5.1 — 2026-12-19 (Marketplace review fixes)

- **AI Stylist local-only enforcement**: `scripts/detect-local-ai.sh` and
  `scripts/chroma-ai-agent.py` now accept only verified loopback HTTP runtimes
  (Ollama, LM Studio, local OpenAI-compatible endpoints). Cloud-capable CLI
  delegation (OpenCode, Codex, Claude Code, Antigravity, Oh My Posh) and
  `curl | bash` install suggestions were removed, and README, manifest, prompt
  and lesson text now match the actual behavior.
- **AI Stylist launch fixed**: the panel button now goes through
  `scripts/chroma-control ai` instead of running the Bash wrapper with
  `python3`. The helper preserves the existing palette snapshot after the
  launch reply.
- **Interactive startup fixed**: `chroma-ai-agent.py --interactive` prompts
  for an initial request when none is passed instead of exiting with status 2.
- **Detector syntax error fixed**: the Oh My Posh `if` block closed with
  `done` instead of `fi`; the dead Oh My Posh path was removed with the
  local-only runtime restriction.
- **Manual installation note**: the README continues to state explicitly that
  the Bash integration is installed separately via **Set up in terminal** and
  explicit `y` confirmation, so the marketplace `manual-setup` catalog note
  remains accurate.
- **Panel reliability and design**: fixed QML property types, color overloads,
  null-safe hint bindings and Escape focus handling. The panel now has a
  clearer status/palette summary, one state-aware primary action, readable
  two-column controls and quieter hints; enable/pause labels now follow the
   latest snapshot. Added offline AI regression tests and expanded the existing
   Qt render suite with state-aware primary-action and palette checks.

## 0.5.0 — 2026-11-24 (Omarchy Chroma Studio)

- **Rebrand**: Command Chroma → Omarchy Chroma Studio — a complete Styling Centre for Omarchy
- **Chroma Stylist (AI)**: Local AI runtime detection (OpenCode, Codex, Claude Code, Oh My Posh, Ollama, LM Studio, Antigravity) with interactive prompt interface; specialized skill for generating themes, configs, plugins, highlighting rules, lessons
- **Knowunity-style Library**: Learn tab in ControlView with searchable, taggable lessons (L01–L07) covering setup, config, theming, parser rules, plugin scaffolding, AI Stylist usage, debugging
- **New README**: Full lesson book format with architecture diagram, screenshots, three-pillar design (Highlighting, Lessons, Stylist), privacy guarantees
- **New scripts**: detect-local-ai.sh, ai-stylist-prompt.md, chroma-ai-agent.py, chroma-ai wrapper
- **ControlView**: Added "AI Stylist" and "Learn / Library" actions; emphasized AI button; Escape closes Legend/Learn views
- **Backend**: Added "ai" action support; launches AI Stylist terminal via chroma-control
- **Manifest**: Updated name to "Omarchy Chroma Studio", displayName "Chroma Studio", version 0.5.0
- **Test fix**: test_theme.bash now sets XDG_STATE_HOME for proper temp directory isolation

## Marketplace listing — 2026-09-29

- [Maintainer approval](https://github.com/omacom/omarchy-plugin-marketplace/issues/8501#issuecomment-5889406917)
  and [publication](https://github.com/omacom/omarchy-plugin-marketplace/issues/8501#issuecomment-5889554687)
  apply to the exact 0.4.3 snapshot `7b04ed1ce21ade3ac75d7aad483b3d99f0c38d0d`.
  The earlier pending-admission notes below describe their historical snapshots.

## 0.4.3 — 2026-09-29

- Limited the pinned ble.sh archive to 8 MiB while downloading. curl rejects
  oversized responses, and a bounded output pipe protects even older curl
  versions or responses without Content-Length. The checksum still validates
  the complete archive before extraction; failed downloads leave the live
  installation and `.bashrc` untouched. Tested an oversized streaming response.
- Documented how to disable Omarchy's Starship blank line above the first
  terminal prompt without changing unrelated user settings in the installer.

## 0.4.2 — 2026-09-29

- Bounded the control panel helper's combined stdout and stderr to 64 KiB
  while reading, including palette inspection of executable user configuration.
  A noisy or looping helper is stopped with a clear error instead of filling
  the bridge's memory before the timeout. Added stdout/stderr flood regressions.

## 0.4.1 — 2026-09-19

- Removed mutable-branch fetches from both shipped installers. Setup validates
  and installs a local snapshot; standalone installation requires local sources.
  ZIP snapshots have no Git metadata; Git-managed installs use Omarchy plugin add.
- Enter accepts multiline buffers in Emacs and Vi modes, with normal unfinished
  command continuation in Emacs/Vi insert. `CHROMA_ENTER_ACCEPT=0` preserves
  upstream or custom bindings. Bracketed paste and speed detection stay intact.
- Added live MULTILINE/paste diagnostics and documented Ctrl+C recovery, safe
  pasting, opt-out and snapshot updates.
- Added installer no-fetch regressions and actual ble.sh PTY input tests,
  including delayed keymaps, opt-out, cancellation and diagnostic side effects.
- Made configuration regression assertions fail the suite immediately.

## 0.4.0 — 2026-09-10 (Command Chroma plugin development)

- Prepared publication on main with the standard Omarchy add command, a main
  ZIP bootstrap and a documented transition for existing development checkouts.
- Added verified terminal captures in Catppuccin, Vantablack and White, clearly
  labelled Qt dashboard examples, root Marketplace preview and a sourced review.
- Prepared a Marketplace request with native-device limitations disclosed;
  owner checklist/text approval and Marketplace admission were pending then.
- Moved the first-run installer entirely into the terminal, in English, using
  Omarchy's `ttfx` screensaver engine (original `tte` fallback) for the Chroma logo.
- Added review, explicit terminal consent, real progress, visible errors, safe
  preview mode, no-motion/no-color options, narrow-layout and static fallbacks.
- Removed the superseded QML setup wizard; the panel now opens the terminal
  without granting Bash consent or tying the installer to the panel's lifetime.
- Added a short colored `./setup` bootstrap for testing the non-default branch
  (superseded by the local-source bootstrap in 0.4.1);
  it creates a validated Git checkout, then interactively continues to a separate
  Bash review in the same terminal. `--yes` alone still confirms only the widget.
- Added an Omarchy Quattro bar-widget manifest, terminal icon and native panel.
- Added opt-in setup/update, enable/disable for new shells, theme refresh,
  isolated Doctor, color legend and separate Bash removal.
- Added pre-change `.bashrc` backups, serialized mutations, argument-based
  process launching, timeouts and machine-readable errors.
- Kept existing `omarchy-chroma` paths and the `chroma` command for compatibility.
- Made the `.bashrc` loader tolerate a missing installation and honor a pause flag.
- Added XDG-aware theme discovery and a next-prompt reload request token.
- Added offline lifecycle, real terminal/PTY, pinned-ttfx and Qt control-view tests,
  plus actual xterm screenshots in CI; the installer suite
  now fails immediately when an assertion fails.
- Marketplace submission and native Omarchy/Wayland acceptance remain separate
  release gates; adding the widget never silently sets up Bash.

## 0.3.0 — 2026-09-09

- Add `chroma explain` for inspecting token categories and source ranges
  without executing the command.
- Distinguish command lookups such as `command -v rm` from execution, keep
  render spans ordered, and understand option-bearing `env`, `exec`, `time`,
  `nice`, `stdbuf`, `ionice`, `taskset`, and `chrt` wrappers.
- Recognize forced Git pushes, forced branch deletion, power-state actions,
  additional disk tools, Pipx actions, and modern Nix subcommands.
- Validate user toggles, arrays, styles, and contrast values; expose any
  recoveries through the expanded `chroma doctor` report.
- Make theme reload failures actionable and include every semantic category in
  the interactive legend.
- Stage and atomically activate installations, preserve symlinked `.bashrc`
  files, detect system ble.sh under `/usr/local`, and require Git only when a
  repository clone is actually needed.
- Prevent malformed loader markers from deleting unrelated `.bashrc` content
  during an update or uninstall, while normalizing duplicate complete blocks.
- Expand regression coverage for parsing, config recovery, theme reload,
  rollback, loader-marker corruption, and symlink-safe lifecycle operations.
- Pin the GitHub Actions checkout step to a reviewed commit.

## 0.2.1 — 2026-09-05

- Resolve the installation directory with Bash built-ins so Omarchy's
  output-producing `cd`/`zd` alias cannot corrupt `CHROMA_ROOT` at startup.
- Validate the installation before sourcing modules, reducing a partial
  install to one actionable error instead of a cascade of shell messages.
- Disable ble.sh's red parse/argument backgrounds and `[ble: exit N]` marker
  by default while preserving Chroma's semantic danger highlighting.
- Reproduce the stock Omarchy alias in the real pseudo-terminal integration
  test and assert silent startup, registered rendering, and neutral error faces.

## 0.2.0 — 2026-09-05

- Follow Omarchy's active semantic `colors.toml` on shell start and after theme
  switches.
- Emit theme-native 24-bit foreground colors and lift faint palette entries to
  a default minimum contrast ratio of 5.5:1.
- Preserve explicit user style overrides and add `chroma reload` plus expanded
  theme diagnostics.
- Keep automatic ghost-text suggestions disabled while preserving Tab
  completion.
- Audit every bundled Omarchy theme at pinned commit
  `493067741e081c3b09082da6bfd51e99ec24ef00`.
- Verify real `ble.sh` RGB/ANSI output in Vantablack and White pseudo-terminals,
  in addition to parser, installer, and ShellCheck tests.

## 0.1.1 — 2026-09-05

- Disable automatic ghost-text suggestions by default while preserving Tab completion.
- Extend `chroma doctor` to verify that the semantic render layer is registered.
- Exercise the complete loader and suggestion setting in the real `ble.sh` integration test.

## 0.1.0 — 2026-09-04

- Initial semantic highlighting layer for Omarchy's Bash shell.
- Package, removal, danger, privilege, system, Git, network, container, build, navigation, inspection, search, and editor categories.
- Wrapper awareness for `sudo`, `doas`, `env`, `command`, `timeout`, and related commands.
- Safe user-local installer with pinned, checksummed `ble.sh` dependency.
- Idempotent install/update, config preservation, diagnostics, and clean uninstall.
- Parser, installer, ShellCheck, and real `ble.sh` render tests.
