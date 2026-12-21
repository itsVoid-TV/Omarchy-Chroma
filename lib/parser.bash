# shellcheck shell=bash

# This file intentionally performs no eval and launches no subprocesses. It is
# called on every edit, so classification stays local and fast.

declare -ga CHROMA_TOKEN_START=()
declare -ga CHROMA_TOKEN_END=()
declare -ga CHROMA_TOKEN_KIND=()
declare -ga CHROMA_TOKEN_VALUE=()
declare -ga CHROMA_SPAN_START=()
declare -ga CHROMA_SPAN_END=()
declare -ga CHROMA_SPAN_CATEGORY=()
declare -ga HEREDOC_RANGE_START=()
declare -ga HEREDOC_RANGE_END=()

# Fast-scan patterns for the tokenizer. A plain word run stops at whitespace,
# either quote kind, backslash, dollar, backtick or a shell operator. The
# double-quoted run additionally keeps spaces but stops at ", \ and $.
# shellcheck disable=SC2016 # these are regexes, not expansions
_chromarchy_plain_re=$'^([^[:space:]"\'\\$()&|<>{};`]+)'
_chromarchy_dq_re='^([^"\\$]+)'

chromarchy::is_operator_char() {
  [[ $1 == ';' || $1 == '&' || $1 == '|' || $1 == '(' || $1 == ')' ||
     $1 == '<' || $1 == '>' || $1 == $'\n' ]]
}

