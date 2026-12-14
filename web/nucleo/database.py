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
# El codigo cambia segun el tipo de error (DUPLICADO, REGLA_NEGOCIO...);
# solo un fallo real de la base se queda con ERROR_BASE_DATOS (500)
class ErrorBaseDatos(ErrorRedGoatEyes):

    def __init__(self, mensaje, original=None, codigo="ERROR_BASE_DATOS"):
        super().__init__(mensaje, codigo)
        self.original = original


# ---------------- Traducir errores de PostgreSQL ----------------
# Cada tipo de error de PostgreSQL pasa a un codigo propio, que
# api/errores.py convierte en 409, 400 o 404 en vez de 500.
#   tipo de error de PostgreSQL          codigo propio          mensaje si NO viene de un RAISE
REGLAS = (
    (psycopg.errors.UniqueViolation,     "DUPLICADO",           "Ya existe un registro con esos datos"),
    (psycopg.errors.ForeignKeyViolation, "REFERENCIA_INVALIDA", "El registro referenciado no existe"),
    (psycopg.errors.CheckViolation,      "REGLA_NEGOCIO",       "Los datos no cumplen las reglas de la tienda"),
    (psycopg.errors.RaiseException,      "REGLA_NEGOCIO",       "Los datos no cumplen las reglas de la tienda"),
    (psycopg.errors.NoDataFound,         "NO_ENCONTRADO",       "No se encontro el registro"),
)


# Django envuelve el error de psycopg; el original queda en __cause__
def _traducir(error):
    original = error.__cause__ or error
    de_un_raise = _viene_de_un_raise(original)

    for tipo, codigo, generico in REGLAS:
        if isinstance(original, tipo):
            mensaje = _mensaje_limpio(original) if de_un_raise else generico
            return ErrorBaseDatos(mensaje, original, codigo)

    if isinstance(original, psycopg.errors.InsufficientPrivilege):
        if de_un_raise:  # p. ej. un administrador sin nivel para reponer stock
            return ErrorBaseDatos(_mensaje_limpio(original), original, "PERMISO_DENEGADO")
        return ErrorBaseDatos("La aplicacion no tiene permisos para esta operacion", original)
    if isinstance(original, psycopg.OperationalError):
        return ErrorBaseDatos("No se pudo conectar con la base de datos", original)
    return ErrorBaseDatos("Error inesperado en la base de datos", original)


# Los RAISE EXCEPTION de tus scripts SQL traen un mensaje en espanol pensado
# para el usuario; los errores propios de PostgreSQL traen texto tecnico.
# PostgreSQL dice de donde salio el error en diag.source_function.
def _viene_de_un_raise(original):
    diag = getattr(original, "diag", None)
    return diag is not None and diag.source_function == "exec_stmt_raise"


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
        traducido = _traducir(error)
        if traducido.codigo == "ERROR_BASE_DATOS":  # las reglas de negocio no son fallos
            log.error("Fallo en la base (%s): %s", alias, error)
        raise traducido from error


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


# Para lo que solo el rol del panel puede modificar (marcar mensajes)
def ejecutar_admin(sql, parametros=None):
    return _correr("panel", sql, parametros, "filas")
