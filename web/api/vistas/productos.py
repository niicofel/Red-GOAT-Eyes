# ============================================================
# VISTAS DE PRODUCTOS (parte publica)
# Catalogo, busqueda, destacados, disponibilidad y detalle.
# Antes: routes/productos_bp.py. Inventario y reposicion son del
# panel de administracion y llegan en la 5E.
# ============================================================
from django.http import JsonResponse
from django.views.decorators.http import require_GET
from nucleo.services import ProductoService

from api.respuestas import parametro_entero

_servicio = ProductoService()


# ---------------- Listar el catalogo ----------------
# /api/productos?categoria=hoodies  o  /api/productos?q=denim
@require_GET
def listar(request):
    slug = request.GET.get("categoria")
    busqueda = request.GET.get("q")
    if busqueda:
        datos = _servicio.buscar(busqueda)
    else:
        datos = _servicio.catalogo(slug)
    return JsonResponse({"total": len(datos), "productos": datos})


# ---------------- Productos destacados ----------------
@require_GET
def destacados(request):
    datos = _servicio.destacados()
    return JsonResponse({"total": len(datos), "productos": datos})


# ---------------- Comprobar stock de una talla ----------------
# /api/productos/disponibilidad/5?cantidad=2
@require_GET
def disponibilidad(request, id_producto_talla):
    cantidad = parametro_entero(request, "cantidad", 1)
    return JsonResponse({
        "id_producto_talla": id_producto_talla,
        "cantidad": cantidad,
        "disponible": _servicio.verificar_disponibilidad(id_producto_talla, cantidad),
    })


# ---------------- Detalle de un producto ----------------
# Si el codigo no existe, el servicio lanza ProductoNoEncontrado
# y el middleware de errores lo convierte en un 404
@require_GET
def detalle(request, codigo):
    return JsonResponse(_servicio.detalle(codigo))
