# ============================================================
# VISTAS DE REPORTES
# Los 4 reportes del panel y su resumen. Todas piden ser
# administrador. Antes: routes/reportes_bp.py
# ============================================================
from django.http import JsonResponse
from django.views.decorators.http import require_GET
from nucleo.services import ReporteService

from api.respuestas import parametro_entero, parametro_fecha
from api.sesion import requiere_admin

_servicio = ReporteService()


# ---------------- Numeros generales del panel ----------------
@require_GET
@requiere_admin()
def resumen(request):
    return JsonResponse(_servicio.resumen())


# ---------------- Reporte 1: ventas por categoria ----------------
# /api/reportes/ventas?desde=2026-01-01&hasta=2026-12-31 (ambas opcionales)
@require_GET
@requiere_admin()
def ventas(request):
    desde = parametro_fecha(request, "desde")
    hasta = parametro_fecha(request, "hasta")
    datos = _servicio.ventas_por_categoria(desde, hasta)
    return JsonResponse({"total": len(datos), "filas": datos})


# ---------------- Reporte 2: ranking de clientes ----------------
@require_GET
@requiere_admin()
def clientes(request):
    datos = _servicio.top_clientes(parametro_entero(request, "limite", 20))
    return JsonResponse({"total": len(datos), "filas": datos})


# ---------------- Reporte 3: stock critico ----------------
@require_GET
@requiere_admin()
def stock(request):
    datos = _servicio.stock_critico()
    return JsonResponse({"total": len(datos), "filas": datos})


# ---------------- Reporte 4: mensajes de contacto ----------------
@require_GET
@requiere_admin()
def mensajes(request):
    desde = parametro_fecha(request, "desde")
    hasta = parametro_fecha(request, "hasta")
    datos = _servicio.mensajes(desde, hasta)
    return JsonResponse({"total": len(datos), "filas": datos})
