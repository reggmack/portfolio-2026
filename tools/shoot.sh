#!/bin/sh
# usage: tools/shoot.sh <page.html> <width> <height> <out.png>
# Widths under 600 render inside an iframe (headless Chrome's window is at least 504px wide).
CHROME="/c/Program Files/Google/Chrome/Application/chrome.exe"
ROOT="$(cd "$(dirname "$0")/.." && pwd -W)"
URL="file:///$ROOT/$1"
WIN=$2
if [ "$2" -lt 600 ]; then
  WRAP="$ROOT/tools/.frame-$(basename "$4" .png).html"
  printf '<!doctype html><style>body{margin:0}iframe{border:0;width:%spx;height:%spx;display:block}</style><iframe src="%s"></iframe>' "$2" "$3" "$URL" > "$WRAP"
  URL="file:///$WRAP"; WIN=600
fi
MSYS_NO_PATHCONV=1 "$CHROME" --headless=new --disable-gpu --hide-scrollbars --force-device-scale-factor=1 --allow-file-access-from-files \
  --virtual-time-budget=15000 --window-size="$WIN,$3" --screenshot="$4" "$URL" 2>/dev/null
[ -n "$WRAP" ] && rm -f "$WRAP"; exit 0