# Skip a parameter expansion as part of its word, including nested expansions.
# In particular, the # in ${#array[@]} is never the start of a comment.
chromarchy::parameter_end() {
  local text=$1 i=$(($2+2)) quote='' ch
  while ((i < ${#text})); do
    ch=${text:i:1}
    if [[ $ch == $'\\' && $quote != "'" ]]; then
      ((i+=2))
      continue
    elif [[ $ch == "$quote" && -n $quote ]]; then
      quote=''
    elif [[ $ch == "'" || $ch == '"' ]] && [[ ! $quote ]]; then
      quote=$ch
    elif [[ $ch == '$' && ${text:i+1:1} == '{' && $quote != "'" ]]; then
      # A nested expansion has its own quoting context.
      chromarchy::parameter_end "$text" "$i"
      i=$_chromarchy_parameter_end
      continue
    elif [[ $ch == '}' && ! $quote ]]; then
      ((++i))
      break
    fi
    ((++i))
  done
  ((i <= ${#text})) || i=${#text}
  _chromarchy_parameter_end=$i
}

chromarchy::push_token() {
  CHROMA_TOKEN_START+=("$1")
  CHROMA_TOKEN_END+=("$2")
  CHROMA_TOKEN_KIND+=("$3")
  CHROMA_TOKEN_VALUE+=("$4")
}

chromarchy::tokenize() {
  local text=$1 len=${#1} i=0 start ch next op quote value run comment_end
  CHROMA_TOKEN_START=()
  CHROMA_TOKEN_END=()
  CHROMA_TOKEN_KIND=()
  CHROMA_TOKEN_VALUE=()

  while ((i < len)); do
    ch=${text:i:1}
    if [[ $ch == [[:space:]] && $ch != $'\n' ]]; then
      ((++i))
      continue
    fi

    if [[ $ch == '#' ]]; then
      comment_end=$i
      while ((comment_end < len)) && [[ ${text:comment_end:1} != $'\n' ]]; do
        ((++comment_end))
      done
      chromarchy::push_token "$i" "$comment_end" comment "${text:i:comment_end-i}"
      i=$comment_end
      continue
    fi

    if chromarchy::is_operator_char "$ch"; then
      start=$i
      next=${text:i+1:1}
      op=$ch
      case $ch$next in
        '&&'|'||'|'|&'|';&'|';;'|'>>'|'<<'|'>&'|'<&'|'<>'|'>|'|'&>')
          op+=$next
          ((++i))
          ;;
      esac
      if [[ $op == ';;' && ${text:i+1:1} == '&' ]]; then
        op+='&'
        ((++i))
      elif [[ $op == '<<' && ${text:i+1:1} == '<' ]]; then
        op+='<'
        ((++i))
      elif [[ $op == '&>' && ${text:i+1:1} == '>' ]]; then
        op+='>'
        ((++i))
      fi
      ((++i))
      chromarchy::push_token "$start" "$i" op "$op"
      continue
    fi

    # Braces are reserved words only when delimited. Keep find's {}, brace
    # expansions and braces embedded in filenames inside their original word.
    if [[ ( $ch == '{' || $ch == '}' ) &&
          ( $((i+1)) -ge len || ${text:i+1:1} == [[:space:]] || ${text:i+1:1} == ';' ) ]]; then
      chromarchy::push_token "$i" "$((i+1))" op "$ch"
      ((++i))
      continue
    fi

    start=$i
    quote=
    value=
    while ((i < len)); do
      ch=${text:i:1}
      if [[ $quote == "'" ]]; then
        if [[ $ch == "'" ]]; then
          quote=
          ((++i))
          continue
        fi
        # Consume the whole run up to the closing quote in one step.
        run=${text:i}
        run=${run%%\'*}
        value+=$run
        ((i += ${#run}))
        continue
      elif [[ $ch == '$' && ${text:i+1:1} == '{' ]]; then
        chromarchy::parameter_end "$text" "$i"
        value+=${text:i:_chromarchy_parameter_end-i}
        i=$_chromarchy_parameter_end
        continue
      elif [[ $quote == '"' ]]; then
        if [[ $ch == '"' ]]; then
          quote=
          ((++i))
          continue
        elif [[ $ch == $'\\' ]] && ((i + 1 < len)); then
          value+=${text:i+1:1}
          ((i+=2))
          continue
        fi
        if [[ ${text:i:64} =~ $_chromarchy_dq_re ]]; then
          value+=${BASH_REMATCH[1]}
          ((i += ${#BASH_REMATCH[1]}))
        elif ((len - i > 64)) && [[ ${text:i} =~ $_chromarchy_dq_re ]]; then
          value+=${BASH_REMATCH[1]}
          ((i += ${#BASH_REMATCH[1]}))
        else
          value+=$ch
          ((++i))
        fi
        continue
      fi

      if [[ $ch == [[:space:]] ]]; then
        break
      elif chromarchy::is_operator_char "$ch"; then
        break
      elif [[ $ch == "'" || $ch == '"' ]]; then
        quote=$ch
        ((++i))
      elif [[ $ch == $'\\' ]] && ((i + 1 < len)); then
        value+=${text:i+1:1}
        ((i+=2))
      elif [[ ${text:i:64} =~ $_chromarchy_plain_re ]]; then
        value+=${BASH_REMATCH[1]}
        ((i += ${#BASH_REMATCH[1]}))
      elif ((len - i > 64)) && [[ ${text:i} =~ $_chromarchy_plain_re ]]; then
        value+=${BASH_REMATCH[1]}
        ((i += ${#BASH_REMATCH[1]}))
      else
        value+=$ch
        ((++i))
      fi
    done
    chromarchy::push_token "$start" "$i" word "$value"
  done
}

chromarchy::is_boundary() {
  case $1 in
    ';'|'&&'|'||'|'|'|'|&'|'&'|'('|')'|'{'|'}'|';;'|';&'|';;&'|$'\n') return 0 ;;
    *) return 1 ;;
  esac
}

chromarchy::is_redirection() {
  [[ $1 == *'>'* || $1 == *'<'* ]]
}

chromarchy::is_assignment() {
  [[ $1 =~ ^[a-zA-Z_][a-zA-Z0-9_]*= ]]
}

chromarchy::add_span() {
  local start=$1 end=$2 category=$3 i count=${#CHROMA_SPAN_START[@]}
  [[ -n $category ]] || return 0
  ((start < end)) || return 0

  # Spans are discovered in ascending order for almost every input, so the
  # common case appends instead of rebuilding the arrays for every insertion.
  if ((count == 0 || start > CHROMA_SPAN_START[count - 1])); then
    CHROMA_SPAN_START+=("$start")
    CHROMA_SPAN_END+=("$end")
    CHROMA_SPAN_CATEGORY+=("$category")
    return 0
  fi

  # One semantic style per range. Later, more specific decisions win.
  for i in "${!CHROMA_SPAN_START[@]}"; do
    if ((CHROMA_SPAN_START[i] == start && CHROMA_SPAN_END[i] == end)); then
      CHROMA_SPAN_CATEGORY[i]=$category
      return 0
    fi
    # ble.sh's selection layer consumes ranges from left to right. Keep the
    # spans ordered even when a nested command (for example, uv pip) is found
    # before its outer executable is added.
    if ((start < CHROMA_SPAN_START[i])); then
      CHROMA_SPAN_START=("${CHROMA_SPAN_START[@]:0:i}" "$start" "${CHROMA_SPAN_START[@]:i}")
      CHROMA_SPAN_END=("${CHROMA_SPAN_END[@]:0:i}" "$end" "${CHROMA_SPAN_END[@]:i}")
      CHROMA_SPAN_CATEGORY=("${CHROMA_SPAN_CATEGORY[@]:0:i}" "$category" "${CHROMA_SPAN_CATEGORY[@]:i}")
      return 0
    fi
  done
  CHROMA_SPAN_START+=("$start")
  CHROMA_SPAN_END+=("$end")
  CHROMA_SPAN_CATEGORY+=("$category")
}

chromarchy::add_span_token() {
  local token_index=$1 category=$2
  [[ $token_index =~ ^[0-9]+$ && -n $category ]] || return 0
  chromarchy::add_span "${CHROMA_TOKEN_START[token_index]}" "${CHROMA_TOKEN_END[token_index]}" "$category"
}

chromarchy::array_contains() {
  # Comparison is case-insensitive so CHROMA_EXTRA_* entries match however the
  # user spelled them; the executable base name is already lowercased.
  local needle=${1,,} array_name=$2 item
  local -n values=$array_name
  for item in "${values[@]}"; do
    [[ ${item,,} == "$needle" ]] && return 0
  done
  return 1
}

chromarchy::find_first_action() {
  local pos arg command_base=${_chromarchy_words_val[$(($1-1))]##*/}
  _chromarchy_action_pos=-1
  pos=$1
  while ((pos<${#_chromarchy_words_val[@]})); do
    arg=${_chromarchy_words_val[pos]}
    if [[ $arg == --user && ( $command_base == systemctl || $command_base == loginctl ||
                              $command_base == journalctl || $command_base == flatpak ) ]]; then
      ((++pos))
      continue
    fi
    if [[ $command_base == compose && ( $arg == -f || $arg == --file || $arg == -p ||
          $arg == --project-name || $arg == --project-directory || $arg == --env-file ||
          $arg == --profile || $arg == --parallel || $arg == --progress ) ]]; then
      ((pos+=2))
      continue
    fi
    case $arg in
      --) ((++pos)); break ;;
      -C|-c|-o|--config|--config-file|--root|--installroot|--prefix|--cwd|--dir|--directory|--context|--namespace|--kube-context|--kubeconfig|--cluster|--user|--server|--token|--as|--as-group|--host|--url|--connection|--identity|--registry|--cache|--globalconfig|--userconfig)
        ((pos+=2))
        continue
        ;;
      -*) ((++pos)); continue ;;
    esac
    if chromarchy::is_assignment "$arg"; then
      ((++pos))
      continue
    fi
    _chromarchy_action_pos=$pos
    return 0
  done
  if ((pos<${#_chromarchy_words_val[@]})); then
    _chromarchy_action_pos=$pos
    return 0
  fi
  return 1
}

chromarchy::find_word() {
  local needle=$1 pos
  _chromarchy_found_pos=-1
  for ((pos=$2; pos<${#_chromarchy_words_val[@]}; pos++)); do
    if [[ ${_chromarchy_words_val[pos],,} == "$needle" ]]; then
      _chromarchy_found_pos=$pos
      return 0
    fi
  done
  return 1
}

chromarchy::classify_executable() {
  local pos=$1 command_value=${_chromarchy_words_val[$1]} base category='' action='' arg=''
  local action_pos=-1
  base=${command_value##*/}
  base=${base,,}

  if chromarchy::array_contains "$base" CHROMA_EXTRA_DANGER_COMMANDS; then
    category=danger
  elif chromarchy::array_contains "$base" CHROMA_EXTRA_REMOVE_COMMANDS; then
    category=remove
  elif chromarchy::array_contains "$base" CHROMA_EXTRA_INSTALL_COMMANDS; then
    category=install
  else
    case $base in
      pacman|yay|paru|pikaur|trizen)
        category=inspect
        local p sync=0 remove=0 upgrade=0 query=0 clean=0 print_only=0 flags
        for ((p=pos+1; p<${#_chromarchy_words_val[@]}; p++)); do
          arg=${_chromarchy_words_val[p]}
          case $arg in
            --) break ;;
            --config|--root|--sysroot|--dbpath|--cachedir|--gpgdir|--hookdir|--logfile|--arch|-b|-r) ((++p)); continue ;;
            --remove) remove=1; action_pos=$p ;;
            --sync) sync=1; action_pos=$p ;;
            --upgrade) upgrade=1; action_pos=$p ;;
            --search|--info|--list|--groups) query=1 ;;
            --clean) clean=1 ;;
            --print|--print-format|--help|--version) print_only=1 ;;
            --*) ;;
            -*)
              flags=${arg:1}
              [[ $flags != *R* ]] || { remove=1; action_pos=$p; }
              [[ $flags != *S* ]] || { sync=1; action_pos=$p; }
              [[ $flags != *U* ]] || { upgrade=1; action_pos=$p; }
              [[ $flags != *[silg]* ]] || query=1
              [[ $flags != *c* ]] || clean=1
              [[ $flags != *[phV]* ]] || print_only=1
              ;;
          esac
        done
        if ((print_only)); then category=inspect
        elif ((remove)); then category=remove
        elif ((sync && clean)); then category=remove
        elif ((sync && query)); then category=search
        elif ((sync || upgrade)); then category=install
        fi
        [[ $category != inspect ]] || action_pos=-1
        ;;
      omarchy-pkg-add|omarchy-install*) category=install ;;
      omarchy-pkg-remove|omarchy-remove*) category=remove ;;
      apt|apt-get|dnf|yum|zypper|apk|xbps-install|nix-env|guix|brew)
        chromarchy::find_first_action "$((pos+1))" || true
        action_pos=$_chromarchy_action_pos
        ((action_pos >= 0)) && action=${_chromarchy_words_val[action_pos],,}
        case $action in
          install|add|update|upgrade|full-upgrade|dist-upgrade|reinstall|switch|profile) category=install ;;
          remove|purge|autoremove|uninstall|erase|delete) category=remove ;;
          *) category=inspect ;;
        esac
        ;;
      nix)
        chromarchy::find_first_action "$((pos+1))" || true
        action_pos=$_chromarchy_action_pos
        ((action_pos >= 0)) && action=${_chromarchy_words_val[action_pos],,}
        if [[ $action == profile || $action == store ]]; then
          local nix_group_pos=$action_pos
          chromarchy::find_first_action "$((action_pos+1))" || true
          action_pos=$_chromarchy_action_pos
          ((action_pos >= 0)) && action=${_chromarchy_words_val[action_pos],,}
          case $action in
            install|upgrade) category=install ;;
            remove|wipe-history|delete) category=remove ;;
            *) category=inspect ;;
          esac
          chromarchy::add_span_token "${_chromarchy_words_idx[nix_group_pos]}" "$category"
        else
          case $action in
            build|develop|flake|run|shell) category=build ;;
            collect-garbage) category=remove ;;
            *) category=inspect ;;
          esac
        fi
        ;;
      flatpak|snap)
        chromarchy::find_first_action "$((pos+1))" || true
        action_pos=$_chromarchy_action_pos
        ((action_pos >= 0)) && action=${_chromarchy_words_val[action_pos],,}
        case $action in
          install|update|refresh|repair) category=install ;;
          uninstall|remove) category=remove ;;
          *) category=inspect ;;
        esac
        ;;
      pipx)
        chromarchy::find_first_action "$((pos+1))" || true
        action_pos=$_chromarchy_action_pos
        ((action_pos >= 0)) && action=${_chromarchy_words_val[action_pos],,}
        case $action in
          install|inject|upgrade|upgrade-all) category=install ;;
          uninstall|uninject|uninstall-all) category=remove ;;
          run|runpip) category=build ;;
          *) category=inspect ;;
        esac
        ;;
      npm|pnpm|yarn|bun|pip|pip3|uv|gem|composer|cargo)
        local uv_pip_pos=-1
        chromarchy::find_first_action "$((pos+1))" || true
        action_pos=$_chromarchy_action_pos
        ((action_pos >= 0)) && action=${_chromarchy_words_val[action_pos],,}
        if [[ $base == uv && $action == pip ]]; then
          uv_pip_pos=$action_pos
          chromarchy::find_first_action "$((action_pos+1))" || true
          action_pos=$_chromarchy_action_pos
          ((action_pos >= 0)) && action=${_chromarchy_words_val[action_pos],,}
        fi
        case $action in
          i|install|add|update|upgrade|sync) category=install ;;
          ci) [[ $base != npm ]] || category=install ;;
          uninstall|remove|rm|un|prune) category=remove ;;
          build|test|check|run|fmt|clippy|publish|pack) category=build ;;
          *) category=build ;;
        esac
        [[ $category ]] || category=build
        ((uv_pip_pos < 0)) || chromarchy::add_span_token "${_chromarchy_words_idx[uv_pip_pos]}" "$category"
        ;;
      go)
        chromarchy::find_first_action "$((pos+1))" || true
        action_pos=$_chromarchy_action_pos
        ((action_pos >= 0)) && action=${_chromarchy_words_val[action_pos],,}
        case $action in
          install|get) category=install ;;
          clean) category=remove ;;
          *) category=build ;;
        esac
        ;;
      python|python3|python[0-9].*)
        # Recognize the common `python -m pip install ...` spelling.
        local python_pos=$((pos+1)) pip_pos=-1
        while ((python_pos < ${#_chromarchy_words_val[@]})); do
          arg=${_chromarchy_words_val[python_pos]}
          case $arg in
            -m)
              [[ ${_chromarchy_words_val[python_pos+1]:-} != pip ]] || pip_pos=$((python_pos+1))
              break ;;
            -mpip) pip_pos=$python_pos; break ;;
            -c|--|-|--help|--version) break ;;
            -W|-X|--check-hash-based-pycs) ((python_pos+=2)) ;;
            -*) ((++python_pos)) ;;
            *) break ;;
          esac
        done
        if ((pip_pos >= 0)); then
          chromarchy::find_first_action "$((pip_pos+1))" || true
          action_pos=$_chromarchy_action_pos
          ((action_pos >= 0)) && action=${_chromarchy_words_val[action_pos],,}
          case $action in
            install) category=install ;;
            uninstall) category=remove ;;
            *) category=build ;;
          esac
          chromarchy::add_span_token "${_chromarchy_words_idx[pip_pos]}" "$category"
        else
          category=build
        fi
        ;;
      rm|rmdir|shred|wipefs|blkdiscard|truncate|dd|fdisk|cfdisk|sfdisk|parted|gdisk|sgdisk|cryptsetup|kill|pkill|killall|reboot|poweroff|halt|shutdown)
        category=danger
        ;;
      mkfs|mkfs.*|mkswap) category=danger ;;
      unlink|trash-empty) category=remove ;;
      sudo|doas|pkexec) category=privilege ;;
      systemctl|loginctl|journalctl|mount|umount|swapon|swapoff|chmod|chown|chgrp|sysctl)
        category=system
        chromarchy::find_first_action "$((pos+1))" || true
        action_pos=$_chromarchy_action_pos
        ((action_pos >= 0)) && action=${_chromarchy_words_val[action_pos],,}
        case $action in
          stop|disable|mask|kill) category=remove ;;
          reboot|poweroff|halt|kexec|suspend|hibernate|hybrid-sleep|suspend-then-hibernate|soft-reboot)
            category=danger
            ;;
        esac
        ;;
      git|gh|lazygit|jj|hg|svn)
        category=vcs
        chromarchy::find_first_action "$((pos+1))" || true
        action_pos=$_chromarchy_action_pos
        ((action_pos >= 0)) && action=${_chromarchy_words_val[action_pos],,}
        case $action in
          clean) category=danger ;;
          reset)
            chromarchy::find_word --hard "$((pos+1))" && category=danger
            ;;
          delete) category=remove ;;
        esac
        if [[ $base == git && $action == push ]]; then
          local git_pos git_arg forced_push=0 forced_lease=0 mirrored_push=0 forced_ref=0 deleted_push=0 options=1 flag n
          for ((git_pos=action_pos+1; git_pos<${#_chromarchy_words_val[@]}; git_pos++)); do
            git_arg=${_chromarchy_words_val[git_pos]}
            if ((options)); then
              case $git_arg in
                --) options=0; continue ;;
                --force|--force=*) forced_push=1 ;;
                --force-with-lease|--force-with-lease=*) forced_lease=1 ;;
                --mirror) mirrored_push=1 ;;
                --no-force) forced_push=0 ;;
                --no-force-with-lease) forced_lease=0 ;;
                --no-mirror) mirrored_push=0 ;;
                --delete) deleted_push=1 ;;
                --no-delete) deleted_push=0 ;;
                --push-option|--receive-pack|--exec|--repo) ((++git_pos)); continue ;;
                --*) continue ;;
                -*)
                  for ((n=1; n<${#git_arg}; n++)); do
                    flag=${git_arg:n:1}
                    case $flag in
                      f) forced_push=1 ;;
                      d) deleted_push=1 ;;
                      o) ((n+1 < ${#git_arg})) || ((++git_pos)); break ;;
                    esac
                  done
                  ;;
              esac
            fi
            [[ $git_arg != +?* ]] || forced_ref=1
          done
          if ((forced_push || forced_lease || mirrored_push || forced_ref)); then
            category=danger
          elif ((deleted_push)); then
            category=remove
          fi
        elif [[ $base == git && $action == branch ]]; then
          local branch_pos branch_arg
          for ((branch_pos=pos+1; branch_pos<${#_chromarchy_words_val[@]}; branch_pos++)); do
            branch_arg=${_chromarchy_words_val[branch_pos]}
            if [[ $branch_arg == -D || $branch_arg == --force ]]; then
              category=danger
            elif [[ $branch_arg == -d || $branch_arg == --delete ]] && [[ $category != danger ]]; then
              category=remove
            fi
          done
        fi
        if [[ $base == gh ]]; then
          case $action in
            repo|release|gist|cache|extension|variable|secret|ssh-key|gpg-key|label)
              chromarchy::find_first_action "$((action_pos+1))" || true
              if ((_chromarchy_action_pos >= 0)) &&
                 [[ ${_chromarchy_words_val[_chromarchy_action_pos]} == delete ]]; then
                category=remove
                action_pos=$_chromarchy_action_pos
              fi
              ;;
          esac
        fi
        ;;
      curl|wget|aria2c|http|https|ssh|mosh|scp|sftp|rsync|ping|traceroute|tracepath|dig|host|nslookup|nc|ncat|socat)
        category=network
        ;;
      docker|podman|kubectl|helm|distrobox|incus|lxc)
        category=container
        chromarchy::find_first_action "$((pos+1))" || true
        action_pos=$_chromarchy_action_pos
        ((action_pos >= 0)) && action=${_chromarchy_words_val[action_pos],,}
        if [[ ( $base == docker || $base == podman ) &&
              ( $action == volume || $action == container || $action == image ||
                $action == network || $action == system || $action == compose ||
                $action == builder || $action == buildx || $action == pod ) ]]; then
          local container_group_pos=$action_pos
          chromarchy::find_first_action "$((action_pos+1))" || true
          action_pos=$_chromarchy_action_pos
          ((action_pos >= 0)) && action=${_chromarchy_words_val[action_pos],,}
        fi
        case $action in
          rm|rmi|remove|delete|prune|down) category=remove ;;
        esac
        if [[ $base != docker && $base != podman ]] &&
           { chromarchy::find_word prune "$((pos+1))" || chromarchy::find_word delete "$((pos+1))"; }; then
          category=remove
          action_pos=$_chromarchy_found_pos
        fi
        [[ ! ${container_group_pos+x} ]] ||
          chromarchy::add_span_token "${_chromarchy_words_idx[container_group_pos]}" "$category"
        ;;
      make|gmake|cmake|ninja|meson|just|task|gradle|gradlew|mvn|ant|gcc|g++|clang|clang++|rustc|deno|node|npx)
        category=build
        ;;
      bash|sh|dash|ash|zsh|fish|ksh|mksh|csh|tcsh|nu|elvish|xonsh)
        # Make the shell invocation visible, but never interpret the -c script
        # text that follows it: that is data, not Chroma's command to classify.
        category=build
        ;;
      cd|pushd|popd|dirs|pwd|ls|eza|exa|tree|zoxide|z)
        category=navigate
        ;;
      cat|bat|batcat|less|more|head|tail|file|stat|du|df|free|lsblk|lspci|lsusb|uname|hostnamectl|ps|top|btop|htop|fastfetch|neofetch|type|hash|help|compgen|complete|declare|typeset|set|shopt)
        category=inspect
        case $base in
          type|hash|help)
            chromarchy::find_first_action "$((pos+1))" || true
            action_pos=$_chromarchy_action_pos
            ;;
        esac
        ;;
      rg|grep|egrep|fgrep|find|fd|locate|fzf|which|whereis|whatis|apropos)
        category=search
        [[ $base != find ]] || chromarchy::classify_find_actions "$pos"
        ;;
      nvim|vim|vi|nano|emacs|code|codium|zed|helix|hx|micro)
        category=editor
        ;;
      omarchy)
        chromarchy::find_first_action "$((pos+1))" || true
        action_pos=$_chromarchy_action_pos
        ((action_pos >= 0)) && action=${_chromarchy_words_val[action_pos],,}
        case $action in
          install|update|upgrade) category=install ;;
          remove|uninstall) category=remove ;;
          *) category=system ;;
        esac
        ;;
    esac
  fi

  [[ -n $category ]] || return 0
  chromarchy::add_span_token "${_chromarchy_words_idx[pos]}" "$category"
  if ((action_pos >= 0)); then
    chromarchy::add_span_token "${_chromarchy_words_idx[action_pos]}" "$category"
  fi
  return 0
}

