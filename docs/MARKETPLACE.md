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
