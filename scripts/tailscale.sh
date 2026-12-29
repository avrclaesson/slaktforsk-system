#!/usr/bin/env bash
# Serverar den fullständiga sajten privat i ditt tailnet med Tailscale.
# Sajten nås bara inifrån tailnet – skriptet använder aldrig `tailscale funnel`.
#
#   scripts/tailscale.sh start   bygg sajten och servera den
#   scripts/tailscale.sh stop    sluta servera (tailscale serve reset + stoppa lokal server)
#
# Först prövas `tailscale serve --bg <_site>`. Nekas det (App Store-versionen på macOS
# får inte läsa filer från disk) startas en lokal server bara på 127.0.0.1 och
# Tailscale serverar den porten i stället. Porten kan ändras med PORT=8123.
set -euo pipefail

SYS="$(cd "$(dirname "$0")/.." && pwd)"
# Forskningsrepot är mappen ovanför system/ (submodulen).
REPO="${SLAKTFORSK_PROJEKT:-$(cd "$SYS/.." && pwd)}"
SITE="$REPO/_site"
PORT="${PORT:-8000}"
PIDFIL="$REPO/.tailscale-server.pid"
LOGG="$REPO/.tailscale-server.log"

hitta_tailscale() {
  if command -v tailscale >/dev/null 2>&1; then
    command -v tailscale
  elif [[ -x /Applications/Tailscale.app/Contents/MacOS/Tailscale ]]; then
    echo /Applications/Tailscale.app/Contents/MacOS/Tailscale
  else
    echo "Tailscale saknas. Installera från https://tailscale.com/download och logga in." >&2
    exit 1
  fi
}
TS="$(hitta_tailscale)"

stoppa_lokal_server() {
  if [[ -f "$PIDFIL" ]]; then
    local pid
    pid="$(cat "$PIDFIL")"
    if kill -0 "$pid" 2>/dev/null; then
      kill "$pid" && echo "Stoppade lokal server (pid $pid)."
    fi
    rm -f "$PIDFIL"
  fi
}

kontrollera_ingen_funnel() {
  if "$TS" serve status 2>/dev/null | grep -qi "funnel on"; then
    echo "FEL: Funnel är påslaget – sajten skulle bli publik. Återställer." >&2
    "$TS" serve reset
    stoppa_lokal_server
    exit 1
  fi
}

start() {
  if ! "$TS" status >/dev/null 2>&1; then
    echo "Tailscale är inte igång eller så är du inte inloggad:" >&2
    "$TS" status >&2 || true
    echo "Starta Tailscale-appen och logga in (eller kör: $TS up), försök sedan igen." >&2
    exit 1
  fi

  cd "$REPO"
  python3 "$SYS/scripts/kontrollera.py"
  python3 "$SYS/scripts/bygg.py"   # fullständig version – bara för tailnet

  stoppa_lokal_server
  if "$TS" serve --bg "$SITE"; then
    echo "Tailscale serverar $SITE direkt."
  else
    echo "Tailscale fick inte läsa $SITE – startar lokal server på 127.0.0.1:$PORT."
    nohup python3 -m http.server "$PORT" --bind 127.0.0.1 --directory "$SITE" \
      >"$LOGG" 2>&1 &
    echo $! >"$PIDFIL"
    sleep 1
    if ! kill -0 "$(cat "$PIDFIL")" 2>/dev/null; then
      echo "Den lokala servern startade inte (port $PORT upptagen?). Se $LOGG." >&2
      rm -f "$PIDFIL"
      exit 1
    fi
    "$TS" serve --bg "$PORT"
  fi

  kontrollera_ingen_funnel
  "$TS" serve status
}

stop() {
  "$TS" serve reset
  stoppa_lokal_server
  echo "Sajten serveras inte längre."
}

case "${1:-}" in
  start) start ;;
  stop) stop ;;
  *) echo "Användning: $0 start|stop" >&2; exit 2 ;;
esac
