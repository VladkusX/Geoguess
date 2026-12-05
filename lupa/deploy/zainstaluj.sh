#!/bin/bash
# Instalacja / aktualizacja Lupy na serwerze (obok apki, którą ma wgrywać). Z rozpakowanej paczki Lupy:
#   sudo bash deploy/zainstaluj.sh
#   sudo bash deploy/zainstaluj.sh --wgraj /opt/panel-app/bin/wgraj --wroc /opt/panel-app/bin/wroc
# Co robi:
#   • użytkownik systemowy „lupa” (bez sudo do czegokolwiek poza wskazanymi skryptami, nie w grupie docker —
#     dzięki temu kopia apki uruchomiona w podglądzie nie dotknie prawdziwych kontenerów ani usług)
#   • kod → /opt/lupa, Python + biblioteki → /opt/lupa/venv, Chromium do testów → /opt/lupa/przegladarki
#   • dane (projekty, historia, wyniki testów) → /var/lib/lupa
#   • ustawienia i hasło → /etc/lupa.env (zostają przy aktualizacji)
#   • usługa systemd „lupa” na 127.0.0.1:8800 (na zewnątrz wystawiasz ją przez cloudflared)
#   • z --node: Node.js + Playwright dla JS w /opt/node-tools (tam szukają go testy pw/*.js z paczki panelu)
#   • z --wgraj/--wroc: wpis /etc/sudoers.d/lupa — Lupa może uruchomić TYLKO te dwa skrypty, i to tylko
#     z paczką z własnego katalogu danych
set -euo pipefail
KOD=/opt/lupa
DANE=/var/lib/lupa
ENVF=/etc/lupa.env
UNIT=/etc/systemd/system/lupa.service
SRC=$(cd "$(dirname "$0")/.." && pwd)
WGRAJ= WROC= NODE=
log() { echo "[lupa] $*"; }
trap 'log "BŁĄD: instalacja przerwana w linii $LINENO ($BASH_COMMAND)"' ERR
die() { log "BŁĄD: $*"; exit 1; }

while [ $# -gt 0 ]; do
  case "$1" in
    --wgraj) WGRAJ=${2:?}; shift 2;;
    --wroc) WROC=${2:?}; shift 2;;
    --node) NODE=1; shift;;
    *) die "nieznana opcja $1";;
  esac
done
[ "$(id -u)" = 0 ] || die "uruchom przez sudo"
[ -f "$SRC/start.py" ] && [ -d "$SRC/silnik" ] || die "uruchom z rozpakowanej paczki Lupy (brak start.py)"
command -v python3 >/dev/null || die "brak python3"

id lupa >/dev/null 2>&1 || { useradd --system --home-dir "$DANE" --shell /usr/sbin/nologin lupa; log "utworzono użytkownika lupa"; }
mkdir -p "$KOD" "$DANE"
chown lupa:lupa "$DANE"; chmod 750 "$DANE"

log "kopiuję kod → $KOD"
for f in start.py silnik static przyklad requirements.txt README.md deploy; do
  [ -e "$SRC/$f" ] && cp -a "$SRC/$f" "$KOD/.nowy-$f" && rm -rf "${KOD:?}/$f" && mv "$KOD/.nowy-$f" "$KOD/$f"
done
chown -R root:root "$KOD"; chmod -R go-w "$KOD"

if [ ! -x "$KOD/venv/bin/pip" ]; then
  log "tworzę venv…"
  if ! python3 -m venv "$KOD/venv" >/dev/null 2>&1; then          # Debian/Ubuntu: venv wymaga pakietu python3-venv
    rm -rf "${KOD:?}/venv"
    log "instaluję python3-venv…"
    apt-get update -qq
    apt-get install -y -qq python3-venv >/dev/null || apt-get install -y -qq "python3.$(python3 -c 'import sys; print(sys.version_info[1])')-venv" >/dev/null
    python3 -m venv "$KOD/venv"
  fi
fi
log "instaluję biblioteki…"
"$KOD/venv/bin/pip" install -q --upgrade pip
"$KOD/venv/bin/pip" install -q -r "$KOD/requirements.txt"
log "instaluję Chromium do testów (z bibliotekami systemowymi)…"
PLAYWRIGHT_BROWSERS_PATH="$KOD/przegladarki" "$KOD/venv/bin/python" -m playwright install --with-deps chromium >/dev/null
chmod -R a+rX "$KOD/przegladarki"

