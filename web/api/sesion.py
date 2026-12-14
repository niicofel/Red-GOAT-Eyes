# ============================================================
# SESION
# Maneja quien esta conectado y los decoradores que protegen
# las rutas. Un decorador es codigo que se ejecuta ANTES de
# entrar a la vista. Antes: routes/sesion.py de Flask.
# Django guarda la sesion firmada dentro de una cookie y la deja
# en request.session (en Flask era el objeto global session).
# ============================================================
from functools import wraps

from django.middleware.csrf import rotate_token

from api.respuestas import error_json


# ---------------- Saber quien esta conectado ----------------
def usuario_actual(request):
    sesion = request.session
    if "id_usuario" not in sesion:
        return None
    return {
        "id_usuario": sesion["id_usuario"],
        "email": sesion.get("email"),
        "rol": sesion.get("rol"),
        "nombre": sesion.get("nombre"),
        "nivel_acceso": sesion.get("nivel_acceso", 0),
    }


# ---------------- Abrir y cerrar sesion ----------------
# flush() descarta la sesion anterior antes de guardar la nueva, y
# rotate_token() cambia el token CSRF: asi una cookie o un token
# obtenidos antes del login ya no sirven despues (fijacion de sesion).
def abrir_sesion(request, usuario):
    request.session.flush()
    request.session["id_usuario"] = usuario.id_usuario
    request.session["email"] = usuario.email
    request.session["rol"] = usuario.obtener_rol()
    request.session["nombre"] = usuario.nombre_completo
    request.session["nivel_acceso"] = getattr(usuario, "nivel_acceso", 0)
    rotate_token(request)


def cerrar_sesion(request):
    request.session.flush()


# ---------------- Proteger una vista: hay que tener sesion ----------------
# Devuelve 401 si no hay nadie conectado
def requiere_sesion(vista):
    @wraps(vista)
    def envoltura(request, *args, **kwargs):
        if usuario_actual(request) is None:
            return error_json("SIN_SESION", "Debe iniciar sesion", 401)
        return vista(request, *args, **kwargs)
    return envoltura


# ---------------- Proteger una vista: hay que ser administrador ----------------
# Devuelve 403. Se le puede pedir un nivel minimo, por ejemplo 2
def requiere_admin(nivel_minimo=1):
    def decorador(vista):
        @wraps(vista)
        def envoltura(request, *args, **kwargs):
            actual = usuario_actual(request)
            if actual is None:
                return error_json("SIN_SESION", "Debe iniciar sesion", 401)
            if actual["rol"] != "administrador" or actual["nivel_acceso"] < nivel_minimo:
                return error_json("PERMISO_DENEGADO",
                                  "No tiene permisos para esta operacion", 403)
            return vista(request, *args, **kwargs)
        return envoltura
    return decorador
