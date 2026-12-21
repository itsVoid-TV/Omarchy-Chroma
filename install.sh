#!/usr/bin/env bash
set -euo pipefail

readonly BLESH_URL='https://github.com/akinomyoga/ble.sh/releases/download/nightly/ble-nightly-20260818%2B63c23e9.tar.xz'
readonly BLESH_SHA256='f033df78cbe6017b2bc8286852f9e4edd18fbddf0025faf19967726e06577189'
readonly BLESH_MAX_BYTES=$((8 * 1024 * 1024))
readonly START_MARKER='# >>> omarchy-chroma >>>'
readonly END_MARKER='# <<< omarchy-chroma <<<'

data_home=${XDG_DATA_HOME:-$HOME/.local/share}
config_home=${XDG_CONFIG_HOME:-$HOME/.config}
install_dir=$data_home/omarchy-chroma
bashrc=${CHROMA_BASHRC:-$HOME/.bashrc}
source_dir=
temp_dir=
stage_dir=
bashrc_temp=
backup_dir=
blesh_backup=

cleanup() {
  [[ ! ${temp_dir:-} || ! -d $temp_dir ]] || rm -rf -- "$temp_dir"
  [[ ! ${stage_dir:-} || ! -d $stage_dir ]] || rm -rf -- "$stage_dir"
  [[ ! ${bashrc_temp:-} || ! -e $bashrc_temp ]] || rm -f -- "$bashrc_temp"
  [[ ! ${blesh_backup:-} || ! -d $blesh_backup ]] || rm -rf -- "$blesh_backup"
  if [[ ${backup_dir:-} && -e $backup_dir/omarchy-chroma ]]; then
    printf 'Omarchy Chroma: previous installation preserved at %s\n' \
      "$backup_dir/omarchy-chroma" >&2
  elif [[ ${backup_dir:-} && -d $backup_dir ]]; then
    rmdir -- "$backup_dir" 2>/dev/null || true
  fi
}
trap cleanup EXIT

say() { printf 'Omarchy Chroma: %s\n' "$*"; }
die() { printf 'Omarchy Chroma: error: %s\n' "$*" >&2; exit 1; }

blesh_available() {
  [[ -r $data_home/blesh/ble.sh ||
     -r /usr/share/blesh/ble.sh ||
     -r /usr/local/share/blesh/ble.sh ]]
}

prepare_bashrc() {
  local bashrc_dir start_count end_count
  bashrc_dir=$(dirname -- "$bashrc")
  mkdir -p -- "$bashrc_dir"

  if [[ -L $bashrc ]]; then
    command -v readlink >/dev/null || die 'readlink is required for a symlinked .bashrc'
    bashrc=$(readlink -f -- "$bashrc") || die "could not resolve symlink: $bashrc"
    bashrc_dir=$(dirname -- "$bashrc")
  fi
  [[ ! -e $bashrc || -f $bashrc ]] || die "not a regular file: $bashrc"

  bashrc_temp=$(mktemp "$bashrc_dir/.omarchy-chroma-bashrc.XXXXXXXX")
  if [[ -f $bashrc ]]; then
    start_count=$(grep -Fxc "$START_MARKER" "$bashrc" || true)
    end_count=$(grep -Fxc "$END_MARKER" "$bashrc" || true)
    if [[ $start_count != "$end_count" ]]; then
      say 'warning: unmatched Chroma marker in .bashrc was preserved.'
    fi
    # Buffer marked sections until their closing marker appears. A malformed,
    # unterminated section is emitted unchanged instead of swallowing user data.
    awk -v start="$START_MARKER" -v end="$END_MARKER" '
      $0 == start {
        if (inside) printf "%s", buffered
        inside=1
        buffered=$0 ORS
        next
      }
      inside && $0 == end { inside=0; buffered=""; next }
      inside              { buffered=buffered $0 ORS; next }
      { print }
      END { if (inside) printf "%s", buffered }
    ' "$bashrc" > "$bashrc_temp"
    chmod --reference="$bashrc" "$bashrc_temp" 2>/dev/null || chmod 0644 "$bashrc_temp"
  else
    chmod 0644 "$bashrc_temp"
  fi

  if [[ -s $bashrc_temp ]] && [[ $(tail -n 1 -- "$bashrc_temp") ]]; then
    printf '\n' >> "$bashrc_temp"
  fi
  {
    printf '%s\n' "$START_MARKER"
    # shellcheck disable=SC2016 # variables must expand when a terminal starts
    printf '%s\n' 'if [[ $- == *i* && -r ${XDG_DATA_HOME:-$HOME/.local/share}/omarchy-chroma/chromarchy.bash ]]; then'
    # shellcheck disable=SC2016 # keep the loader portable between user sessions
    printf '%s\n' '  source "${XDG_DATA_HOME:-$HOME/.local/share}/omarchy-chroma/chromarchy.bash"'
    printf '%s\n' 'fi'
    printf '%s\n' "$END_MARKER"
  } >> "$bashrc_temp"
}

