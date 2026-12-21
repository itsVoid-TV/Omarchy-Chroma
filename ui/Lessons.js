// Bundled lesson model for the Learn & library tab. Pure data and pure
// functions so there are no side effects, no shell commands and no network
// access. Also loadable from Node for offline tests.

var lessons = [
  {
    id: "L01",
    title: "Install & verify Chroma",
    tags: ["setup", "basics"],
    summary: "Run the terminal installer and verify with chroma doctor.",
    body: "Install the Bash integration from the panel's Set up in terminal button " +
      "or with ./setup --bash. The installer reviews every change, backs up .bashrc " +
      "first and asks for an explicit y. Open a new Bash terminal and run chroma " +
      "doctor; it reports the Bash and ble.sh versions, the semantic layer, the theme " +
      "colors and the .bashrc loader. A healthy install prints 'semantic layer ready' " +
      "and no configuration warnings."
  },
  {
    id: "L02",
    title: "Read & write config.bash",
    tags: ["config", "styles"],
    summary: "Customize CHROMA_STYLES, extra commands and the contrast target.",
    body: "User settings live in ~/.config/omarchy-chroma/config.bash and are sourced " +
      "on every interactive shell start. Override any semantic style with " +
      "CHROMA_STYLES[category]='fg=#hex,bold,underline'; explicit styles always win and " +
      "are never adjusted by the contrast guard. Extend classification with " +
      "CHROMA_EXTRA_INSTALL_COMMANDS, CHROMA_EXTRA_REMOVE_COMMANDS or " +
      "CHROMA_EXTRA_DANGER_COMMANDS (entries are matched case-insensitively). Tune the " +
      "contrast target with CHROMA_MIN_CONTRAST between 3 and 21. Open a new terminal " +
      "after editing; chroma doctor reports any setting it had to fall back."
  },
  {
    id: "L03",
    title: "Build a custom Omarchy theme",
    tags: ["theme", "colors.toml"],
    summary: "Create colors.toml plus theme.name with proper contrast.",
    body: "Place a theme under ~/.config/omarchy/themes/<name>/ with colors.toml and " +
      "theme.name. Chroma reads background, foreground and color1-15 (or the named " +
      "red/green/yellow/blue/magenta/cyan/orange/accent aliases), detects light or dark " +
      "from the background luminance, then lifts any faint foreground toward black or " +
      "white until it reaches CHROMA_MIN_CONTRAST. Switch with omarchy theme-set <name>; " +
      "Chroma refreshes at the next prompt. Run chroma doctor and compare the worst " +
      "contrast against the minimum."
  },
  {
    id: "L04",
    title: "Write a semantic highlight rule",
    tags: ["parser", "advanced"],
    summary: "Extend lib/parser.bash for your own CLI tools.",
    body: "Chromarchy::classify_executable matches an executable by base name and then " +
      "looks at its subcommand; wrapper-aware resolution already understands sudo, env, " +
      "command, exec, time, timeout, nice, stdbuf, xargs and find -exec. For a personal " +
      "tool, prefer the config arrays instead of editing the parser: add the binary to " +
      "CHROMA_EXTRA_DANGER_COMMANDS, CHROMA_EXTRA_REMOVE_COMMANDS or " +
      "CHROMA_EXTRA_INSTALL_COMMANDS. Check the result without running anything with " +
      "chroma explain 'your command'."
  },
  {
    id: "L05",
    title: "Create an Omarchy plugin",
    tags: ["plugin", "qml", "bash"],
    summary: "Scaffold manifest.json, BarWidget, Backend and install.sh.",
    body: "An Omarchy plugin starts with manifest.json (id, version, kinds, entryPoints) " +
      "and a BarWidget.qml that derives from the shell's Ui.BarWidget. Keep logic in a " +
      "Backend item that runs fixed-argv helpers, never shell strings built from user " +
      "input. Add a separate install.sh for anything that touches the user's shell, with " +
      "a review step, a backup and explicit consent. Validate with omarchy plugin " +
      "validate and rescan with omarchy-shell shell rescanPlugins."
  },
  {
    id: "L06",
    title: "Use the Chroma Stylist (AI)",
    tags: ["ai", "stylist", "opencode", "ollama", "lmstudio"],
    summary: "Generate themes, configs and plugins with OpenCode or local AI.",
    body: "The Stylist prefers an installed opencode CLI and otherwise uses verified " +
      "loopback runtimes (Ollama on 127.0.0.1:11434, LM Studio on 127.0.0.1:1234, or a " +
      "local OpenAI-compatible server). Because OpenCode's provider may be remote, Chroma " +
      "prints a warning and requires explicit y consent once per Stylist session before " +
      "sending anything. Set CHROMA_AI_RUNTIME=local to stay on loopback. Proposals are " +
      "shown as a diff with a backup before an explicit y applies them; text-only replies " +
      "are never executed automatically."
  },
  {
    id: "L07",
    title: "Debug with chroma doctor/explain",
    tags: ["debug", "doctor"],
    summary: "Diagnose highlighting, theme and config issues.",
    body: "Use chroma explain 'cmd' to see which tokens get which category and why, " +
      "without executing the command. Use chroma doctor for the live environment: Bash " +
      "and ble.sh versions, whether the selection layer is registered, pending keymap " +
      "loads, theme colors, the worst contrast and every configuration recovery. If a " +
      "theme change does not appear, run chroma reload; loaded shells pick the update up " +
      "at their next prompt."
  }
];

function all() {
  return lessons;
}

function normalize(value) {
  return String(value === undefined || value === null ? "" : value).toLowerCase();
}

// A lesson matches when the query appears in its id, title, summary, tags or
// body, and (when a tag is set) the lesson carries that tag.
function matches(lesson, query, tag) {
  if (tag && lesson.tags.indexOf(tag) < 0) return false;
  var needle = normalize(query).trim();
  if (!needle) return true;
  var haystack = normalize(lesson.id + " " + lesson.title + " " + lesson.summary + " " +
    lesson.tags.join(" ") + " " + lesson.body);
  return haystack.indexOf(needle) >= 0;
}

function filter(query, tag) {
  var out = [];
  for (var i = 0; i < lessons.length; i++) {
    if (matches(lessons[i], query, tag)) out.push(lessons[i]);
  }
  return out;
}

function tagList() {
  var seen = [];
  for (var i = 0; i < lessons.length; i++) {
    var tags = lessons[i].tags;
    for (var j = 0; j < tags.length; j++) {
      if (seen.indexOf(tags[j]) < 0) seen.push(tags[j]);
    }
  }
  return seen;
}

function byId(id) {
  for (var i = 0; i < lessons.length; i++) {
    if (lessons[i].id === id) return lessons[i];
  }
  return null;
}

function isComplete(id, completed) {
  return Array.isArray(completed) && completed.indexOf(id) >= 0;
}

function nextIncomplete(completed) {
  for (var i = 0; i < lessons.length; i++) {
    if (!isComplete(lessons[i].id, completed)) return lessons[i];
  }
  return null;
}

function completedCount(completed) {
  var count = 0;
  for (var i = 0; i < lessons.length; i++) {
    if (isComplete(lessons[i].id, completed)) count++;
  }
  return count;
}

// Node/offline tests import this module directly; QML ignores the guard.
if (typeof module !== "undefined") module.exports = {
  all: all, matches: matches, filter: filter, tagList: tagList, byId: byId,
  isComplete: isComplete, nextIncomplete: nextIncomplete, completedCount: completedCount
};