if [ -n "$NODE" ]; then
  command -v node >/dev/null || { log "instaluję Node.js…"; apt-get update -qq; apt-get install -y -qq nodejs npm >/dev/null; }
  NV=$(node -p 'process.versions.node.split(".")[0]')
  [ "$NV" -ge 18 ] || log "UWAGA: Node $NV jest za stary dla Playwright (potrzebny 18+) — testy JS mogą nie ruszyć"
  PWV=$("$KOD/venv/bin/python" -c 'import importlib.metadata as m; print(m.version("playwright"))')
  log "instaluję Playwright $PWV dla Node → /opt/node-tools (ta sama wersja co w Pythonie = ta sama przeglądarka)"
  mkdir -p /opt/node-tools
  (cd /opt/node-tools && { [ -f package.json ] || npm init -y >/dev/null; } && npm install --no-audit --no-fund --silent "playwright@$PWV")
  PLAYWRIGHT_BROWSERS_PATH="$KOD/przegladarki" /opt/node-tools/node_modules/.bin/playwright install chromium >/dev/null
  chmod -R a+rX /opt/node-tools "$KOD/przegladarki"
fi

if [ ! -f "$ENVF" ]; then
  HASLO=$(python3 -c 'import secrets; print(secrets.token_urlsafe(18))')
  umask 077
  cat > "$ENVF" <<EOF
# Ustawienia Lupy (czyta je systemd). Po zmianie: sudo systemctl restart lupa
LUPA_HASLO=$HASLO
LUPA_HOST=127.0.0.1
LUPA_PORT=8800
LUPA_DANE=$DANE
PLAYWRIGHT_BROWSERS_PATH=$KOD/przegladarki
# ANTHROPIC_API_KEY=…   (opcjonalnie: przycisk „Wyjaśnij (AI)”; potem: sudo $KOD/venv/bin/pip install anthropic)
EOF
  umask 022
  log "hasło Lupy zapisane w $ENVF"
fi

cat > "$UNIT" <<EOF
[Unit]
Description=Lupa — rozbieranie, testy i wgrywanie apek
After=network.target

[Service]
User=lupa
Group=lupa
EnvironmentFile=$ENVF
WorkingDirectory=$DANE
ExecStart=$KOD/venv/bin/python $KOD/start.py
Restart=on-failure
RestartSec=3
PrivateTmp=yes
KillMode=control-group

[Install]
WantedBy=multi-user.target
EOF

if [ -n "$WGRAJ$WROC" ]; then
  REG="lupa ALL=(root) NOPASSWD:"
  CMDS=()
  [ -n "$WGRAJ" ] && { [ -x "$WGRAJ" ] || log "UWAGA: $WGRAJ jeszcze nie istnieje"; CMDS+=("$WGRAJ $DANE/projekty/*"); }
  [ -n "$WROC" ] && { [ -x "$WROC" ] || log "UWAGA: $WROC jeszcze nie istnieje"; CMDS+=("$WROC" "$WROC *"); }
  TMP=$(mktemp)
  { echo "# Lupa może wgrywać nowe wersje i wracać do poprzednich — nic więcej."; printf '%s %s\n' "$REG" "$(IFS=,; echo "${CMDS[*]}" | sed 's/,/, /g')"; } > "$TMP"
  visudo -cf "$TMP" >/dev/null || { rm -f "$TMP"; die "wpis sudoers niepoprawny — nic nie zmieniłem"; }
  install -m 440 -o root -g root "$TMP" /etc/sudoers.d/lupa; rm -f "$TMP"
  log "sudo dla Lupy: $(tail -1 /etc/sudoers.d/lupa)"
fi

systemctl daemon-reload
systemctl enable lupa >/dev/null 2>&1
systemctl restart lupa
sleep 2
if systemctl is-active --quiet lupa; then
  log "OK — Lupa działa na http://127.0.0.1:8800  (hasło: sudo grep LUPA_HASLO $ENVF)"
else
  journalctl -u lupa -n 20 --no-pager; die "Lupa nie wstała"
fi
cat <<'EOF'

Dostęp z telefonu przez cloudflared — dopisz do konfiguracji tunelu (np. /etc/cloudflared/config.yml) przed regułą „- service: http_status:404”:
  - hostname: lupa.twoja-domena.pl
    service: http://localhost:8800
i: sudo systemctl restart cloudflared. Najlepiej dodaj też w Cloudflare Zero Trust politykę Access dla tej domeny
(logowanie Twoim e-mailem) — Lupa może wgrywać kod na serwer, więc to drugi zamek obok hasła.
EOF
