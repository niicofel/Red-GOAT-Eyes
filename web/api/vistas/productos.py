# ============================================================
# VISTAS DE PRODUCTOS
# Catalogo, busqueda, destacados, disponibilidad y detalle (publico),
# mas inventario y reposicion (panel). Antes: routes/productos_bp.py
# ============================================================
from django.http import JsonResponse
from django.views.decorators.http import require_GET, require_POST
from nucleo.services import ProductoService

from api.respuestas import leer_json, parametro_entero
from api.sesion import requiere_admin, usuario_actual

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


# ---------------- Inventario completo (solo admin) ----------------
@require_GET
@requiere_admin()
def inventario(request):
    datos = _servicio.inventario_completo()
    return JsonResponse({
        "total": len(datos),
        "criticos": sum(1 for d in datos if d["critico"]),
        "agotados": sum(1 for d in datos if d["agotado"]),
        "inventario": datos,
    })


# ---------------- Reponer stock (admin nivel 2) ----------------
@require_POST
@requiere_admin(nivel_minimo=2)
def reponer(request):
    actual = usuario_actual(request)
    datos = leer_json(request)
    resultado = _servicio.reponer_stock(
        datos.get("codigo_producto"),
        datos.get("codigo_talla"),
        datos.get("cantidad"),
        actual["id_usuario"])
    return JsonResponse({"mensaje": "Stock repuesto", "producto": resultado})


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
