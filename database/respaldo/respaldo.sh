#!/bin/bash
# ============================================================
# RESPALDOS DE RED GOAT EYES
# Corre dentro del contenedor "respaldo" (imagen postgres:18, que ya
# trae pg_dump y pg_restore). No hace falta PostgreSQL en Windows.
#
#   docker compose run --rm respaldo                    hace un respaldo
#   docker compose run --rm respaldo listar             muestra los respaldos
#   docker compose run --rm respaldo restaurar NOMBRE   vuelve a ese respaldo
#
# Cada respaldo son dos archivos en la carpeta respaldos/ del proyecto:
#   rge_AAAA-MM-DD_HHMM.dump        la base completa: estructura y datos
#   rge_AAAA-MM-DD_HHMM_fotos.tgz   las fotos subidas desde el panel
# ============================================================
set -euo pipefail

CARPETA=/respaldos       # = respaldos/ del proyecto
FOTOS=/media             # = web/media/ del proyecto
BASE="$POSTGRES_DB"
export PGHOST=db



# ---------------- Hacer un respaldo ----------------
# La base se copia con rge_respaldo, un rol que solo puede leer:
# hacer un respaldo nunca puede cambiar ni borrar nada.
respaldar() {
    local nombre
    nombre="rge_$(date +%Y-%m-%d_%H%M)"
    local dump="$CARPETA/$nombre.dump"
    local fotos="$CARPETA/${nombre}_fotos.tgz"

    if [ -e "$dump" ]; then
        echo "Ya hay un respaldo de este mismo minuto ($nombre). Espera un minuto."
        exit 1
    fi

    echo "Respaldando la base $BASE..."
    PGPASSWORD="$RGE_RESPALDO_PASSWORD" pg_dump -U rge_respaldo -d "$BASE" -Fc -f "$dump.tmp"
    pg_restore --list "$dump.tmp" > /dev/null   # comprueba que el archivo se puede leer
    mv "$dump.tmp" "$dump"                      # solo queda con su nombre si salio completo

    echo "Respaldando las fotos de web/media..."
    tar -czf "$fotos" -C "$FOTOS" .

    echo
    echo "Respaldo listo: $nombre"
    echo "  base : $(du -h --apparent-size "$dump" | cut -f1)"
    echo "  fotos: $(du -h --apparent-size "$fotos" | cut -f1)"
    echo
    echo "Copia los dos archivos fuera de tu PC (USB o la nube)."
}



# ---------------- Ver los respaldos que hay ----------------
listar() {
    local hay=no
    echo "Respaldos en la carpeta respaldos/:"

    for dump in "$CARPETA"/rge_*.dump; do
        [ -e "$dump" ] || continue
        hay=si
        local nombre
        nombre="$(basename "$dump" .dump)"
        local fotos="no"
        [ -e "$CARPETA/${nombre}_fotos.tgz" ] && fotos="si"
        printf "  %-22s  base %6s   fotos: %s\n" "$nombre" "$(du -h --apparent-size "$dump" | cut -f1)" "$fotos"
    done

    [ "$hay" = si ] || echo "  (todavia no hay respaldos)"
}



# ---------------- Volver a un respaldo ----------------
# Reemplaza TODA la base por la del respaldo. Se hace como postgres
# (el dueno de la base) y en una sola transaccion: si algo falla a
# la mitad, la base queda exactamente como estaba antes.
restaurar() {
    local nombre="${1:-}"
    nombre="${nombre%.dump}"                    # acepta el nombre con o sin .dump
    local dump="$CARPETA/$nombre.dump"
    local fotos="$CARPETA/${nombre}_fotos.tgz"

    if [ -z "$nombre" ] || [ ! -f "$dump" ]; then
        echo "No encuentro ese respaldo. Para ver los que hay:"
        echo "  docker compose run --rm respaldo listar"
        exit 1
    fi

    echo "Esto reemplaza TODA la base $BASE por el respaldo $nombre."
    echo "Lo que se haya guardado despues de ese respaldo se pierde."
    read -r -p "Escribe SI para continuar: " respuesta
    if [ "$respuesta" != "SI" ]; then
        echo "Cancelado: no se cambio nada."
        exit 1
    fi

    export PGPASSWORD="$POSTGRES_PASSWORD"

    # Se cierran las conexiones que hayan quedado abiertas (la tienda, el trabajador)
    psql -U "$POSTGRES_USER" -d postgres -q -v ON_ERROR_STOP=1 -v base="$BASE" > /dev/null <<'SQL'
SELECT pg_terminate_backend(pid)
FROM   pg_stat_activity
WHERE  datname = :'base' AND pid <> pg_backend_pid();
SQL

    echo "Restaurando la base..."
    pg_restore -U "$POSTGRES_USER" -d "$BASE" --clean --if-exists --single-transaction "$dump"

    if [ -f "$fotos" ]; then
        echo "Restaurando las fotos..."
        tar -xzf "$fotos" -C "$FOTOS"
    else
        echo "Este respaldo no tiene archivo de fotos: se dejan las fotos actuales."
    fi

    echo
    echo "Restauracion lista. La base quedo asi:"
    psql -U "$POSTGRES_USER" -d "$BASE" -tA <<'SQL'
SELECT '  productos: ' || COUNT(*) FROM producto
UNION ALL SELECT '  clientes : ' || COUNT(*) FROM cliente
UNION ALL SELECT '  pedidos  : ' || COUNT(*) FROM pedido;
SQL
}



# ---------------- Que se pidio ----------------
case "${1:-respaldar}" in
    respaldar) respaldar ;;
    listar)    listar ;;
    restaurar) restaurar "${2:-}" ;;
    *)
        echo "Uso:"
        echo "  docker compose run --rm respaldo                    hace un respaldo"
        echo "  docker compose run --rm respaldo listar             muestra los respaldos"
        echo "  docker compose run --rm respaldo restaurar NOMBRE   vuelve a ese respaldo"
        exit 1
        ;;
esac
