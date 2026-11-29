#!/bin/sh
# Make 2x card previews (560x436, object-fit: cover) for the certificate and diploma cards.
CHROME="/c/Program Files/Google/Chrome/Application/chrome.exe"
ROOT="$(cd "$(dirname "$0")/.." && pwd -W)"
for f in cpwa was cpacc trusted-tester diploma-2011-web-development diploma-2010-web-design diploma-2005-computer-networking diploma-2003-graphic-design; do
  W="$ROOT/tools/.thumb.html"
  printf '<!doctype html><style>html,body{margin:0;overflow:hidden}img{display:block;width:560px;height:436px;object-fit:cover}</style><img src="file:///%s/assets/img/%s.png">' "$ROOT" "$f" > "$W"
  MSYS_NO_PATHCONV=1 "$CHROME" --headless=new --disable-gpu --hide-scrollbars --force-device-scale-factor=1 --allow-file-access-from-files \
    --virtual-time-budget=3000 --window-size=560,436 --screenshot="$ROOT/assets/img/preview-$f.png" "file:///$W" 2>/dev/null
done
rm -f "$ROOT/tools/.thumb.html"
