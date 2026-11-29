#!/bin/sh
# usage: tools/cmp.sh <figma.png> <render.png> <x> <y> <w> <h> <out.png>   side by side: Figma | build
S="C:/Users/16154/AppData/Local/Temp/claude/8e8d14c5a5fa9b4c/0f2decc0-6be0-443e-998c-d53865eb367f/scratchpad"
CHROME="/c/Program Files/Google/Chrome/Application/chrome.exe"
W=$(( $5 * 2 + 8 ))
cat > "$S/cmp-run.html" <<HTML
<!doctype html><meta charset=utf-8><style>body{margin:0;background:#888;display:flex;gap:8px}
div{flex:none;width:$5px;height:$6px;background-repeat:no-repeat;background-position:-$3px -$4px}</style>
<div style="background-image:url('file:///$1')"></div><div style="background-image:url('file:///$2')"></div>
HTML
MSYS_NO_PATHCONV=1 "$CHROME" --headless=new --disable-gpu --hide-scrollbars --force-device-scale-factor=1 --allow-file-access-from-files \
  --virtual-time-budget=3000 --window-size="$W,$6" --screenshot="$7" "file:///$S/cmp-run.html" 2>/dev/null
