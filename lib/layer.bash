# shellcheck shell=bash

[[ ${CHROMA_LAYER_READY:-0} == 1 ]] && return 0

if ! declare -F 'ble/highlight/layer:{selection}/declare' &>/dev/null; then
  printf 'Omarchy Chroma: incompatible ble.sh build (selection layer API missing).\n' >&2
  return 1
fi

'ble/highlight/layer:{selection}/declare' omarchy_chroma

function ble/highlight/layer:omarchy_chroma/initialize-vars {
  'ble/highlight/layer:{selection}/initialize-vars' omarchy_chroma
}

declare -gA CHROMA_STYLE_CACHE_STYLE=()
declare -gA CHROMA_STYLE_CACHE_G=()

# Resolving a style to a graphic (ble/color/gspec2g) is the expensive part of a
# render, and styles only change when the theme is re-applied. Cache the result
# per category and invalidate it as soon as the style string differs.
function chromarchy::layer_style_g {
  # `ret` is set by ble/color/gspec2g below, not assigned here.
  local category=$1 style=${CHROMA_STYLES[$1]} ret
  if [[ -n $style && ${CHROMA_STYLE_CACHE_STYLE[$category]:-} == "$style" ]]; then
    _chromarchy_style_g=${CHROMA_STYLE_CACHE_G[$category]}
    return 0
  fi
  ble/color/gspec2g "$style"
  _chromarchy_style_g=$ret
  if [[ -n $style ]]; then
    CHROMA_STYLE_CACHE_STYLE[$category]=$style
    CHROMA_STYLE_CACHE_G[$category]=$ret
  fi
  return 0
}

function ble/highlight/layer:omarchy_chroma/update {
  local text=$1 category i
  local sel=() gflags=()

  chromarchy::classify_line "$text"
  for i in "${!CHROMA_SPAN_START[@]}"; do
    category=${CHROMA_SPAN_CATEGORY[i]}
    chromarchy::layer_style_g "$category"
    sel+=("${CHROMA_SPAN_START[i]}" "${CHROMA_SPAN_END[i]}")
    gflags+=("$_chromarchy_style_g")
  done
  'ble/highlight/layer:{selection}/update' omarchy_chroma "$text"
}

function ble/highlight/layer:omarchy_chroma/getg {
  'ble/highlight/layer:{selection}/getg' omarchy_chroma "$@"
}

_chromarchy_has_layer=0
# shellcheck disable=SC2154 # provided by ble.sh
for _chromarchy_layer in "${_ble_highlight_layer_list[@]}"; do
  [[ $_chromarchy_layer == omarchy_chroma ]] && _chromarchy_has_layer=1
done
if ((_chromarchy_has_layer == 0)); then
  ble/array#insert-after _ble_highlight_layer_list syntax omarchy_chroma
fi
unset _chromarchy_layer _chromarchy_has_layer

CHROMA_LAYER_READY=1
