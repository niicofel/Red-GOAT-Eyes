# ============================================================
# VISTAS DE CONTACTO (parte publica)
# Asuntos del formulario y envio de mensajes.
# Antes: routes/contacto_bp.py. La lista de mensajes es del
# panel de administracion y llega en la 5E.
# ============================================================
from django.http import JsonResponse
from django.views.decorators.http import require_GET, require_POST
from nucleo.repositories import MensajeRepository
from nucleo.services import CorreoService
from nucleo.utils.validadores import (
    validar_email,
    validar_entero,
    validar_longitud,
    validar_opcion,
)

from api.respuestas import leer_json
from api.sesion import usuario_actual

_repo = MensajeRepository()
_correo = CorreoService()


# ---------------- Asuntos disponibles ----------------
@require_GET
def asuntos(request):
    return JsonResponse({"asuntos": _repo.obtener_asuntos()})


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
