# Omarchy Chroma Studio

**A complete Styling Centre for the entire Omarchy system.**

Not just a plugin — a learning platform, a theme laboratory, and your personal AI stylist. Chroma teaches you how to customize Omarchy, doesn't just throw a plugin interface at you.

---

## Quick Start

```bash
# Via Omarchy Plugin Manager (recommended)
omarchy plugin add https://github.com/itsVoid-TV/Omarchy-Chroma.git --enable

# Or standalone (no Omarchy widget needed)
git clone https://github.com/itsVoid-TV/Omarchy-Chroma.git
cd Omarchy-Chroma
chmod +x install.sh
bash install.sh
```

Click the **Chroma icon** in your bar → **Set up in terminal** → follow the animated English installer. Open a new Bash terminal and run `chroma doctor`.

---

## What You Get

| Component | Purpose |
|-----------|---------|
| **Semantic Bash Highlighting** | Colors commands by *what they do* (install=yellow, remove=red, danger=bright red+underline, git=purple, network=cyan, containers=blue, build=green, navigate=blue-green, inspect/search/editors=variants) |
| **Theme-Aware Contrast** | Follows your active Omarchy `colors.toml`, lifts faint colors to **≥5.5:1** contrast automatically |
| **Native Control Panel** | Qt/Quickshell dashboard in your bar: status, theme info, contrast, Doctor, Legend, Enable/Disable, Reload, Uninstall |
| **Interactive Lessons** | Step-by-step guides built into the README and the **Learn** tab — from "Install your first theme" to "Build a custom plugin" |
| **Searchable Lesson Library** | The bundled lesson model with full text, search, tag filters, a detail view, an empty state and a "next lesson" suggestion — right in the dashboard |
| **Local Progress & i18n** | Lesson completion is stored under `~/.local/state/omarchy-chroma/` and survives updates; panel text comes from bundled `i18n/en.json` / `i18n/de.json` catalogs |
| **🎨 Chroma Stylist (AI)** | Uses an installed OpenCode CLI (after explicit consent once per Stylist session because its provider may be remote) or verified local runtimes (Ollama, LM Studio, loopback OpenAI-compatible endpoints) and opens a prompt interface. A specialized Stylist prompt helps **generate themes, write configs, craft plugins, debug highlighting rules** — local runtimes stay on loopback; Chroma handles no API keys or telemetry |

---

## Screenshots

### English Terminal Installer (animated, safe preview mode)

![Terminal Installer](docs/images/installer-terminal-preview.png)

*Run `./setup --preview` to reproduce this exact capture.*

### Live Semantic Highlighting (Catppuccin theme)

![Catppuccin Highlighting](docs/images/highlighting-catppuccin.png)

*Real Bash + pinned ble.sh, typed live. `chroma legend` output shown above.*

<details>
<summary>Monochrome theme stress tests</summary>

![Vantablack](docs/images/highlighting-vantablack.png) ![White](docs/images/highlighting-white.png)

*Managed foregrounds meet 5.5:1; ble.sh syntax (URLs, etc.) uses its own styles.*
</details>

### Control Panel (Qt ControlView, Catppuccin Mocha snapshot)

![Dashboard Dark](docs/images/dashboard-dark-preview.png)

*Also available: [Light](docs/images/dashboard-light-preview.png) · [First Run](docs/images/dashboard-first-run-preview.png) — the dark panel and Learn views below use the installed 0.6.0 Catppuccin Mocha snapshot in an isolated Qt test host; Light/First Run are fixture renders. Provenance: [docs/images/README.md](docs/images/README.md).*

### Learn & library

Search across titles, tags, summaries and lesson bodies; filter by tag; see the next lesson at a glance. Progress and dismissed hints persist locally.

![Learn & Library](docs/images/learn-library-preview.png)

Opening a lesson from anywhere in the scrolled list reveals the full detail view, and **Back to list** restores your previous scroll position.

![Lesson Detail](docs/images/learn-lesson-preview.png)

### Native Omarchy Desktop

