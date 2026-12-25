# Screenshot guide

The gallery includes real terminal captures and actual Qt ControlView renders.
No image-generation model or painted terminal mockup was used. The installer and
terminal-highlighting PNGs are copied byte-for-byte from the corresponding
GitHub Actions artifacts. The ControlView previews were refreshed on 2026-12-24
at the 0.6.0 base: the dark panel and Learn captures come from the ControlView
with the unreleased lesson-reveal fix applied, running in an isolated
Qt 6.12.1 XWayland test host with the installed Catppuccin Mocha snapshot,
while the light and first-run panels are Qt 6.12.1 offscreen renders with
fixture data. The dashboard views are visually identical to 0.6.0; only the
Learn captures depend on the unreleased fix.

## Included images

| File | What it actually shows | Source |
| --- | --- | --- |
| `installer-terminal-preview.png` | xterm/Xvfb, after the real ttfx intro, in read-only preview mode | [CI 34593647649](https://github.com/itsVoid-TV/Omarchy-Chroma/actions/runs/34593647649), commit `2f6bdb2cb7eade224a8f28499c77ddcb7f4e8429` |
| `highlighting-catppuccin.png` | Real Bash/ble.sh editing with Omarchy's colorful Catppuccin palette | [CI 34716371852](https://github.com/itsVoid-TV/Omarchy-Chroma/actions/runs/34716371852), commit `35df92190422b240573956ca314b45f126ae654f` |
| `highlighting-vantablack.png` | Real Bash/ble.sh editing on the black theme fixture | [CI 34716085992](https://github.com/itsVoid-TV/Omarchy-Chroma/actions/runs/34716085992), commit `55ec7307d178e9bd462772f95339e40f3771d222` |
| `highlighting-white.png` | Real Bash/ble.sh editing on the white theme fixture | Same run as Vantablack |
| `dashboard-dark-preview.png` | Shipped 0.6.0 Qt ControlView with the installed Catppuccin Mocha snapshot in the isolated XWayland test host (600×700 card crop) | Local capture 2026-12-24 |
| `dashboard-light-preview.png` | Shipped 0.6.0 Qt ControlView with light fixture data and a disabled/paused state | Qt 6.12.1 offscreen render with fixture data, 2026-12-24 |
| `dashboard-first-run-preview.png` | Shipped 0.6.0 Qt ControlView before installation, with fixture data | Qt 6.12.1 offscreen render with fixture data, 2026-12-24 |
| `learn-library-preview.png` | Learn & library list — 0.6.0 base with the unreleased lesson-reveal fix — after returning from a lesson opened via a hint, with search, tags and lesson cards visible (600×700 card crop) | Isolated XWayland test host with installed Catppuccin Mocha snapshot, 2026-12-24 |
| `learn-lesson-preview.png` | Lesson detail view (L07) — 0.6.0 base with the unreleased lesson-reveal fix — revealed from the scrolled lesson list (600×700 card crop) | Same test host and snapshot, 2026-12-24 |
| `../../preview.png` | Exact copy of the installer capture for the Marketplace's root preview slot | Same bytes as `installer-terminal-preview.png` |

Terminal captures have no user startup files or history. The example is typed
into the actual line editor without Return; no package, network, Git or removal
command in that example is executed. `chroma legend` is actual Chroma output.
The Qt light/first-run values are fixtures, not measurements of a real desktop;
the dark and Learn previews use the installed Catppuccin Mocha snapshot but are
still isolated-host Qt renders, not native Omarchy desktop captures.

The Catppuccin fixture is copied from [Omarchy's palette at the pinned theme
commit](https://github.com/omacom/omarchy/blob/493067741e081c3b09082da6bfd51e99ec24ef00/themes/catppuccin/colors.toml).
Black and white fixtures intentionally preserve their monochrome appearance.

## Still needed: one native Omarchy desktop image

Save an actual on-device capture as **`docs/images/omarchy-desktop.webp`**:

1. Install/update Chroma and complete **Set up in terminal**.
2. Open a new Bash terminal and check `chroma doctor`.
3. Open the Chroma dashboard from its icon in the Omarchy bar.
4. Capture the bar icon and open dashboard together. Keep the theme name and
   contrast/status visible, with enough surrounding desktop to show placement.
5. Hide notifications and personal paths; aim for readable text around 1280×720.

Add `docs/images/omarchy-desktop.webp` to the root README's **Native Omarchy
Desktop** section and update its caption to name the actual Omarchy
version/theme. Keep the native capture separate from the Qt ControlView renders
(the old `docs/images/dashboard-placeholder.svg` is no longer displayed).

An additional native installer image is optional: run `./setup --preview` in
your Omarchy terminal, capture the English review after the logo animation, and
save it as `docs/images/installer.webp`. The existing real xterm screenshot already
illustrates the terminal installer itself.

The older installer/terminal SVG placeholders remain available for layout work,
but the README no longer displays them. Do not relabel Qt fixtures as native
Omarchy screenshots or mark Wayland/multi-monitor acceptance complete from PNGs.

## Reproduce the captures

```bash
xvfb-run -a python3 tests/capture_terminal.py
CHROMA_BLESH_PATH=/path/to/ble.sh xvfb-run -a python3 tests/capture_highlighting.py
```

Use the pinned ble.sh build and capture dependencies recorded in
`.github/workflows/test.yml`. The workflow runs both commands and retains the
resulting images for seven days; the reviewed gallery copies are versioned here.
