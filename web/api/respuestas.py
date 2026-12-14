# ============================================================
# RESPUESTAS
# Ayudantes que usan todas las vistas de la API: armar un error
# con el formato que lee rgeApi(), leer el JSON que manda el
# JavaScript y leer numeros que vienen en la URL.
# ============================================================
import json

from django.http import JsonResponse


# ---------------- Respuesta de error ----------------
# Siempre {"error": CODIGO, "mensaje": texto}: rgeApi() lee esas dos claves
def error_json(codigo, mensaje, estado):
    return JsonResponse({"error": codigo, "mensaje": mensaje}, status=estado)


# ---------------- Leer el cuerpo JSON ----------------
# Equivale a request.get_json(silent=True) or {} de Flask:
# si el cuerpo no es un objeto JSON valido, devuelve {}
def leer_json(request):
    try:
        datos = json.loads(request.body or b"{}")
    except ValueError:
        return {}
    return datos if isinstance(datos, dict) else {}


# ---------------- Leer un numero de la URL ----------------
# Equivale a request.args.get(nombre, defecto, type=int) de Flask:
# con ?limite=abc se usa el valor por defecto
def parametro_entero(request, nombre, defecto):
    try:
        return int(request.GET.get(nombre, defecto))
    except (TypeError, ValueError):
        return defecto
