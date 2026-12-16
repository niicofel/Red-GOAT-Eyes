"""Vistas generales: chequeo de salud de la API y fotos subidas. Las paginas viven en tienda/."""
from django.conf import settings
from django.db import connections
from django.http import JsonResponse
from django.views.decorators.http import require_GET
from django.views.static import serve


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


# Fotos subidas desde el panel (web/media/...). Django las sirve tambien en
# produccion: para una tienda pequena alcanza y no hace falta montar nginx.
# serve() no deja salir de MEDIA_ROOT (../) ni lista carpetas.
@require_GET
def foto(request, ruta):
    return serve(request, ruta, document_root=settings.MEDIA_ROOT)
