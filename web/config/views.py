"""Vistas generales: portada provisional y chequeo de salud de la API."""
from django.db import connections
from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_GET


@require_GET
def inicio(request):
    return render(request, "inicio.html")


@require_GET
def salud(request):
    estado = {}
    for alias in ("default", "panel"):
        try:
            with connections[alias].cursor() as cursor:
                cursor.execute("SELECT current_user, version()")
                usuario, motor = cursor.fetchone()
            estado[alias] = {"conectado": True, "usuario": usuario,
                             "motor": motor.split(",")[0]}
        except Exception as error:
            estado[alias] = {"conectado": False, "error": str(error).strip().split("\n")[0]}

    codigo = 200 if all(e["conectado"] for e in estado.values()) else 503
    return JsonResponse({"servicio": "Red Goat Eyes API", "base_de_datos": estado},
                        status=codigo)