chromarchy::unwrap_command() {
  local pos=$1 count=${#_chromarchy_words_val[@]} base arg
  local command_pos command_query process_target wrapper_query n flag takes_next
  _chromarchy_unwrapped_pos=$pos

  while ((pos < count)); do
    base=${_chromarchy_words_val[pos]##*/}
    base=${base,,}
    case $base in
      sudo|doas|pkexec)
        chromarchy::add_span_token "${_chromarchy_words_idx[pos]}" privilege
        wrapper_query=0
        ((++pos))
        while ((pos < count)); do
          arg=${_chromarchy_words_val[pos]}
          if [[ $arg == --help || $arg == --version ||
                $base == sudo && ( $arg == -v || $arg == --validate ||
                                   $arg == -l || $arg == --list ||
                                   $arg == -K || $arg == --remove-timestamp ) ||
                $base == doas && $arg == -C ]]; then
            wrapper_query=1
          fi
          case $arg in
            --) ((++pos)); break ;;
            -u|-g|-h|-p|-C|-T|-R|-D|--user|--group|--host|--prompt|--close-from|--command-timeout|--chroot|--chdir)
              ((pos+=2)) ;;
            --*)
              ((++pos)) ;;
            -*)
              takes_next=0
              for ((n=1; n<${#arg}; n++)); do
                flag=${arg:n:1}
                if [[ $base == sudo && $flag == [vlK] ]]; then wrapper_query=1; fi
                if [[ $flag == [ughpCTDRrtU] ]]; then
                  ((n+1 < ${#arg})) || takes_next=1
                  break
                fi
              done
              ((pos+=1+takes_next)) ;;
            *) break ;;
          esac
        done
        while ((pos < count)) && chromarchy::is_assignment "${_chromarchy_words_val[pos]}"; do ((++pos)); done
        ((wrapper_query)) && pos=$count
        ;;
      env)
        ((++pos))
        while ((pos < count)); do
          arg=${_chromarchy_words_val[pos]}
          case $arg in
            --) ((++pos)); break ;;
            -u|-C|-a|--unset|--chdir|--argv0) ((pos+=2)) ;;
            -S|--split-string)
              # The next token is a complete command line interpreted by env.
              # Guessing inside it would create misleading danger highlights.
              pos=$count
              ;;
            --unset=*|--chdir=*|--argv0=*|-u?*|-C?*|-a?*|-*) ((++pos)) ;;
            *)
              if chromarchy::is_assignment "$arg"; then
                ((++pos))
              else
                break
              fi
              ;;
          esac
        done
        ;;
      command)
        command_pos=$pos
        ((++pos))
        command_query=0
        while ((pos < count)); do
          case ${_chromarchy_words_val[pos]} in
            --) ((++pos)); break ;;
            -v|-V) command_query=1; ((++pos)) ;;
            -p) ((++pos)) ;;
            -*) ((++pos)) ;;
            *) break ;;
          esac
        done
        if ((command_query)); then
          chromarchy::add_span_token "${_chromarchy_words_idx[command_pos]}" inspect
          while ((pos < count)); do
            [[ ${_chromarchy_words_val[pos]} == -* ]] ||
              chromarchy::add_span_token "${_chromarchy_words_idx[pos]}" inspect
            ((++pos))
          done
        fi
        ;;
      exec)
        ((++pos))
        while ((pos < count)); do
          case ${_chromarchy_words_val[pos]} in
            --) ((++pos)); break ;;
            -a) ((pos+=2)) ;;
            -a?*|-*) ((++pos)) ;;
            *) break ;;
          esac
        done
        ;;
      builtin|nohup|setsid)
        ((++pos))
        while ((pos < count)) && [[ ${_chromarchy_words_val[pos]} == -* ]]; do
          [[ ${_chromarchy_words_val[pos]} == -- ]] && { ((++pos)); break; }
          ((++pos))
        done
        ;;
      time)
        ((++pos))
        while ((pos < count)); do
          case ${_chromarchy_words_val[pos]} in
            --) ((++pos)); break ;;
            -f|-o|--format|--output) ((pos+=2)) ;;
            -*) ((++pos)) ;;
            *) break ;;
          esac
        done
        ;;
      !) ((++pos)) ;;
      timeout)
        ((++pos))
        while ((pos < count)) && [[ ${_chromarchy_words_val[pos]} == -* ]]; do
          case ${_chromarchy_words_val[pos]} in
            -k|--kill-after|-s|--signal) ((pos+=2)) ;;
            *) ((++pos)) ;;
          esac
        done
        ((pos < count)) && ((++pos)) # duration
        ;;
      nice)
        ((++pos))
        while ((pos < count)); do
          case ${_chromarchy_words_val[pos]} in
            --) ((++pos)); break ;;
            -n|--adjustment) ((pos+=2)) ;;
            -n?*|--adjustment=*|-*) ((++pos)) ;;
            *) break ;;
          esac
        done
        ;;
      stdbuf)
        ((++pos))
        while ((pos < count)); do
          case ${_chromarchy_words_val[pos]} in
            --) ((++pos)); break ;;
            -i|-o|-e|--input|--output|--error) ((pos+=2)) ;;
            -i?*|-o?*|-e?*|--input=*|--output=*|--error=*|-*) ((++pos)) ;;
            *) break ;;
          esac
        done
        ;;
      xargs)
        ((++pos))
        while ((pos < count)); do
          arg=${_chromarchy_words_val[pos]}
          case $arg in
            --) ((++pos)); break ;;
            --help|--version) pos=$count; break ;;
            --arg-file|--delimiter|--eof-str|--max-args|--max-procs|--max-chars|--process-slot-var)
              ((pos+=2)) ;;
            --*) ((++pos)) ;;
            -*)
              takes_next=0
              for ((n=1; n<${#arg}; n++)); do
                flag=${arg:n:1}
                if [[ $flag == [adEILnPs] ]]; then
                  ((n+1 < ${#arg})) || takes_next=1
                  break
                elif [[ $flag == [eil] ]]; then
                  break # optional value must be attached
                fi
              done
              ((pos+=1+takes_next)) ;;
            *) break ;;
          esac
        done
        ;;
      ionice)
        ((++pos))
        process_target=0
        while ((pos < count)); do
          case ${_chromarchy_words_val[pos]} in
            --) ((++pos)); break ;;
            -p|-P|-u|--pid|--pgid|--uid) process_target=1; ((pos+=2)) ;;
            --pid=*|--pgid=*|--uid=*) process_target=1; ((++pos)) ;;
            -c|-n|--class|--classdata) ((pos+=2)) ;;
            --class=*|--classdata=*|-*) ((++pos)) ;;
            *) break ;;
          esac
        done
        ((process_target)) && pos=$count
        ;;
      taskset)
        ((++pos))
        process_target=0
        while ((pos < count)); do
          case ${_chromarchy_words_val[pos]} in
            --) ((++pos)); break ;;
            -p|--pid) process_target=1; ((++pos)) ;;
            -*) ((++pos)) ;;
            *) break ;;
          esac
        done
        if ((process_target)); then
          pos=$count
        else
          ((pos < count)) && ((++pos)) # CPU mask/list
        fi
        ;;
      chrt)
        ((++pos))
        process_target=0
        while ((pos < count)); do
          case ${_chromarchy_words_val[pos]} in
            --) ((++pos)); break ;;
            -p|--pid|-m|--max) process_target=1; ((++pos)) ;;
            -T|-P|-D|--sched-runtime|--sched-period|--sched-deadline) ((pos+=2)) ;;
            --sched-runtime=*|--sched-period=*|--sched-deadline=*|-*) ((++pos)) ;;
            *) break ;;
          esac
        done
        if ((process_target)); then
          pos=$count
        else
          ((pos < count)) && ((++pos)) # scheduling priority
        fi
        ;;
      if|then|elif|else|while|until|do|coproc)
        ((++pos))
        ;;
      *) break ;;
    esac
  done
  _chromarchy_unwrapped_pos=$pos
}