The ControlView renders above run in an isolated Qt 6 test host with the installed Catppuccin Mocha snapshot (dark, Learn list and lesson detail) or with 0.6.0 fixture data (Light, First Run), so none of them are native Omarchy desktop captures. A privacy-safe native Omarchy desktop capture is still tracked in [docs/images/README.md](docs/images/README.md).

---

## Architecture Overview

```
┌─────────────────────────────────────────────────────────────┐
│                    OMARCHY CHROMA STUDIO                    │
├─────────────────────────────────────────────────────────────┤
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────────┐  │
│  │  SEMANTIC    │  │   THEME      │  │   CHROMA         │  │
│  │  HIGHLIGHT   │  │   ENGINE     │  │   STYLIST (AI)   │  │
│  │  (Bash/ble)  │  │  (awk/ble)   │  │  (local runtime) │  │
│  └──────┬───────┘  └──────┬───────┘  └────────┬─────────┘  │
│         │                 │                     │           │
│         ▼                 ▼                     ▼           │
│  ┌──────────────────────────────────────────────────────┐  │
│  │              CONTROL PANEL (Qt/Quickshell)           │  │
│  │  Status · Theme · Contrast · Doctor · Legend · Learn │  │
│  │  Enable/Disable · Reload · Uninstall · Stylist       │  │
│  └──────────────────────────────────────────────────────┘  │
│                          │                                  │
│         ┌────────────────┼────────────────┐                │
│         ▼                ▼                ▼                │
│  ┌──────────┐     ┌──────────┐     ┌──────────┐           │
│  │  LESSONS │     │  LIBRARY │     │  SNIPPETS│           │
│  │  (Learn) │     │          │     │ (Quick)  │           │
│  └──────────┘     └──────────┘     └──────────┘           │
└─────────────────────────────────────────────────────────────┘
```

---

## The Three Pillars

### 1. Semantic Command Highlighting (The Core)

Chroma colors what a command **does** while you type — not just syntax.

| Category | Color | Examples |
|----------|-------|----------|
| **Install / Update** | Yellow, bold | `pacman -Syu`, `flatpak install`, `npm install` |
| **Remove** | Coral red, bold | `pacman -Rns`, `flatpak uninstall`, `docker rm` |
| **Dangerous** | Bright red, bold, **underlined** | `rm`, `dd`, `mkfs`, `git reset --hard`, forced pushes |
| **Privileged** | Orange, bold | `sudo`, `doas`, `pkexec` |
| **System** | Amber | `systemctl`, `mount`, `chmod` |
| **Git / VCS** | Purple, bold | `git`, `gh`, `lazygit` |
| **Network** | Cyan | `curl`, `wget`, `ssh`, `rsync` |
| **Containers** | Blue | `docker`, `podman`, `kubectl` |
| **Build / Runtime** | Green | `make`, `cargo`, `go`, `node` |
| **Navigate / Inspect / Search / Editors** | Blue-green variants | `cd`, `bat`, `rg`, `nvim` |

**Wrapper-aware:** `sudo env LANG=C pacman -Syu firefox && git status` → `sudo` (orange) + `pacman -Syu` (yellow) + `git status` (purple).

**Commands:** `chroma legend`, `chroma doctor`, `chroma explain 'cmd'`, `chroma ai`, `chroma reload`, `chroma version`.

**Parser guarantees:** `"$(...)"` inside double quotes *is* classified (single-quoted text stays data), heredoc bodies are never treated as commands, `CHROMA_EXTRA_*_COMMANDS` match case-insensitively, and shell interpreters (`bash -c …`) are marked without Chroma interpreting their script text.

---

### 2. Lessons & Library (The Learning Layer)

**GitHub README = Lesson Book** — every major feature has a "Lesson" section with prerequisites, steps, verification, and troubleshooting.