while (($#)); do
  case $1 in
    --source)
      (($# >= 2)) || die '--source needs a directory'
      source_dir=$2
      shift 2
      ;;
    --no-blesh)
      CHROMA_INSTALL_BLESH=0
      shift
      ;;
    --help|-h)
      printf 'Usage: install.sh [--source DIR] [--no-blesh]\n'
      exit 0
      ;;
    *) die "unknown option: $1" ;;
  esac
done

[[ ${BASH_VERSINFO[0]} -gt 4 || ${BASH_VERSINFO[0]} -eq 4 && ${BASH_VERSINFO[1]} -ge 4 ]] ||
  die 'Bash 4.4 or newer is required'

if [[ ! $source_dir ]]; then
  if [[ ${BASH_SOURCE[0]:-} ]]; then
    if ! script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" 2>/dev/null && pwd -P); then
      die 'could not resolve the local installer directory; supply --source DIR'
    fi
  else
    die 'no local installer path; run bash install.sh from a reviewed checkout, or supply --source DIR'
  fi
  source_dir=$script_dir
fi

for required_file in \
  chromarchy.bash \
  config/defaults.bash \
  config/config.example.bash \
  lib/parser.bash \
  lib/layer.bash \
  lib/theme.bash \
  scripts/chroma-ai-agent.py \
  scripts/chroma-ai \
  scripts/detect-local-ai.sh \
  scripts/ai-stylist-prompt.md \
  uninstall.sh; do
  [[ -r $source_dir/$required_file ]] ||
    die "invalid source directory (missing $required_file): $source_dir"
done

# Assemble a complete release beside the destination. The live installation is
# replaced only after every source file has been validated and copied.
mkdir -p -- "$data_home"
stage_dir=$(mktemp -d "$data_home/.omarchy-chroma-stage.XXXXXXXX")
staged_install=$stage_dir/omarchy-chroma
mkdir -p -- "$staged_install/config" "$staged_install/lib" "$staged_install/scripts" "$config_home/omarchy-chroma"
install -m 0644 "$source_dir/chromarchy.bash" "$staged_install/chromarchy.bash"
install -m 0644 "$source_dir/config/defaults.bash" "$staged_install/config/defaults.bash"
install -m 0644 "$source_dir/lib/parser.bash" "$staged_install/lib/parser.bash"
install -m 0644 "$source_dir/lib/layer.bash" "$staged_install/lib/layer.bash"
install -m 0644 "$source_dir/lib/theme.bash" "$staged_install/lib/theme.bash"
install -m 0644 "$source_dir/scripts/chroma-ai-agent.py" "$staged_install/scripts/chroma-ai-agent.py"
install -m 0644 "$source_dir/scripts/ai-stylist-prompt.md" "$staged_install/scripts/ai-stylist-prompt.md"
install -m 0755 "$source_dir/scripts/chroma-ai" "$staged_install/scripts/chroma-ai"
install -m 0755 "$source_dir/scripts/detect-local-ai.sh" "$staged_install/scripts/detect-local-ai.sh"
install -m 0755 "$source_dir/uninstall.sh" "$staged_install/uninstall.sh"

if [[ ! -e $config_home/omarchy-chroma/config.bash ]]; then
  install -m 0644 "$source_dir/config/config.example.bash" "$config_home/omarchy-chroma/config.bash"
fi

