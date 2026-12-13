#!/bin/bash
# 07 · CREDENCIALES: las contrasenas salen del .env, nunca del repositorio
set -e
: "${RGE_FLASK_PASSWORD:?Falta RGE_FLASK_PASSWORD en .env}"
: "${RGE_PANEL_PASSWORD:?Falta RGE_PANEL_PASSWORD en .env}"
: "${RGE_RESPALDO_PASSWORD:?Falta RGE_RESPALDO_PASSWORD en .env}"

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" \
     -v flask="$RGE_FLASK_PASSWORD" -v panel="$RGE_PANEL_PASSWORD" \
     -v respaldo="$RGE_RESPALDO_PASSWORD" <<'EOSQL'
ALTER ROLE rge_flask    PASSWORD :'flask';
ALTER ROLE rge_panel    PASSWORD :'panel';
ALTER ROLE rge_respaldo PASSWORD :'respaldo';
EOSQL