chromarchy::classify_words() {
  local begin=$1 length=$(($2-$1))
  local -a _chromarchy_words_idx=("${_chromarchy_words_idx[@]:begin:length}")
  local -a _chromarchy_words_val=("${_chromarchy_words_val[@]:begin:length}")
  local _chromarchy_unwrapped_pos
  chromarchy::unwrap_command 0
  ((_chromarchy_unwrapped_pos < ${#_chromarchy_words_idx[@]})) || return 0
  chromarchy::classify_executable "$_chromarchy_unwrapped_pos"
}

chromarchy::classify_find_actions() {
  local p=$(($1+1)) end arg count=${#_chromarchy_words_val[@]}
  while ((p < count)); do
    arg=${_chromarchy_words_val[p]}
    case $arg in
      -exec|-execdir|-ok|-okdir)
        end=$((p+1))
        while ((end < count)); do
          [[ ${_chromarchy_words_val[end]} == ';' ]] && break
          if [[ ${_chromarchy_words_val[end]} == + && ${_chromarchy_words_val[end-1]} == '{}' ]]; then break; fi
          ((++end))
        done
        chromarchy::classify_words "$((p+1))" "$end"
        p=$((end+1))
        ;;
      -delete)
        category=danger
        chromarchy::add_span_token "${_chromarchy_words_idx[p]}" danger
        ((++p))
        ;;
      -fprintf) ((p+=3)) ;;
      -name|-iname|-path|-ipath|-wholename|-iwholename|-regex|-iregex|-regextype|-lname|-ilname|-printf|-fprint|-fprint0|-fls|-files0-from|-user|-group|-uid|-gid|-size|-type|-xtype|-perm|-newer|-anewer|-cnewer|-samefile|-inum|-links|-mtime|-mmin|-atime|-amin|-ctime|-cmin|-maxdepth|-mindepth|-context)
        ((p+=2)) ;;
      *) ((++p)) ;;
    esac
  done
}

