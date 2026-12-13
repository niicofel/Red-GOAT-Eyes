"""
Acceso a PostgreSQL usando las conexiones de Django.
Reemplaza a app/database/conexion.py de Flask y conserva los mismos
nombres de funciones, asi los repositorios casi no cambian:
    default -> rge_flask (tienda)      panel -> rge_panel (reportes)
"""
import logging

import psycopg
from django.db import Error as ErrorDjango
from django.db import connections

from nucleo.utils.excepciones import ErrorRedGoatEyes

log = logging.getLogger(__name__)


# ---------------- Error propio de base de datos ----------------
class ErrorBaseDatos(ErrorRedGoatEyes):

    def __init__(self, mensaje, original=None):
        super().__init__(mensaje, "ERROR_BASE_DATOS")
        self.original = original


# ---------------- Traducir errores de PostgreSQL ----------------
# Django envuelve el error de psycopg; el original queda en __cause__
def _traducir(error):
    original = error.__cause__ or error
    if isinstance(original, psycopg.errors.UniqueViolation):
        return ErrorBaseDatos("Ya existe un registro con esos datos", original)
    if isinstance(original, psycopg.errors.ForeignKeyViolation):
        return ErrorBaseDatos("El registro referenciado no existe", original)
    if isinstance(original, (psycopg.errors.CheckViolation, psycopg.errors.RaiseException)):
        return ErrorBaseDatos(_mensaje_limpio(original), original)
    if isinstance(original, psycopg.errors.InsufficientPrivilege):
        return ErrorBaseDatos("La aplicacion no tiene permisos para esta operacion", original)
    if isinstance(original, psycopg.OperationalError):
        return ErrorBaseDatos("No se pudo conectar con la base de datos", original)
    return ErrorBaseDatos("Error inesperado en la base de datos", original)


def _mensaje_limpio(error):
    return str(error).strip().split("\n")[0]


# ---------------- Convertir filas en diccionarios ----------------
# Django devuelve tuplas; los repositorios esperan fila["columna"]
def _como_diccionarios(cursor):
    columnas = [columna[0] for columna in cursor.description]
    return [dict(zip(columnas, fila)) for fila in cursor.fetchall()]


# ---------------- Ejecutar una sentencia ----------------
def _correr(alias, sql, parametros, devolver):
    try:
        with connections[alias].cursor() as cursor:
            cursor.execute(sql, parametros or None)
            if devolver == "todos":
                return _como_diccionarios(cursor)
            if devolver == "uno":
                filas = _como_diccionarios(cursor) if cursor.description else []
                return filas[0] if filas else None
            return cursor.rowcount
    except ErrorDjango as error:
        log.error("Fallo en la base (%s): %s", alias, error)
        raise _traducir(error) from error


# ---------------- Consultas con rge_flask ----------------
def consultar_todos(sql, parametros=None):
    return _correr("default", sql, parametros, "todos")


def consultar_uno(sql, parametros=None):
    return _correr("default", sql, parametros, "uno")


def consultar_valor(sql, parametros=None):
    fila = consultar_uno(sql, parametros)
    return next(iter(fila.values())) if fila else None


def ejecutar(sql, parametros=None, devolver=False):
    return _correr("default", sql, parametros, "uno" if devolver else "filas")


def llamar_procedimiento(nombre, parametros=None):
    marcadores = ", ".join(["%s"] * len(parametros or ()))
    return _correr("default", f"CALL {nombre}({marcadores})", parametros, "uno")


# ---------------- Consultas con rge_panel ----------------
def consultar_todos_admin(sql, parametros=None):
    return _correr("panel", sql, parametros, "todos")


def consultar_uno_admin(sql, parametros=None):
    return _correr("panel", sql, parametros, "uno")
