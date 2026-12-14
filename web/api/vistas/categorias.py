# ============================================================
# VISTAS DE CATALOGOS
# Categorias y ciudades: datos que el frontend necesita para
# llenar menus desplegables. Antes: routes/categorias_bp.py
# ============================================================
from django.http import JsonResponse
from django.views.decorators.http import require_GET
from nucleo.services import AuthService, ProductoService

_productos = ProductoService()
_auth = AuthService()


# ---------------- Las 3 categorias ----------------
@require_GET
def categorias(request):
    datos = _productos.categorias()
    return JsonResponse({"total": len(datos), "categorias": datos})


# ---------------- Las 30 ciudades ----------------
@require_GET
def ciudades(request):
    datos = _auth.obtener_ciudades()
    return JsonResponse({"total": len(datos), "ciudades": datos})