chromarchy::classify_range() {
  local begin=$1 end=$2 i skip_next=0 value
  local -a _chromarchy_words_idx=() _chromarchy_words_val=()
  local _chromarchy_unwrapped_pos

  for ((i=begin; i<end; i++)); do
    if [[ ${CHROMA_TOKEN_KIND[i]} == op ]]; then
      chromarchy::is_redirection "${CHROMA_TOKEN_VALUE[i]}" && skip_next=1
      continue
    fi
    [[ ${CHROMA_TOKEN_KIND[i]} == word ]] || continue
    if ((skip_next)); then
      skip_next=0
      continue
    fi
    value=${CHROMA_TOKEN_VALUE[i]}
    # In `2>errors.log`, the leading number is an I/O descriptor, not a
    # command. Adjacency matters: `2 > errors.log` may legitimately run `2`.
    if [[ $value =~ ^[0-9]+$ ]] && ((i + 1 < end)) &&
       [[ ${CHROMA_TOKEN_KIND[i+1]} == op ]] &&
       chromarchy::is_redirection "${CHROMA_TOKEN_VALUE[i+1]}" &&
       ((CHROMA_TOKEN_END[i] == CHROMA_TOKEN_START[i+1])); then
      continue
    fi
    if ((${#_chromarchy_words_idx[@]} == 0)) && chromarchy::is_assignment "$value"; then
      continue
    fi
    _chromarchy_words_idx+=("$i")
    _chromarchy_words_val+=("$value")
  done

  ((${#_chromarchy_words_idx[@]})) || return 0
  chromarchy::unwrap_command 0
  ((_chromarchy_unwrapped_pos < ${#_chromarchy_words_idx[@]})) || return 0
  chromarchy::classify_executable "$_chromarchy_unwrapped_pos"
}

# Collect the heredoc delimiters introduced on one line. $1 is the line, $2 the
# offset at which a body would start (the following line), and $3/$4/$5 are
# caller arrays receiving delimiters, `<<-` flags and body start offsets.
chromarchy::heredoc_delims() {
  local line=$1 offset=$2 i=0 len=${#1} ch word j strip
  local -n out_delims=$3 out_strip=$4 out_start=$5
  out_delims=()
  out_strip=()
  out_start=()
  while ((i < len)); do
    ch=${line:i:1}
    if [[ $ch == "'" ]]; then
      ((++i))
      while ((i < len)) && [[ ${line:i:1} != "'" ]]; do ((++i)); done
      ((i < len)) && ((++i))
      continue
    elif [[ $ch == '"' ]]; then
      ((++i))
      while ((i < len)) && [[ ${line:i:1} != '"' ]]; do
        [[ ${line:i:1} == $'\\' ]] && ((++i))
        ((++i))
      done
      ((i < len)) && ((++i))
      continue
    elif [[ $ch == $'\\' ]]; then
      ((i+=2))
      continue
    elif [[ $ch == '#' && ( $i == 0 || ${line:i-1:1} == [[:space:]] ) ]]; then
      break
    elif [[ $ch == '<' && ${line:i+1:1} == '<' ]]; then
      if [[ ${line:i+2:1} == '<' ]]; then
        # `<<<` is a herestring, not a heredoc body.
        ((i+=3))
        continue
      fi
      j=$((i+2))
      strip=0
      if [[ ${line:j:1} == '-' ]]; then strip=1; ((++j)); fi
      while ((j < len)) && [[ ${line:j:1} == [[:space:]] ]]; do ((++j)); done
      word=
      while ((j < len)); do
        ch=${line:j:1}
        case $ch in
          [[:space:]]|';'|'&'|'|'|'<'|'>') break ;;
        esac
        word+=$ch
        ((++j))
      done
      if [[ $word ]]; then
        word=${word//\"/}
        word=${word//\'/}
        out_delims+=("$word")
        out_strip+=("$strip")
        out_start+=("$offset")
      fi
      i=$j
      continue
    fi
    ((++i))
  done
}

# Record the ranges of heredoc bodies so their contents are not classified as
# commands. Supports << and <<- with quoted or bare delimiters, several
# heredocs per line and an unterminated final body.
chromarchy::heredoc_ranges() {
  local text=$1
  HEREDOC_RANGE_START=()
  HEREDOC_RANGE_END=()
  [[ $text == *'<<'* ]] || return 0
  local pos=0 len=${#text} rest line line_len candidate idx
  local -a delims=() strips=() starts=()
  while ((pos < len)); do
    rest=${text:pos}
    line=${rest%%$'\n'*}
    line_len=${#line}
    if ((${#delims[@]})); then
      candidate=$line
      if [[ ${strips[0]} == 1 ]]; then
        while [[ $candidate == $'\t'* ]]; do candidate=${candidate#$'\t'}; done
      fi
      if [[ $candidate == "${delims[0]}" ]]; then
        HEREDOC_RANGE_START+=("${starts[0]}")
        HEREDOC_RANGE_END+=("$pos")
        delims=("${delims[@]:1}")
        strips=("${strips[@]:1}")
        starts=("${starts[@]:1}")
      fi
      ((pos += line_len))
      ((pos < len)) && ((++pos))
      continue
    fi
    chromarchy::heredoc_delims "$line" "$((pos + line_len + 1))" delims strips starts
    ((pos += line_len))
    ((pos < len)) && ((++pos))
  done
  for idx in "${!delims[@]}"; do
    HEREDOC_RANGE_START+=("${starts[idx]}")
    HEREDOC_RANGE_END+=("$len")
  done
}

# The index just past the `)` that closes the `$(` at $2, and whether it closed.
chromarchy::command_sub_end() {
  local text=$1 i=$(($2 + 2)) depth=1 ch quote='' len=${#1}
  _chromarchy_sub_end=$len
  _chromarchy_sub_closed=0
  while ((i < len)); do
    ch=${text:i:1}
    if [[ $ch == $'\\' ]]; then
      ((i+=2))
      continue
    fi
    if [[ -n $quote ]]; then
      [[ $ch == "$quote" ]] && quote=
      ((++i))
      continue
    fi
    if [[ $ch == "'" || $ch == '"' ]]; then
      quote=$ch
    elif [[ $ch == '(' ]]; then
      ((++depth))
    elif [[ $ch == ')' ]]; then
      ((--depth))
      if ((depth == 0)); then
        ((++i))
        _chromarchy_sub_end=$i
        _chromarchy_sub_closed=1
        return 0
      fi
    fi
    ((++i))
  done
  return 0
}

# Classify a nested command into the outer span list, shifted by its offset.
chromarchy::classify_nested() {
  local inner=$1 offset=$2 i
  local -a keep_s=("${CHROMA_SPAN_START[@]}") keep_e=("${CHROMA_SPAN_END[@]}") keep_c=("${CHROMA_SPAN_CATEGORY[@]}")
  local -a keep_hs=("${HEREDOC_RANGE_START[@]}") keep_he=("${HEREDOC_RANGE_END[@]}")
  chromarchy::classify_line "$inner"
  local -a add_s=("${CHROMA_SPAN_START[@]}") add_e=("${CHROMA_SPAN_END[@]}") add_c=("${CHROMA_SPAN_CATEGORY[@]}")
  CHROMA_SPAN_START=("${keep_s[@]}")
  CHROMA_SPAN_END=("${keep_e[@]}")
  CHROMA_SPAN_CATEGORY=("${keep_c[@]}")
  HEREDOC_RANGE_START=("${keep_hs[@]}")
  HEREDOC_RANGE_END=("${keep_he[@]}")
  for i in "${!add_s[@]}"; do
    chromarchy::add_span "$((add_s[i] + offset))" "$((add_e[i] + offset))" "${add_c[i]}"
  done
}

# Double quotes keep `$(...)` as ordinary word text, so the tokenizer never
# looks inside. Find those substitutions in word tokens and classify the inner
# command in place. Single-quoted text is data and is left untouched.
chromarchy::classify_substitutions() {
  local text=$1 i pos seg_len seg j quote ch start inner
  # shellcheck disable=SC2016 # a literal $(, not an expansion
  [[ $text == *'$('* ]] || return 0
  local -a texts=() offsets=()
  for i in "${!CHROMA_TOKEN_KIND[@]}"; do
    [[ ${CHROMA_TOKEN_KIND[i]} == word ]] || continue
    pos=${CHROMA_TOKEN_START[i]}
    seg_len=$((CHROMA_TOKEN_END[i] - pos))
    seg=${text:pos:seg_len}
    # shellcheck disable=SC2016 # a literal $(, not an expansion
    [[ $seg == *'$('* ]] || continue
    quote=
    j=0
    while ((j < seg_len)); do
      ch=${seg:j:1}
      if [[ $ch == $'\\' ]]; then
        ((j+=2))
        continue
      fi
      if [[ -n $quote ]]; then
        if [[ $ch == "$quote" ]]; then
          quote=
          ((++j))
          continue
        fi
        if [[ $quote == '"' && $ch == '$' && ${seg:j+1:1} == '(' ]]; then
          chromarchy::command_sub_end "$seg" "$j"
          if ((_chromarchy_sub_closed)); then
            start=$((j + 2))
            inner=${seg:start:_chromarchy_sub_end-start-1}
            if [[ $inner ]]; then
              texts+=("$inner")
              offsets+=("$((pos + start))")
            fi
          fi
          j=$_chromarchy_sub_end
          continue
        fi
        ((++j))
        continue
      fi
      [[ $ch == "'" || $ch == '"' ]] && quote=$ch
      ((++j))
    done
  done
  ((${#texts[@]})) || return 0
  for i in "${!texts[@]}"; do
    chromarchy::classify_nested "${texts[i]}" "${offsets[i]}"
  done
}

# Drop any span that starts inside a suppressed heredoc body.
chromarchy::drop_suppressed_spans() {
  ((${#HEREDOC_RANGE_START[@]})) || return 0
  local i j start keep
  local -a keep_s=() keep_e=() keep_c=()
  for i in "${!CHROMA_SPAN_START[@]}"; do
    start=${CHROMA_SPAN_START[i]}
    keep=1
    for j in "${!HEREDOC_RANGE_START[@]}"; do
      if ((start >= HEREDOC_RANGE_START[j] && start < HEREDOC_RANGE_END[j])); then
        keep=0
        break
      fi
    done
    ((keep)) || continue
    keep_s+=("${CHROMA_SPAN_START[i]}")
    keep_e+=("${CHROMA_SPAN_END[i]}")
    keep_c+=("${CHROMA_SPAN_CATEGORY[i]}")
  done
  CHROMA_SPAN_START=("${keep_s[@]}")
  CHROMA_SPAN_END=("${keep_e[@]}")
  CHROMA_SPAN_CATEGORY=("${keep_c[@]}")
}

chromarchy::classify_line() {
  local text=$1 i segment_start=0 count
  local chromarchy_chars=${#text}
  # Bash's substring and length operations are several times faster under the C
  # locale, and every shell command is effectively ASCII. Detect ASCII by
  # comparing the character count (caller locale) with the byte count (C); for
  # non-ASCII input the caller's locale is kept so offsets stay
  # character-based and ble.sh's selection layer stays aligned.
  local LC_ALL
  LC_ALL=C
  local chromarchy_bytes=${#text}
  [[ $chromarchy_chars == "$chromarchy_bytes" ]] || unset LC_ALL
  CHROMA_SPAN_START=()
  CHROMA_SPAN_END=()
  CHROMA_SPAN_CATEGORY=()
  chromarchy::heredoc_ranges "$text"
  chromarchy::tokenize "$text"
  count=${#CHROMA_TOKEN_KIND[@]}

  for ((i=0; i<count; i++)); do
    if [[ ${CHROMA_TOKEN_KIND[i]} == op ]] && chromarchy::is_boundary "${CHROMA_TOKEN_VALUE[i]}"; then
      chromarchy::classify_range "$segment_start" "$i"
      segment_start=$((i+1))
    elif [[ ${CHROMA_TOKEN_KIND[i]} == comment ]]; then
      chromarchy::classify_range "$segment_start" "$i"
      segment_start=$((i+1))
    fi
  done
  chromarchy::classify_range "$segment_start" "$count"
  chromarchy::classify_substitutions "$text"
  chromarchy::drop_suppressed_spans
}

chromarchy::explain() {
  local text=$* i token range
  if [[ ! $text ]]; then
    printf 'chroma explain: provide a command line to inspect.\n' >&2
    return 2
  fi

  chromarchy::classify_line "$text"
  if ((${#CHROMA_SPAN_START[@]} == 0)); then
    printf 'No semantic highlights for: %q\n' "$text"
    return 0
  fi

  printf '%-12s %-11s %s\n' CATEGORY RANGE TOKEN
  for i in "${!CHROMA_SPAN_START[@]}"; do
    token=${text:CHROMA_SPAN_START[i]:CHROMA_SPAN_END[i]-CHROMA_SPAN_START[i]}
    range="${CHROMA_SPAN_START[i]}..${CHROMA_SPAN_END[i]}"
    printf '%-12s %-11s %q\n' "${CHROMA_SPAN_CATEGORY[i]}" "$range" "$token"
  done
}
