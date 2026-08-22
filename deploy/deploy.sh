#!/usr/bin/env bash
# Atualiza a plataforma TPM no VPS: puxa o codigo, migra, compila o front e reinicia.
# Uso:  ./deploy/deploy.sh
set -euo pipefail

APP_DIR="${APP_DIR:-/srv/tpm}"
BACK_DIR="$APP_DIR/ong-tpm-backend"
FRONT_DIR="$APP_DIR/ong-tpm-frontend"
WEB_ROOT="${WEB_ROOT:-/var/www/tpm}"
PY="$BACK_DIR/.venv/bin/python"

passo() { printf '
[36m==> %s[0m
' "$1"; }

[ -f "$BACK_DIR/.env" ] || { echo "ERRO: $BACK_DIR/.env nao existe."; exit 1; }

passo "Backend: codigo e dependencias"
git -C "$BACK_DIR" pull --ff-only
"$BACK_DIR/.venv/bin/pip" install -q --upgrade -r "$BACK_DIR/requirements.txt"

passo "Backend: migrations e estaticos"
"$PY" "$BACK_DIR/manage.py" migrate --noinput
"$PY" "$BACK_DIR/manage.py" collectstatic --noinput

passo "Frontend: build"
git -C "$FRONT_DIR" pull --ff-only
cd "$FRONT_DIR"
npm ci --silent
npm run build

passo "Frontend: publicando em $WEB_ROOT"
sudo mkdir -p "$WEB_ROOT"
sudo rsync -a --delete "$FRONT_DIR/dist/" "$WEB_ROOT/"
sudo chown -R www-data:www-data "$WEB_ROOT"

passo "Reiniciando servicos"
sudo systemctl restart tpm-api
sudo systemctl reload nginx

passo "Conferindo a saude da API"
sleep 2
curl -fsS http://127.0.0.1:8000/api/health/ && echo

printf '
[32mDeploy concluido.[0m
'
