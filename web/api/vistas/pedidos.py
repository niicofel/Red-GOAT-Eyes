# ============================================================
# VISTAS DE PEDIDOS (parte del cliente)
# Calcular totales, metodos de pago, registrar la compra y
# consultar pedidos. Antes: routes/pedidos_bp.py. Todos los
# pedidos, cambio de estado y correos son del panel (5E).
# ============================================================
from django.http import JsonResponse
from django.views.decorators.http import require_GET, require_POST
from nucleo.services import CorreoService, PedidoService

from api.respuestas import error_json, leer_json
from api.sesion import requiere_sesion, usuario_actual

_servicio = PedidoService()
_correo = CorreoService()


# ---------------- Calcular totales del carrito ----------------
# Publico: se puede calcular sin tener sesion
@require_POST
def calcular(request):
    datos = leer_json(request)
    return JsonResponse(_servicio.calcular_totales(datos.get("items") or []))


# ---------------- Metodos de pago disponibles ----------------
@require_GET
def metodos_pago(request):
    return JsonResponse({"metodos": _servicio.metodos_pago()})


# ---------------- Registrar un pedido ----------------
# Despues de crearlo, lanza el envio del recibo en segundo plano
@require_POST
@requiere_sesion
def crear(request):
    actual = usuario_actual(request)
    datos = leer_json(request)
    pedido = _servicio.registrar(actual["id_usuario"], datos)
    _correo.enviar_pendientes_en_segundo_plano()
    return JsonResponse({"mensaje": "Pedido registrado", "pedido": pedido}, status=201)


# ---------------- Pedidos del cliente conectado ----------------
@require_GET
@requiere_sesion
def mios(request):
    actual = usuario_actual(request)
    datos = _servicio.historial(actual["id_usuario"])
    return JsonResponse({"total": len(datos), "pedidos": datos})


# ---------------- Detalle de un pedido ----------------
# Un cliente solo puede ver los suyos: si no, responde 403
@require_GET
@requiere_sesion
def detalle(request, codigo):
    pedido = _servicio.obtener(codigo)
    if pedido is None:
        return error_json("NO_ENCONTRADO", "No existe el pedido", 404)
    actual = usuario_actual(request)
    if actual["rol"] != "administrador" and pedido["email"] != actual["email"]:
        return error_json("PERMISO_DENEGADO", "Este pedido no le pertenece", 403)
    return JsonResponse(pedido)
