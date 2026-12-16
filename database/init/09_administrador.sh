#!/bin/bash
# 09 · ADMINISTRADOR: se crea con los datos del .env
set -e
: "${RGE_ADMIN_EMAIL:?Falta RGE_ADMIN_EMAIL en .env}"
: "${RGE_ADMIN_PASSWORD:?Falta RGE_ADMIN_PASSWORD en .env}"
NOMBRES="${RGE_ADMIN_NOMBRES:-Administrador}"
APELLIDOS="${RGE_ADMIN_APELLIDOS:-General}"

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" \
     -v email="$RGE_ADMIN_EMAIL" -v clave="$RGE_ADMIN_PASSWORD" \
     -v nombres="$NOMBRES" -v apellidos="$APELLIDOS" <<'EOSQL'
CREATE EXTENSION IF NOT EXISTS pgcrypto;

INSERT INTO usuario (email, password_hash, rol, activo)
VALUES (LOWER(:'email'), crypt(:'clave', gen_salt('bf', 12)), 'administrador', TRUE);

INSERT INTO administrador (id_administrador, nombres, apellidos, cargo, nivel_acceso)
SELECT id_usuario, TRIM(:'nombres'), TRIM(:'apellidos'), 'Administrador general', 3
FROM   usuario WHERE email = LOWER(:'email');

DROP EXTENSION pgcrypto;
EOSQL

