#!/usr/bin/env bash
# Monta a demonstração do HUD para o site (GitHub Pages): copia hud/web para <destino>/demo,
# carrega o demo-web.js antes do app.js (ele simula o servidor do Jarvis) e tira o que só faz
# sentido no PC (app instalável, painel). Uso: tools/montar_demo.sh _site
set -euo pipefail
destino="${1:?uso: tools/montar_demo.sh <pasta do site>}/demo"
mkdir -p "$destino"
cp -r hud/web/. "$destino/"
rm -rf "$destino/painel" "$destino/sw.js" "$destino/manifest.webmanifest" "$destino/combate.html"
sed -i \
  -e 's#  <script src="app.js"></script>#  <script src="demo-web.js"></script>\n  <script src="app.js"></script>#' \
  -e '/rel="manifest"/d' \
  -e 's#href="/icone-192.png"#href="icone-192.png"#' \
  -e 's#href="/apple-touch-icon.png"#href="apple-touch-icon.png"#' \
  -e 's#<title>J.A.R.V.I.S.</title>#<title>J.A.R.V.I.S. · demonstração</title>#' \
  "$destino/index.html"
grep -q 'demo-web.js' "$destino/index.html" || { echo "não consegui ligar o demo-web.js" >&2; exit 1; }
echo "demonstração montada em $destino"
