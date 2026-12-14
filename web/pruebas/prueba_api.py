# ============================================================
# PRUEBA DE LA API
# Llama a las rutas /api/... como lo haria el navegador, con el
# cliente de pruebas de Django (no hace falta abrir el puerto).
# Crece en cada parte de la fase 5. Lo que escriba en la base
# se deshace al final con ROLLBACK.
#
# Uso:  docker compose exec web python pruebas/prueba_api.py
# ============================================================
import json
import logging
import os
import sys
from unittest import mock

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django

django.setup()

from api.errores import ErroresApiMiddleware
from api.respuestas import leer_json, parametro_entero
from api.vistas import contacto
from django.db import transaction
from django.test import Client, RequestFactory
from nucleo.database import ErrorBaseDatos, consultar_valor
from nucleo.utils.excepciones import (
    CarritoVacio,
    CredencialesInvalidas,
    ErrorRedGoatEyes,
    ErrorValidacion,
    PermisoDenegado,
    ProductoNoEncontrado,
    StockInsuficiente,
    TransicionInvalida,
    UsuarioDuplicado,
)

TOTAL = 0
FALLOS = 0

# Dos "navegadores": uno normal y otro que exige el token CSRF como uno real
NAVEGADOR = Client(HTTP_HOST="localhost")
NAVEGADOR_ESTRICTO = Client(enforce_csrf_checks=True, HTTP_HOST="localhost")
FABRICA = RequestFactory(HTTP_HOST="localhost")


def comprobar(descripcion, condicion):
    global TOTAL, FALLOS
    TOTAL += 1
    if condicion:
        print(f"  [OK]    {descripcion}")
    else:
        FALLOS += 1
        print(f"  [FALLO] {descripcion}")


def titulo(texto):
    print()
    print("=" * 66)
    print(f"  {texto}")
    print("=" * 66)


def es_json(respuesta):
    return respuesta["Content-Type"] == "application/json"


# ---------------- 5A: catalogos ----------------
def probar_catalogos():
    titulo("CATALOGOS: /api/categorias y /api/ciudades")
    respuesta = NAVEGADOR.get("/api/categorias")
    comprobar("GET /api/categorias responde 200 en JSON",
              respuesta.status_code == 200 and es_json(respuesta))
    datos = respuesta.json()
    comprobar("Devuelve las 3 categorias",
              datos["total"] == 3 and len(datos["categorias"]) == 3)

    respuesta = NAVEGADOR.get("/api/ciudades")
    datos = respuesta.json()
    ciudades_bd = consultar_valor("SELECT COUNT(*) FROM ciudad")
    comprobar("GET /api/ciudades responde 200", respuesta.status_code == 200)
    comprobar(f"Devuelve las {ciudades_bd} ciudades de la base",
              datos["total"] == ciudades_bd == len(datos["ciudades"]))


# ---------------- 5A: errores HTTP en JSON ----------------
def probar_errores_http():
    titulo("ERRORES HTTP EN JSON (lo que lee rgeApi)")
    logging.disable(logging.WARNING)  # oculta los avisos de Django por estos errores a proposito
    respuesta = NAVEGADOR.get("/api/no-existe")
    comprobar("Ruta inexistente: 404 en JSON",
              respuesta.status_code == 404 and respuesta.json()["error"] == "NO_ENCONTRADO")

    respuesta = NAVEGADOR.post("/api/categorias")
    comprobar("Metodo no permitido: 405 en JSON",
              respuesta.status_code == 405
              and respuesta.json()["error"] == "METODO_NO_PERMITIDO")
    comprobar("El 405 dice que metodo si se permite", respuesta["Allow"] == "GET")

    respuesta = NAVEGADOR_ESTRICTO.post("/api/categorias")
    comprobar("POST sin token CSRF: 403 en JSON",
              respuesta.status_code == 403 and respuesta.json()["error"] == "CSRF_INVALIDO")

    respuesta = NAVEGADOR.get("/")
    comprobar("Las paginas siguen respondiendo en HTML",
              respuesta.status_code == 200 and respuesta["Content-Type"].startswith("text/html"))
    logging.disable(logging.NOTSET)


