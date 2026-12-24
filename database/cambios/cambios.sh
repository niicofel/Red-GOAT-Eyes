#!/bin/bash
# ============================================================
# CAMBIOS EN LA BASE DE RED GOAT EYES
# database/init/ solo corre cuando la base es nueva. Para cambiar una
# base que ya tiene datos se agrega en esta carpeta un archivo numerado:
# 001_nombre.sql, 002_nombre.sql... Cada uno se aplica una sola vez, en
# orden, y queda anotado en la tabla cambio_base.
#
#   docker compose run --rm cambios            muestra los que hay (no toca nada)
#   docker compose run --rm cambios aplicar    respalda y aplica los pendientes
#
# Una base nueva tambien los recibe: database/init/10_cambios.sh llama a
# este archivo con "instalar". Por eso no se repiten dentro de init/.
#
# Reglas para escribir un cambio:
#   - Uno ya aplicado no se edita ni se borra: se agrega otro.
#   - Sin BEGIN ni COMMIT: cada cambio ya corre en su propia transaccion.
# ============================================================
set -euo pipefail
shopt -s inherit_errexit nullglob

CARPETA=/cambios       # = database/cambios/ del proyecto
export PGPASSWORD="$POSTGRES_PASSWORD"
export PGOPTIONS="-c client_min_messages=warning"



# ---------------- Hablar con la base ----------------
# Se entra como postgres, el dueno de las tablas. ON_ERROR_STOP hace que
# psql se detenga en el primer error en vez de seguir con lo demas.
sql() {
    psql -X -q -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB" "$@"
}



# ---------------- Revisar los archivos ----------------
# Un nombre mal escrito se ignoraria en silencio: mejor avisar.
revisar_archivos() {
    local ruta nombre numero anterior=""

    for ruta in "$CARPETA"/*.sql; do
        nombre="$(basename "$ruta")"

        if [[ ! "$nombre" =~ ^[0-9]{3}_[a-z0-9_]+\.sql$ ]]; then
            echo "Nombre no valido: $nombre"
            echo "Debe ser como 002_nombre_del_cambio.sql (3 numeros, minusculas y guion bajo)."
            exit 1
        fi

        numero="${nombre:0:3}"
        if [ "$numero" = "$anterior" ]; then
            echo "Hay dos cambios con el numero $numero. Cambia el numero de uno."
            exit 1
        fi
        anterior="$numero"

        if grep -qiE '^[[:space:]]*(BEGIN|COMMIT|ROLLBACK)[[:space:]]*;' "$ruta"; then
            echo "Quita BEGIN, COMMIT y ROLLBACK de $nombre: la transaccion ya la pone cambios.sh."
            exit 1
        fi
    done
}



# ---------------- Que falta y que ya esta ----------------
aplicados() {
    local existe
    existe="$(sql -tA -c "SELECT to_regclass('public.cambio_base') IS NOT NULL")"
    [ "$existe" = t ] || return 0
    sql -tA -c "SELECT nombre FROM cambio_base ORDER BY nombre"
}

pendientes() {
    local hechos ruta nombre
    hechos="$(aplicados)"

    for ruta in "$CARPETA"/*.sql; do
        nombre="$(basename "$ruta" .sql)"
        grep -qxF "$nombre" <<< "$hechos" || echo "$nombre"
    done
}



# ---------------- Ver ----------------
ver() {
    local hechos faltan
    hechos="$(aplicados)"
    faltan="$(pendientes)"

    echo "Aplicados:"
    echo "${hechos:-(ninguno)}" | sed 's/^/  /'
    echo "Pendientes:"
    echo "${faltan:-(ninguno)}" | sed 's/^/  /'

    if [ -n "$faltan" ]; then
        echo
        echo "Para aplicarlos: docker compose run --rm cambios aplicar"
    fi
}



# ---------------- Instalar los pendientes ----------------
# El cambio y su anotacion van en la misma transaccion: o quedan los dos
# o no queda ninguno. Si otra conexion tiene ocupada una tabla, se rinde
# a los 10 segundos en vez de dejar la tienda esperando.
instalar() {
    local lista nombre
    lista="$(pendientes)"

    sql <<'SQL'
CREATE TABLE IF NOT EXISTS cambio_base (
    nombre  VARCHAR(100) NOT NULL,
    fecha   TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT pk_cambio_base PRIMARY KEY (nombre)
);
COMMENT ON TABLE cambio_base IS 'Cambios de database/cambios/ que ya tiene esta base';
GRANT SELECT ON cambio_base TO rge_backup;
SQL

    for nombre in $lista; do
        echo "Aplicando $nombre..."
        if ! sql -v archivo="$CARPETA/$nombre.sql" -v nombre="$nombre" <<'SQL'
BEGIN;
SET LOCAL lock_timeout = '10s';
\i :archivo
INSERT INTO cambio_base (nombre) VALUES (:'nombre');
COMMIT;
SQL
        then
            echo
            echo "FALLO $nombre: ese cambio se deshizo completo y no se siguio con los demas."
            exit 1
        fi
    done
}



# ---------------- Aplicar en una base con datos ----------------
# Primero el respaldo: si falla, no se toca la base.
aplicar() {
    local lista
    lista="$(pendientes)"

    if [ -z "$lista" ]; then
        echo "No hay cambios pendientes."
        return
    fi

    echo "Cambios pendientes:"
    echo "$lista" | sed 's/^/  /'
    echo
    bash /respaldo/respaldo.sh respaldar
    echo
    instalar
    echo
    ver
}



# ---------------- Que se pidio ----------------
revisar_archivos

case "${1:-ver}" in
    ver)      ver ;;
    aplicar)  aplicar ;;
    instalar) instalar ;;      # solo lo usa database/init/10_cambios.sh
    *)
        echo "Uso:"
        echo "  docker compose run --rm cambios            muestra los que hay (no toca nada)"
        echo "  docker compose run --rm cambios aplicar    respalda y aplica los pendientes"
        exit 1
        ;;
esac