**Searchable library** (in the Control Panel's **Learn** tab):
- Lessons come from the bundled `ui/Lessons.js` model with full text, not just a title list
- **Search** across title, id, tags, summary and body; **tag filters** from the model itself
- **Detail view** with the full lesson and a completion toggle per lesson
- **Empty state** when a search matches nothing, plus a "next lesson" suggestion
- **Local progress** in `~/.local/state/omarchy-chroma/library.json` (schema-versioned, corruption-tolerant, atomic) that survives plugin updates
- **Localised UI** through Omarchy's own `Commons.Translations` with `i18n/en.json` and `i18n/de.json`
- **Offline-first** — bundled with the plugin, works without internet

**Example Lessons:**
- `L01` Install & verify Chroma
- `L02` Read & write `config.bash` (custom styles, extra commands)
- `L03` Build a custom Omarchy theme (colors.toml + theme.name)
- `L04` Write a semantic highlight rule for your CLI tool
- `L05` Create an Omarchy plugin from scratch
- `L06` Use the Chroma Stylist to generate a theme
- `L07` Debug highlighting with `chroma doctor` / `chroma explain`

---

### 3. 🎨 Chroma Stylist — AI Theme Engineer

**Runtime selection:** Chroma prefers an installed `opencode` CLI and otherwise checks verified loopback runtimes:

| Runtime | Detection | Network behavior |
|---------|-----------|------------------|
| **OpenCode** | `opencode` executable on `PATH` | Delegates the Stylist prompt + request to `opencode run --agent plan` **only after Chroma prints a warning and asks for explicit `y` consent once per Stylist session**, because OpenCode's configured provider may be a remote/cloud service. That consent also covers follow-up messages sent in the same OpenCode session until you exit; declining sends nothing. |
| **Ollama** | local API on `127.0.0.1:11434` with a model | Loopback only (fully local; e.g. llama3.2, qwen2.5-coder) |
| **LM Studio** | local API on `127.0.0.1:1234` with a model | Loopback only |
| **OpenAI-compatible** | local API on `127.0.0.1:8080` with a model | Loopback only (vLLM/llama.cpp-style server) |

Set `CHROMA_AI_RUNTIME=local` to skip OpenCode and use loopback runtimes only, or `CHROMA_AI_RUNTIME=opencode` to require OpenCode. Export it in the environment that starts the agent (your shell before running `chroma ai`, or the session/QuickShell environment for the panel button). Unset or `auto` uses the default preference order; any other value is rejected with exit status 2.

**Other knobs:** `CHROMA_AI_MODEL` pins a model instead of auto-picking one, `CHROMA_AI_TIMEOUT` bounds model and command calls in seconds (validated), and `chroma-ai --models` (or `chroma ai --models`) lists what a verified loopback runtime currently offers.

**How changes are applied:**
- **Structured proposals (preferred):** a model may answer with a fenced JSON block (`kind` plus a `files` list). Chroma validates every path (must resolve inside `$HOME`, symlinks refused), the size (≤12 files, ≤64 KiB each), the `colors.toml` shape and the raw foreground/background contrast, then prints a unified diff, keeps a backup under `~/.local/state/omarchy-chroma/backups/` and writes **only after an explicit `y`**. Set `CHROMA_AI_JSON=1` to ask local runtimes for the JSON schema directly.
- **Command suggestions:** proposed commands are parsed with `shlex` and run **as argv, never through a shell**, with a timeout, a 64 KiB combined output cap and process-group kill. A suggestion that needs shell features (`|`, `>`, `$…`) is refused with an explanation so you can run it yourself.
- **OpenCode:** Chroma runs `opencode run --agent plan --format json` and reads the session ID and reply text from its events, so interactive follow-ups continue the session it created. `--auto` is never used and OpenCode's reply is **never executed automatically** — review it and run anything you want yourself.

**No runtime?** Configure [OpenCode](https://opencode.ai) with a model, or install [Ollama](https://ollama.com) / [LM Studio](https://lmstudio.ai) and load a model:
```bash
ollama pull qwen2.5-coder:7b
ollama serve
```

**What the Stylist can do (via specialized Stylist prompt):**
- 🎨 **Generate complete Omarchy themes** (`colors.toml` + `theme.name`) from a description ("warm sunset, high contrast, catppuccin-inspired")
- ⚙️ **Write `config.bash`** with custom `CHROMA_STYLES`, extra command arrays, tuned contrast
- 🔌 **Scaffold Omarchy plugins** (manifest.json, BarWidget.qml, install.sh, Backend.qml, Model.js)
- 🐛 **Debug highlighting rules** — paste a command, get `chroma explain` output + fix suggestions
- 📝 **Write a lesson** for the bundled lesson model (contributed with a pull request)
- 🔄 **Migrate configs** between Omarchy versions

**Privacy:** Ollama, LM Studio, and the generic OpenAI-compatible runtime talk only to verified loopback endpoints (proxy variables are ignored and HTTP redirects are refused). OpenCode is a cloud-capable CLI agent: Chroma asks for explicit consent once per Stylist session before the first `opencode run`, and that consent covers follow-up messages in the same session until exit. OpenCode then handles the prompt according to its own provider configuration, which may use hosted services. Chroma adds no telemetry and never asks for or stores API keys.

---

## Installation Details

### Omarchy Plugin (Widget + Bash)

```bash
omarchy plugin add https://github.com/itsVoid-TV/Omarchy-Chroma.git --enable
```
- Adds the **Chroma widget** to your bar (Quickshell/Qt)
- **Does not** install Bash integration automatically — click **Set up in terminal** in the panel
- The terminal installer reviews `.bashrc` changes, backs up, asks for explicit `y`
- After install: open new terminal → `chroma doctor`

### Standalone Bash (No Widget)

```bash
git clone https://github.com/itsVoid-TV/Omarchy-Chroma.git
cd Omarchy-Chroma
bash install.sh
```
- Installs `chromarchy.bash`, `lib/*`, `config/defaults.bash`, and the
  `scripts/` AI Stylist files to `~/.local/share/omarchy-chroma/`
- Adds one marked loader block to `~/.bashrc`
- Preserves existing config, symlinked `.bashrc`, downloads pinned `ble.sh` (8 MiB, SHA-256 verified) and extracts the verified archive directly instead of executing the downloaded script
- Run `chroma doctor`, `chroma legend`, `chroma ai` in a new terminal

### Safe Preview (Zero Changes)

```bash
./setup --preview
```
Shows the animated installer, sample review screen, and what *would* happen — no config reads, no downloads, no writes.

---

## Configuration

Edit `~/.config/omarchy-chroma/config.bash`:

```bash
# Custom semantic styles (always win, not adjusted by contrast guard)
CHROMA_STYLES[install]='fg=yellow,bold'
CHROMA_STYLES[danger]='fg=white,bg=red,bold,underline'

# Opt-in ble.sh ghost-text suggestions (default: off)
CHROMA_SUGGESTIONS=1

# Opt-in ble.sh red error overlays + exit marker (default: off)
CHROMA_BLE_ERROR_FEEDBACK=1

# Enter submits complete multiline (default: on)
CHROMA_ENTER_ACCEPT=1

# Theme integration & contrast target (default: on, 5.5)
CHROMA_THEME_INTEGRATION=1
CHROMA_MIN_CONTRAST=5.5

# Extend command classification
CHROMA_EXTRA_INSTALL_COMMANDS+=(my-installer)
CHROMA_EXTRA_REMOVE_COMMANDS+=(my-uninstaller)
CHROMA_EXTRA_DANGER_COMMANDS+=(my-disk-wiper)
```

**Open a new terminal after changes.** Invalid settings fall back safely and are reported by `chroma doctor`.

---

## Update / Uninstall

**Plugin (Git-managed):**
```bash
omarchy plugin update io.github.itsvoid-tv.command-chroma
# Review diff, confirm, then: Set up in terminal if Bash update reported
```

**Standalone (ZIP or Git):**
```bash
# ZIP: download fresh main.zip, extract, run bash install.sh
# Git: git pull --ff-only && bash install.sh
```

**Uninstall Bash integration:**
```bash
~/.local/share/omarchy-chroma/uninstall.sh
# Add --purge to remove user config too (ble.sh is kept)
```

**Remove widget:**
```bash
omarchy plugin remove io.github.itsvoid-tv.command-chroma
```

---

## Troubleshooting

```bash
chroma doctor
```
Should show:
- Omarchy theme, exact background color
- Worst contrast ≥ 5.500
- Valid config, healthy `.bashrc` loader
- `semantic layer: ready`, `render layer: registered`
- `red error feedback: disabled`

**Force theme refresh:**
```bash
chroma reload
```

**Stuck on old version after update:**
```bash
exec bash
```

**Input behaving oddly — clean recovery shell:**
```bash
bash --norc
# Then uninstall or comment the omarchy-chroma block in ~/.bashrc
```

**Empty line above first prompt:** Starship's `add_newline = true`. Fix in `~/.config/starship.toml`:
```toml
add_newline = false
```

---

## Design & Privacy

- Reads `~/.local/state/omarchy/current/theme/colors.toml` as **data** — never sourced/executed
- Built for Omarchy's Bash init — doesn't switch your login shell
- Semantic layer **after** `ble.sh` syntax/error highlighting
- Uses `ble.sh`'s fzf adapter — Omarchy completion/history shortcuts kept
- **No `eval`**, no subprocess per keystroke, no telemetry, no network while typing
- **No OpenAI API key needed** — deterministic local classification
- User changes stay in `~/.bashrc` / `~/.config` — `/usr/share/omarchy` never modified
- Follows Omarchy Bash config, `cd`/`zd` alias, dotfiles guidance, official `ble.sh` extension model

---

## Development

```bash
bash tests/run.bash
```

**Suite covers:**
- Semantic parsing, wrapper options, ordered render ranges, operators, quotes, redirections, comments
- Parser correctness for `"$(...)"` substitution, heredoc bodies, case-insensitive extra commands and shell interpreters, plus multibyte-offset cases
- Config recovery, atomic installation, malformed marker preservation, symlinked `.bashrc`
- Uninstall, ShellCheck, `omarchy-plugin-validate`, a bare-`Color.` QML guard
- **Every theme** from pinned Omarchy revision — actual RGB/ANSI render in PTYs (Vantablack + White)
- Reproduces Omarchy's output-producing `cd` alias, verifies silent startup without red overlays
- Plugin bridge: explicit consent, no-write inspection, `.bashrc` backups, idempotent setup, symlink preservation, lifecycle actions, concurrency, timeouts, palette errors, missing deps
- AI Stylist: OpenCode consent and JSON event sessions, bounded argv execution, proposal validation/diff/backup/apply, loopback-only runtime checks
- Node tests: pure UI model plus the bundled lesson model and i18n catalog consistency
- Set `CHROMA_QMLTESTRUNNER` to Qt 6 `qmltestrunner` for ControlView hints/dismiss/focus/library/dark/light/narrow tests
- Set `CHROMA_BENCH=1` (and optionally `CHROMA_BENCH_MAX_MS`) to run `tests/bench_parser.bash`

---

## Roadmap (v0.6 → v1.0)

- [x] **Chroma Stylist v2** — validated JSON file proposals (diff → backup → explicit apply), argv-only command execution, OpenCode `--format json` sessions, model/timeout options
- [x] **Searchable Library UI** — bundled lesson model with search, tag filters, detail view and empty state in the ControlView Learn tab
- [x] **Lesson Progress** — local completion tracking under XDG state, with a "next lesson" suggestion
- [ ] **Theme Gallery** — browse/install community themes from the panel
- [ ] **Plugin Scaffold** — Stylist generates complete plugin boilerplate
- [ ] **Highlighting Rule Builder** — visual rule editor in the Stylist chat
- [ ] **Multi-language Docs** — DE/ES/FR/JA translations for lessons (panel i18n ships `en`/`de` today)
- [ ] **Native Wayland/Omarchy Smoke Test** — CI on real hardware

---

## License

MIT. `ble.sh` is a separate BSD-3-Clause dependency and is not vendored.

---

## Credits

- **Omarchy** by [@basecamp](https://github.com/omacom/omarchy) — the opinionated Arch Linux experience
- **ble.sh** by [@akinomyoga](https://github.com/akinomyoga/ble.sh) — the Bash line editor that makes this possible
- **ttfx** by [@omacom](https://github.com/omacom/ttfx) — the text animation engine
- **Quickshell** — the Qt/QML shell powering Omarchy's bar
- **Community themes & feedback** — you know who you are

---

**Made with ☕ and 🎨 by [@itsVoid-TV](https://github.com/itsVoid-TV)**

*Omarchy Chroma Studio — because your terminal deserves a stylist.*
