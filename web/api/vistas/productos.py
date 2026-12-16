# ============================================================
# VISTAS DE PRODUCTOS
# Catalogo, busqueda, destacados, disponibilidad y detalle (publico),
# mas inventario, reposicion y gestion de productos (panel).
# Antes: routes/productos_bp.py
# ============================================================
from config.jinja2 import imagen
from django.http import JsonResponse
from django.views.decorators.http import require_GET, require_http_methods, require_POST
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



# ============================================================
# GESTION DE PRODUCTOS (PANEL)
# Crear y editar llegan como formulario (multipart/form-data) y no
# como JSON, porque traen la foto. Por eso editar es POST y no PATCH:
# Django solo lee formularios con archivos cuando llegan por POST.
# Ver la lista: cualquier admin. Crear, editar o desactivar: nivel 3.
# ============================================================

# ---------------- Todos los productos, tambien inactivos y agotados ----------------
@require_GET
@requiere_admin()
def gestion(request):
    datos = _servicio.listar_panel()
    for producto in datos["productos"]:
        producto["imagen_url"] = imagen(producto["imagen"])  # la misma ruta que usa la tienda
    datos["total"] = len(datos["productos"])
    return JsonResponse(datos)


# ---------------- Crear un producto ----------------
@require_POST
@requiere_admin(nivel_minimo=3)
def gestion_crear(request):
    actual = usuario_actual(request)
    codigo = _servicio.crear(request.POST, request.FILES.get("foto"), actual["id_usuario"])
    return JsonResponse({"mensaje": "Producto creado", "codigo": codigo}, status=201)


# ---------------- Editar datos y, si llega, la foto ----------------
@require_POST
@requiere_admin(nivel_minimo=3)
def gestion_editar(request, codigo):
    codigo = _servicio.editar(codigo, request.POST, request.FILES.get("foto"))
    return JsonResponse({"mensaje": "Producto actualizado", "codigo": codigo})


# ---------------- Activar o desactivar ----------------
@require_http_methods(["PATCH"])
@requiere_admin(nivel_minimo=3)
def gestion_activo(request, codigo):
    datos = leer_json(request)
    activo = _servicio.cambiar_activo(codigo, datos.get("activo"))
    return JsonResponse({"mensaje": "Producto activado" if activo else "Producto desactivado",
                         "codigo": codigo.upper(), "activo": activo})
