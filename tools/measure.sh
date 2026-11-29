#!/bin/sh
# usage: tools/measure.sh <page.html> <width> <d|m> <figma frame id> [limit]   (needs a FIGMA_DEBUG=1 build)
CHROME="/c/Program Files/Google/Chrome/Application/chrome.exe"
ROOT="$(cd "$(dirname "$0")/.." && pwd -W)"
OUT="$ROOT/tools/.dom-$$.html"
URL="file:///$ROOT/$1"
WIN=$2
if true; then
  WRAP="$ROOT/tools/.mframe-$$.html"
  printf '<!doctype html><style>body{margin:0}iframe{border:0;width:%spx;height:1000px}</style><iframe src="%s"></iframe><script>addEventListener("message",function(e){var p=document.createElement("pre");p.id="measure";p.textContent=e.data;document.body.appendChild(p)})</script>' "$2" "$URL" > "$WRAP"
  URL="file:///$WRAP"; WIN=$(( $2 < 600 ? 600 : $2 + 40 ))
fi
MSYS_NO_PATHCONV=1 "$CHROME" --headless=new --disable-gpu --hide-scrollbars --allow-file-access-from-files --virtual-time-budget=8000 \
  --window-size="$WIN,1000" --dump-dom "$URL" > "$OUT" 2>/dev/null
cd "$ROOT" && python -I -X utf8 tools/${STAT:-measure}.py "$OUT" "$3" "$4" $( [ -z "$STAT" ] && echo ${5:-40} $6 )
rm -f "$OUT" "$WRAP"