# ---------------- 5A: excepciones propias -> codigo HTTP ----------------
def probar_traduccion():
    titulo("EXCEPCIONES PROPIAS -> CODIGO HTTP")
    middleware = ErroresApiMiddleware(lambda request: None)
    peticion = FABRICA.get("/api/prueba")
    casos = [
        (ErrorValidacion("email", "Correo invalido"), 400),
        (CarritoVacio(), 400),
        (StockInsuficiente("SUPERNOVA", 5, 2), 409),
        (TransicionInvalida("Pendiente", "Entregado"), 409),
        (UsuarioDuplicado("a@b.com"), 409),
        (CredencialesInvalidas(), 401),
        (PermisoDenegado("reponer stock", 2), 403),
        (ProductoNoEncontrado("RGE-XXX-999"), 404),
        (ErrorBaseDatos("Fallo de la base"), 500),
        (ErrorRedGoatEyes("Error sin codigo conocido", "OTRO"), 400),
    ]
    logging.disable(logging.CRITICAL)  # estos errores son a proposito: no se registran
    for error, esperado in casos:
        respuesta = middleware.process_exception(peticion, error)
        cuerpo = json.loads(respuesta.content)
        comprobar(f"{error.codigo:24} -> {esperado}",
                  respuesta.status_code == esperado and cuerpo["error"] == error.codigo
                  and cuerpo["mensaje"] == error.mensaje)

    respuesta = middleware.process_exception(peticion, ErrorValidacion("email", "Correo invalido"))
    comprobar("VALIDACION dice que campo fallo", json.loads(respuesta.content)["campo"] == "email")

    respuesta = middleware.process_exception(peticion, ZeroDivisionError("division por cero"))
    cuerpo = json.loads(respuesta.content)
    comprobar("Error inesperado: 500 sin mostrar detalles internos",
              respuesta.status_code == 500 and cuerpo["error"] == "ERROR_INTERNO"
              and "division" not in cuerpo["mensaje"])

    comprobar("Fuera de /api el middleware no interviene",
              middleware.process_exception(FABRICA.get("/"), ZeroDivisionError()) is None)
    logging.disable(logging.NOTSET)


# ---------------- 5A: ayudantes ----------------
def probar_ayudantes():
    titulo("AYUDANTES: leer_json y parametro_entero")

    def cuerpo(texto):
        return FABRICA.post("/api/x", data=texto, content_type="application/json")

    comprobar("Un JSON valido se lee", leer_json(cuerpo('{"cantidad": 2}')) == {"cantidad": 2})
    comprobar("Un JSON roto devuelve {}", leer_json(cuerpo("{roto")) == {})
    comprobar("Una lista en vez de objeto devuelve {}", leer_json(cuerpo("[1, 2]")) == {})
    comprobar("Un cuerpo vacio devuelve {}", leer_json(cuerpo("")) == {})
    comprobar("?limite=5 se lee como 5",
              parametro_entero(FABRICA.get("/api/x?limite=5"), "limite", 100) == 5)
    comprobar("?limite=abc usa el valor por defecto",
              parametro_entero(FABRICA.get("/api/x?limite=abc"), "limite", 100) == 100)
    comprobar("Sin ?limite usa el valor por defecto",
              parametro_entero(FABRICA.get("/api/x"), "limite", 100) == 100)


# ---------------- 5B: productos ----------------
def probar_productos():
    titulo("PRODUCTOS: catalogo, busqueda, detalle y disponibilidad")
    respuesta = NAVEGADOR.get("/api/productos")
    datos = respuesta.json()
    comprobar("GET /api/productos devuelve los 24 productos",
              respuesta.status_code == 200 and datos["total"] == 24 == len(datos["productos"]))

    datos = NAVEGADOR.get("/api/productos?categoria=hoodies").json()
    comprobar("?categoria=hoodies devuelve solo hoodies",
              datos["total"] > 0
              and all(p["categoria_slug"] == "hoodies" for p in datos["productos"]))

    datos = NAVEGADOR.get("/api/productos?q=cold").json()
    comprobar("?q=cold encuentra COLD SPIRIT",
              "RGE-HOO-004" in [p["codigo"] for p in datos["productos"]])

    datos = NAVEGADOR.get("/api/productos/destacados").json()
    comprobar("Los destacados son 8 como maximo y todos destacados",
              0 < datos["total"] <= 8 and all(p["destacado"] for p in datos["productos"]))

    respuesta = NAVEGADOR.get("/api/productos/RGE-HOO-004")
    datos = respuesta.json()
    comprobar("El detalle de COLD SPIRIT trae sus 4 tallas",
              respuesta.status_code == 200
              and [t["nombre_talla"] for t in datos["tallas"]] == ["S", "M", "L", "XL"])

    logging.disable(logging.WARNING)  # el 404 es a proposito
    respuesta = NAVEGADOR.get("/api/productos/RGE-XXX-999")
    logging.disable(logging.NOTSET)
    comprobar("Un codigo que no existe: 404 PRODUCTO_NO_ENCONTRADO",
              respuesta.status_code == 404
              and respuesta.json()["error"] == "PRODUCTO_NO_ENCONTRADO")

    id_talla = datos["tallas"][0]["id_producto_talla"]
    ruta = f"/api/productos/disponibilidad/{id_talla}"
    comprobar("Hay stock para 2 unidades",
              NAVEGADOR.get(ruta + "?cantidad=2").json()["disponible"] is True)
    comprobar("No hay stock para 999 unidades",
              NAVEGADOR.get(ruta + "?cantidad=999").json()["disponible"] is False)
    comprobar("?cantidad=abc se toma como 1",
              NAVEGADOR.get(ruta + "?cantidad=abc").json()["cantidad"] == 1)


