#!/usr/bin/env bash
# Startar Microsofts Playwright MCP (webbläsarstyrning för agenten).
# - Lokalt (Mac/PC): synlig Chrome med beständig profil, så att inloggningar
#   (Riksarkivet, ArkivDigital, Geneanet) sparas mellan sessioner.
# - I Claude Code i molnet: headless med den förinstallerade Chromium.
set -euo pipefail
VERSION="0.0.87"
SYS="$(cd "$(dirname "$0")/.." && pwd)"
REPO="$(cd "$SYS/.." && pwd)"   # forskningsrepot (system/ är en submodul i det)
ARGS=(--output-dir "$REPO/.playwright-mcp" --viewport-size "1400,1000")

MOLN_CHROME="/opt/pw-browsers/chromium-1243/chrome-linux64/chrome"
if [[ -x "$MOLN_CHROME" && -z "${DISPLAY:-}" && "$(uname)" == "Linux" ]]; then
  ARGS+=(--headless --browser chromium --executable-path "$MOLN_CHROME" --no-sandbox --isolated)
fi
exec npx -y "@playwright/mcp@${VERSION}" "${ARGS[@]}" "$@"
