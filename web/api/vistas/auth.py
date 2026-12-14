# ============================================================
# VISTAS DE AUTENTICACION
# Iniciar sesion, registrarse, cerrar sesion y direcciones.
# Antes: routes/auth_bp.py
# ============================================================
from django.http import JsonResponse
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_GET, require_http_methods, require_POST
from nucleo.services import AuthService

from api.respuestas import leer_json
from api.sesion import abrir_sesion, cerrar_sesion, requiere_sesion, usuario_actual

_servicio = AuthService()


# ---------------- Iniciar sesion ----------------
@require_POST
def login(request):
    datos = leer_json(request)
    usuario = _servicio.iniciar_sesion(datos.get("email"), datos.get("password"))
    abrir_sesion(request, usuario)
    return JsonResponse({"mensaje": "Sesion iniciada", "usuario": usuario.a_diccionario()})


# ---------------- Crear una cuenta ----------------
@require_POST
def registro(request):
    datos = leer_json(request)
    usuario = _servicio.registrar(datos)
    abrir_sesion(request, usuario)
    return JsonResponse({"mensaje": "Cuenta creada", "usuario": usuario.a_diccionario()},
                        status=201)


# ---------------- Cerrar sesion ----------------
@require_POST
def logout(request):
    cerrar_sesion(request)
    return JsonResponse({"mensaje": "Sesion cerrada"})


# ---------------- Saber quien esta conectado ----------------
# El JavaScript la llama al cargar cada pagina. ensure_csrf_cookie deja
# en el navegador la cookie csrftoken, que rgeApi() enviara en cada POST.
@ensure_csrf_cookie
@require_GET
def sesion(request):
    actual = usuario_actual(request)
    return JsonResponse({"autenticado": actual is not None, "usuario": actual})


# ---------------- Direcciones del cliente ----------------
# En Flask eran dos funciones con la misma URL (GET y POST).
# En Django una URL va a una sola vista, que mira request.method.
@require_http_methods(["GET", "POST"])
@requiere_sesion
def direcciones(request):
    actual = usuario_actual(request)
    if request.method == "GET":
        datos = _servicio.obtener_direcciones(actual["id_usuario"])
        return JsonResponse({"total": len(datos), "direcciones": datos})

    datos = leer_json(request)
    id_direccion = _servicio.crear_direccion(actual["id_usuario"], datos)
    return JsonResponse({"mensaje": "Direccion creada", "id_direccion": id_direccion},
                        status=201)