if [[ ${CHROMA_INSTALL_BLESH:-1} != 0 ]] && ! blesh_available; then
  command -v curl >/dev/null || die 'curl is required to install ble.sh'
  command -v head >/dev/null || die 'head is required to limit the ble.sh download'
  command -v sha256sum >/dev/null || die 'sha256sum is required to verify ble.sh'
  command -v tar >/dev/null || die 'tar is required to install ble.sh'
  [[ $temp_dir ]] || temp_dir=$(mktemp -d "${TMPDIR:-/tmp}/omarchy-chroma.XXXXXXXX")
  say 'downloading the pinned ble.sh build...'
  # curl rejects oversized responses early when it can; head also bounds disk
  # use with older curl versions and responses without Content-Length.
  if ! curl --fail --location --silent --show-error \
    --connect-timeout 15 --max-time 180 --retry 3 \
    --max-filesize "$BLESH_MAX_BYTES" "$BLESH_URL" --output - |
      head -c "$((BLESH_MAX_BYTES + 1))" > "$temp_dir/blesh.tar.xz"; then
    die 'ble.sh download failed or exceeded the 8 MiB limit'
  fi
  [[ $(wc -c < "$temp_dir/blesh.tar.xz") -le $BLESH_MAX_BYTES ]] ||
    die 'ble.sh download exceeded the 8 MiB limit'
  printf '%s  %s\n' "$BLESH_SHA256" "$temp_dir/blesh.tar.xz" | sha256sum --check --status ||
    die 'ble.sh checksum verification failed'
  mkdir -p -- "$temp_dir/blesh"
  tar --no-same-owner -xJf "$temp_dir/blesh.tar.xz" -C "$temp_dir/blesh" --strip-components=1
  [[ -f $temp_dir/blesh/ble.sh && ! -L $temp_dir/blesh/ble.sh ]] ||
    die 'ble.sh archive did not contain a regular ble.sh'
  # Install the verified, pinned archive by extracting it directly. The
  # upstream `ble.sh --install` for a nightly release only copies this same
  # extracted tree to $XDG_DATA_HOME/blesh, so there is no need to execute a
  # downloaded script. The staged tree is validated, then activated atomically
  # beside the destination, keeping any previous build until the move succeeds.
  mkdir -p -- "$data_home"
  blesh_target=$data_home/blesh
  if [[ -e $blesh_target || -L $blesh_target ]]; then
    blesh_backup=$(mktemp -d "$data_home/.blesh-backup.XXXXXXXX")
    mv -- "$blesh_target" "$blesh_backup/blesh" ||
      die 'could not stage the previous ble.sh build aside'
  fi
  if ! mv -- "$temp_dir/blesh" "$blesh_target"; then
    if [[ ${blesh_backup:-} && -e $blesh_backup/blesh ]]; then
      if ! mv -- "$blesh_backup/blesh" "$blesh_target" 2>/dev/null; then
        # Keep the previous build where it is rather than deleting it in cleanup.
        printf 'Omarchy Chroma: previous ble.sh build kept at %s\n' "$blesh_backup/blesh" >&2
        blesh_backup=
      fi
    fi
    die 'could not activate the staged ble.sh build'
  fi
  [[ ! ${blesh_backup:-} || ! -d $blesh_backup ]] || rm -rf -- "$blesh_backup"
  blesh_backup=
fi

if ! blesh_available; then
  say 'warning: ble.sh is not installed; highlighting will stay off until it is available.'
fi

prepare_bashrc

# Keep the previous release available until both atomic replacements succeed.
if [[ -e $install_dir ]]; then
  backup_dir=$(mktemp -d "$data_home/.omarchy-chroma-backup.XXXXXXXX")
  mv -- "$install_dir" "$backup_dir/omarchy-chroma"
fi
if ! mv -- "$staged_install" "$install_dir"; then
  [[ ! $backup_dir || ! -e $backup_dir/omarchy-chroma ]] ||
    mv -- "$backup_dir/omarchy-chroma" "$install_dir"
  die 'could not activate the staged installation'
fi
if ! mv -- "$bashrc_temp" "$bashrc"; then
  rm -rf -- "$install_dir"
  [[ ! $backup_dir || ! -e $backup_dir/omarchy-chroma ]] ||
    mv -- "$backup_dir/omarchy-chroma" "$install_dir"
  die "could not update $bashrc"
fi
bashrc_temp=
[[ ! $backup_dir || ! -d $backup_dir ]] || rm -rf -- "$backup_dir"
backup_dir=

say "installed in $install_dir"
say 'open a new terminal, then run: chroma doctor'
