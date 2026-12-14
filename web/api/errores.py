# ============================================================
# ERRORES DE LA API
# Lo que en Flask hacia _registrar_errores(): convierte las
# excepciones propias en codigos HTTP y responde siempre en JSON,
# porque rgeApi() no sabe leer una pagina de error en HTML.
# ============================================================
import logging

from django.http import JsonResponse
from django.views.csrf import csrf_failure
from nucleo.utils.excepciones import ErrorRedGoatEyes

from api.respuestas import error_json

log = logging.getLogger(__name__)


# ---------------- Codigo propio -> codigo HTTP ----------------
CODIGOS_HTTP = {
    "VALIDACION": 400,
    "CARRITO_VACIO": 400,
    "STOCK_INSUFICIENTE": 409,
    "TRANSICION_INVALIDA": 409,
    "USUARIO_DUPLICADO": 409,
    "CREDENCIALES_INVALIDAS": 401,
    "PERMISO_DENEGADO": 403,
    "PRODUCTO_NO_ENCONTRADO": 404,
    "ERROR_BASE_DATOS": 500,
    "DUPLICADO": 409,
    "REGLA_NEGOCIO": 409,
    "REFERENCIA_INVALIDA": 400,
    "NO_ENCONTRADO": 404,
}


def es_api(request):
    return request.path.startswith("/api/")


# ---------------- El middleware ----------------
# Un middleware envuelve TODAS las peticiones: ve la respuesta de
# cada vista y tambien las excepciones que se escapan de ellas.
# Solo actua en /api/...; las paginas siguen con el manejo de Django.
class ErroresApiMiddleware:

    def __init__(self, get_response):
        self.get_response = get_response

    # Django responde en HTML las rutas que no existen (404) y los
    # metodos no permitidos (405): aqui se cambian por JSON
    def __call__(self, request):
        respuesta = self.get_response(request)
        if not es_api(request) or isinstance(respuesta, JsonResponse):
            return respuesta
        if respuesta.status_code == 404:
            return error_json("NO_ENCONTRADO", "El recurso solicitado no existe", 404)
        if respuesta.status_code == 405:
            nueva = error_json("METODO_NO_PERMITIDO",
                               "Metodo HTTP no permitido en esta ruta", 405)
            nueva["Allow"] = respuesta.get("Allow", "")
            return nueva
        return respuesta

    # Se ejecuta cuando una vista lanza una excepcion
    def process_exception(self, request, error):
        if not es_api(request):
            return None
        if isinstance(error, ErrorRedGoatEyes):
            estado = CODIGOS_HTTP.get(error.codigo, 400)
            log.warning("%s -> %s", error.codigo, error.mensaje)
            return JsonResponse(error.a_diccionario(), status=estado)
        log.error("Error interno no controlado en %s", request.path, exc_info=error)
        return error_json("ERROR_INTERNO", "Ocurrio un error inesperado", 500)


# ---------------- Fallo de CSRF ----------------
# Django rechaza con 403 un POST que no trae el token CSRF.
# En la API se responde en JSON; en las paginas, como siempre.
def csrf_fallido(request, reason=""):
    if es_api(request):
        return error_json("CSRF_INVALIDO",
                          "La pagina expiro por seguridad. Recargala e intenta de nuevo",
                          403)
    return csrf_failure(request, reason)
