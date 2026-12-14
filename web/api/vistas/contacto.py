# ============================================================
# VISTAS DE CONTACTO
# Asuntos del formulario y envio de mensajes (publico), mas la
# lista de mensajes (panel). Antes: routes/contacto_bp.py
# ============================================================
from django.http import JsonResponse
from django.views.decorators.http import require_GET, require_http_methods, require_POST
from nucleo.repositories import MensajeRepository
from nucleo.services import CorreoService
from nucleo.utils.validadores import (
    validar_email,
    validar_entero,
    validar_longitud,
    validar_opcion,
)

from api.respuestas import error_json, leer_json, parametro_entero
from api.sesion import requiere_admin, usuario_actual

_repo = MensajeRepository()
_correo = CorreoService()


# ---------------- Asuntos disponibles ----------------
@require_GET
def asuntos(request):
    return JsonResponse({"asuntos": _repo.obtener_asuntos()})


# ---------------- Listar mensajes (solo admin) ----------------
# rge_flask no puede leer los mensajes: listar() usa la conexion del panel
@require_GET
@requiere_admin()
def mensajes(request):
    limite = parametro_entero(request, "limite", 100)
    datos = _repo.listar(limite)
    return JsonResponse({"total": len(datos), "mensajes": datos})

# ---------------- Marcar un mensaje como leido o respondido (solo admin) ----------------
# PATCH /api/contacto/mensajes/5  con  {"accion": "leido"}  o  {"accion": "respondido"}
@require_http_methods(["PATCH"])
@requiere_admin()
def marcar(request, id_mensaje):
    accion = validar_opcion(leer_json(request).get("accion"), "accion", ["leido", "respondido"])

    if accion == "leido":
        existe = _repo.marcar_leido(id_mensaje)
    else:
        existe = _repo.marcar_respondido(id_mensaje, usuario_actual(request)["id_usuario"])

    if not existe:
        return error_json("NO_ENCONTRADO", "No existe el mensaje", 404)
    return JsonResponse({"mensaje": "Mensaje actualizado",
                         "estado": "Leido" if accion == "leido" else "Respondido"})



# ---------------- Recibir un mensaje ----------------
# Lo guarda en la base y ademas avisa por correo al administrador.
# Si quien escribe es un cliente con sesion, el mensaje queda ligado a el.
@require_POST
def enviar(request):
    datos = leer_json(request)
    asuntos_validos = [a["nombre"] for a in _repo.obtener_asuntos()]

    asunto = validar_opcion(datos.get("asunto"), "asunto", asuntos_validos)
    nombre = validar_longitud("nombre", datos.get("nombre"), 3, 60)
    email = validar_email(datos.get("email"))
    descripcion = validar_longitud("descripcion", datos.get("descripcion"), 10, 2000)
    id_ciudad = validar_entero(datos.get("id_ciudad"), "id_ciudad", minimo=1)

    actual = usuario_actual(request)
    id_cliente = actual["id_usuario"] if actual and actual["rol"] == "cliente" else None

    _repo.registrar(asunto, id_ciudad, nombre, email, descripcion, id_cliente)

    _correo.notificar_contacto_en_segundo_plano({
        "nombre": nombre,
        "email": email,
        "asunto": asunto,
        "ciudad": _repo.nombre_ciudad(id_ciudad),
        "descripcion": descripcion,
    })

    return JsonResponse({"mensaje": "Mensaje enviado"}, status=201)