# ---------------- 5B: contacto ----------------
# mock.patch.object cambia un metodo por un "espia" mientras dura el with:
#   - registrar: se ejecuta de verdad (wraps) y ademas se anota con que datos se llamo
#   - el aviso por correo: se reemplaza para no enviar correos reales
def probar_contacto():
    titulo("CONTACTO: asuntos y envio de mensajes")
    datos = NAVEGADOR.get("/api/contacto/asuntos").json()
    comprobar("Hay 3 asuntos: Consulta, Reclamo y Sugerencia",
              [a["nombre"] for a in datos["asuntos"]] == ["Consulta", "Reclamo", "Sugerencia"])

    mensaje = {"asunto": "Consulta", "nombre": "Cliente de prueba",
               "email": "Prueba@Example.com", "id_ciudad": 1,
               "descripcion": "Quisiera saber si tendran tallas XXL"}

    with mock.patch.object(contacto._repo, "registrar", wraps=contacto._repo.registrar) as registrar, \
         mock.patch.object(contacto._correo, "notificar_contacto_en_segundo_plano") as aviso:

        respuesta = NAVEGADOR.post("/api/contacto", mensaje, content_type="application/json")
        comprobar("POST /api/contacto responde 201",
                  respuesta.status_code == 201 and respuesta.json()["mensaje"] == "Mensaje enviado")
        comprobar("Se guarda con el correo en minusculas y sin cliente (no hay sesion)",
                  registrar.call_args.args == ("Consulta", 1, "Cliente de prueba",
                                               "prueba@example.com",
                                               "Quisiera saber si tendran tallas XXL", None))
        comprobar("Se avisa por correo con el nombre de la ciudad",
                  aviso.call_count == 1 and aviso.call_args.args[0]["ciudad"] == "Cuenca")

        logging.disable(logging.WARNING)  # los errores siguientes son a proposito
        casos = [("asunto", "Otro"), ("nombre", "Al"),
                 ("email", "no-es-un-correo"), ("descripcion", "Hola"), ("id_ciudad", "abc")]
        for campo, valor in casos:
            respuesta = NAVEGADOR.post("/api/contacto", {**mensaje, campo: valor},
                                       content_type="application/json")
            comprobar(f"{campo} invalido: 400 que senala el campo {campo}",
                      respuesta.status_code == 400 and respuesta.json()["campo"] == campo)
        comprobar("Ningun mensaje invalido llega a la base", registrar.call_count == 1)

        respuesta = NAVEGADOR_ESTRICTO.post("/api/contacto", mensaje,
                                            content_type="application/json")
        comprobar("Sin token CSRF el mensaje se rechaza con 403",
                  respuesta.status_code == 403 and registrar.call_count == 1)

        respuesta = NAVEGADOR.get("/api/contacto")
        comprobar("GET /api/contacto no se permite: solo POST",
                  respuesta.status_code == 405 and respuesta["Allow"] == "POST")
        logging.disable(logging.NOTSET)


def main():
    print()
    print("#" * 66)
    print("#  RED GOAT EYES - Prueba de la API en Django")
    print("#" * 66)

    with transaction.atomic():
        probar_catalogos()
        probar_errores_http()
        probar_traduccion()
        probar_ayudantes()
        probar_productos()
        probar_contacto()
        transaction.set_rollback(True)

    print()
    print("=" * 66)
    print(f"  RESULTADO: {TOTAL - FALLOS} de {TOTAL} comprobaciones superadas")
    print("=" * 66)
    print()
    return 1 if FALLOS else 0


if __name__ == "__main__":
    sys.exit(main())
