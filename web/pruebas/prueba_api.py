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
from importlib import import_module
from unittest import mock

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django

django.setup()

from api.errores import CODIGOS_HTTP, ErroresApiMiddleware
from api.respuestas import leer_json, parametro_entero
from api.sesion import requiere_admin, requiere_sesion
from api.vistas import contacto, pedidos
from django.conf import settings
from django.db import transaction
from django.http import JsonResponse
from django.test import Client, RequestFactory
from nucleo.database import (
    ErrorBaseDatos,
    consultar_uno_admin,
    consultar_valor,
    ejecutar,
)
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
    disponibles = consultar_valor("SELECT COUNT(*) FROM v_catalogo_publico WHERE disponible")
    comprobar(f"GET /api/productos devuelve los {disponibles} productos disponibles",
              respuesta.status_code == 200
              and datos["total"] == disponibles == len(datos["productos"]) > 0)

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

# ---------------- 5C: decoradores de sesion ----------------
# Se prueban sobre una vista de mentira; la sesion se simula con un diccionario
def probar_decoradores():
    titulo("DECORADORES: requiere_sesion y requiere_admin")

    def vista(request):
        return JsonResponse({"ok": True})

    def pedir(vista_protegida, sesion):
        peticion = FABRICA.get("/api/x")
        peticion.session = sesion
        return vista_protegida(peticion)

    def error(respuesta):
        return json.loads(respuesta.content).get("error")

    anonimo = {}
    cliente = {"id_usuario": 10, "rol": "cliente"}
    admin_consulta = {"id_usuario": 20, "rol": "administrador", "nivel_acceso": 1}
    admin_total = {"id_usuario": 21, "rol": "administrador", "nivel_acceso": 3}

    con_sesion = requiere_sesion(vista)
    admin_nivel_2 = requiere_admin(nivel_minimo=2)(vista)

    respuesta = pedir(con_sesion, anonimo)
    comprobar("requiere_sesion: sin sesion responde 401 SIN_SESION",
              respuesta.status_code == 401 and error(respuesta) == "SIN_SESION")
    comprobar("requiere_sesion: un cliente pasa", pedir(con_sesion, cliente).status_code == 200)

    respuesta = pedir(admin_nivel_2, anonimo)
    comprobar("requiere_admin: sin sesion responde 401", respuesta.status_code == 401)
    respuesta = pedir(admin_nivel_2, cliente)
    comprobar("requiere_admin: un cliente recibe 403 PERMISO_DENEGADO",
              respuesta.status_code == 403 and error(respuesta) == "PERMISO_DENEGADO")
    comprobar("requiere_admin(2): un admin de nivel 1 recibe 403",
              pedir(admin_nivel_2, admin_consulta).status_code == 403)
    comprobar("requiere_admin(2): un admin de nivel 3 pasa",
              pedir(admin_nivel_2, admin_total).status_code == 200)


# ---------------- 5C: cuentas, como lo haria el navegador ----------------
# Este navegador exige CSRF como uno real: primero pide /api/auth/sesion
# para recibir la cookie csrftoken y despues la manda en la cabecera
# X-CSRFToken de cada POST. Es justo lo que hara rgeApi() en la fase 6.
def probar_cuentas():
    titulo("CUENTAS: registro, sesion, direcciones, login y logout")
    navegador = Client(enforce_csrf_checks=True, HTTP_HOST="localhost")

    def enviar(ruta, datos=None):
        return navegador.post(ruta, datos or {}, content_type="application/json",
                              HTTP_X_CSRFTOKEN=navegador.cookies["csrftoken"].value)

    def sesion_actual():
        return navegador.get("/api/auth/sesion").json()

    logging.disable(logging.WARNING)  # los errores de esta seccion son a proposito

    comprobar("Sin login, /api/auth/sesion dice autenticado false",
              sesion_actual() == {"autenticado": False, "usuario": None})
    comprobar("Esa primera visita deja la cookie csrftoken", "csrftoken" in navegador.cookies)
    token_viejo = navegador.cookies["csrftoken"].value

    # --- Registro ---
    cuenta = {"email": "api.prueba@example.com", "password": "clave-segura-123",
              "nombres": "Cliente", "apellidos": "Prueba Api", "cedula": "1712345675",
              "telefono": "0991234567", "id_ciudad": 1}
    respuesta = enviar("/api/auth/registro", cuenta)
    usuario = respuesta.json().get("usuario") or {}
    comprobar("POST /api/auth/registro crea la cuenta: 201 con rol cliente",
              respuesta.status_code == 201 and usuario.get("rol") == "cliente")
    comprobar("El registro deja la sesion abierta",
              sesion_actual()["usuario"]["email"] == cuenta["email"])
    comprobar("La cookie de sesion es HttpOnly (el JavaScript no puede leerla)",
              bool(navegador.cookies["sessionid"]["httponly"]))
    comprobar("El token CSRF cambia al iniciar sesion",
              navegador.cookies["csrftoken"].value != token_viejo)
    respuesta = navegador.post("/api/auth/logout", HTTP_X_CSRFTOKEN=token_viejo)
    comprobar("El token de antes del login ya no sirve: 403", respuesta.status_code == 403)

    respuesta = enviar("/api/auth/registro", cuenta)
    comprobar("Registrar el mismo correo otra vez: 409 USUARIO_DUPLICADO",
              respuesta.status_code == 409 and respuesta.json()["error"] == "USUARIO_DUPLICADO")
    respuesta = enviar("/api/auth/registro", {**cuenta, "email": "otro@example.com",
                                              "password": "corta"})
    comprobar("Una contrasena corta: 400 que senala el campo password",
              respuesta.status_code == 400 and respuesta.json()["campo"] == "password")

    # --- Direcciones ---
    comprobar("Un cliente nuevo no tiene direcciones",
              navegador.get("/api/auth/direcciones").json()["total"] == 0)
    direccion = {"id_ciudad": 1, "calle_principal": "Av. Remigio Crespo",
                 "calle_secundaria": "Agustin Cueva", "numeracion": "4-56",
                 "referencia": "Frente al parque", "es_principal": True}
    respuesta = enviar("/api/auth/direcciones", direccion)
    comprobar("POST /api/auth/direcciones la crea: 201 con su id",
              respuesta.status_code == 201 and respuesta.json()["id_direccion"] is not None)
    datos = navegador.get("/api/auth/direcciones").json()
    comprobar("Ahora tiene 1 direccion y es la principal",
              datos["total"] == 1 and datos["direcciones"][0]["es_principal"] is True)
    respuesta = enviar("/api/auth/direcciones", {**direccion, "calle_principal": "Av."})
    comprobar("Una calle demasiado corta: 400 que senala calle_principal",
              respuesta.status_code == 400 and respuesta.json()["campo"] == "calle_principal")

    # --- Contacto con sesion ---
    with mock.patch.object(contacto._repo, "registrar", wraps=contacto._repo.registrar) as registrar, \
         mock.patch.object(contacto._correo, "notificar_contacto_en_segundo_plano"):
        enviar("/api/contacto", {"asunto": "Reclamo", "nombre": "Cliente Prueba Api",
                                 "email": cuenta["email"], "id_ciudad": 1,
                                 "descripcion": "Mi pedido llego con un dia de retraso"})
        comprobar("Con sesion, el mensaje de contacto queda ligado al cliente",
                  registrar.call_args.args[5] == usuario["id_usuario"])

    # --- Logout y login ---
    respuesta = enviar("/api/auth/logout")
    comprobar("POST /api/auth/logout cierra la sesion",
              respuesta.status_code == 200 and sesion_actual()["autenticado"] is False)
    respuesta = navegador.get("/api/auth/direcciones")
    comprobar("Sin sesion, las direcciones responden 401 SIN_SESION",
              respuesta.status_code == 401 and respuesta.json()["error"] == "SIN_SESION")

    respuesta = enviar("/api/auth/login", {"email": cuenta["email"], "password": "otra-clave"})
    comprobar("Login con clave incorrecta: 401 CREDENCIALES_INVALIDAS",
              respuesta.status_code == 401
              and respuesta.json()["error"] == "CREDENCIALES_INVALIDAS")
    respuesta = enviar("/api/auth/login", {"email": "API.Prueba@Example.com",
                                           "password": cuenta["password"]})
    comprobar("Login correcto, aunque el correo venga con mayusculas",
              respuesta.status_code == 200
              and respuesta.json()["usuario"]["id_usuario"] == usuario["id_usuario"])

    # --- El administrador creado por 09_administrador.sh ---
    enviar("/api/auth/logout")
    respuesta = enviar("/api/auth/login", {"email": os.environ.get("RGE_ADMIN_EMAIL"),
                                           "password": os.environ.get("RGE_ADMIN_PASSWORD")})
    actual = sesion_actual()["usuario"] or {}
    comprobar("El administrador del .env entra con rol administrador y nivel 3",
              respuesta.status_code == 200 and actual.get("rol") == "administrador"
              and actual.get("nivel_acceso") == 3)

    logging.disable(logging.NOTSET)

# ---------------- 5D: la compra ----------------
# Abre un navegador que exige CSRF y devuelve una funcion para hacer
# POST con el token, como hara rgeApi() en la fase 6
def abrir_navegador():
    navegador = Client(enforce_csrf_checks=True, HTTP_HOST="localhost")
    navegador.get("/api/auth/sesion")

    def enviar(ruta, datos=None):
        return navegador.post(ruta, datos or {}, content_type="application/json",
                              HTTP_X_CSRFTOKEN=navegador.cookies["csrftoken"].value)
    return navegador, enviar


def probar_compra():
    titulo("COMPRA: calcular, metodos de pago, pedido y consultas")
    logging.disable(logging.CRITICAL)  # los errores de esta seccion son a proposito

    talla_m = NAVEGADOR.get("/api/productos/RGE-HOO-004").json()["tallas"][1]
    id_talla, stock_antes = talla_m["id_producto_talla"], talla_m["stock"]
    items = [{"id_producto_talla": id_talla, "cantidad": 2}]

    metodos = NAVEGADOR.get("/api/pedidos/metodos-pago").json()["metodos"]
    comprobar("GET /api/pedidos/metodos-pago devuelve los metodos de pago", len(metodos) > 0)

    respuesta = NAVEGADOR.post("/api/pedidos/calcular", {"items": items},
                               content_type="application/json")
    calculo = respuesta.json()
    comprobar("Calcular no pide sesion: 2 COLD SPIRIT = 70.00 + IVA 10.50 = 80.50",
              respuesta.status_code == 200 and calculo["subtotal"] == 70.0
              and calculo["iva"] == 10.5 and calculo["total"] == 80.5)
    respuesta = NAVEGADOR.post("/api/pedidos/calcular",
                               {"items": [{"id_producto_talla": id_talla, "cantidad": 999}]},
                               content_type="application/json")
    comprobar("Calcular mas de lo que hay en stock: 409 STOCK_INSUFICIENTE",
              respuesta.status_code == 409 and respuesta.json()["error"] == "STOCK_INSUFICIENTE")

    respuesta = NAVEGADOR.post("/api/pedidos", {"items": items}, content_type="application/json")
    comprobar("Comprar sin sesion: 401 SIN_SESION", respuesta.status_code == 401)

    navegador, enviar = abrir_navegador()
    cuenta = {"email": "comprador@example.com", "password": "clave-segura-123",
              "nombres": "Comprador", "apellidos": "De Prueba", "cedula": "0926687856",
              "telefono": "0991234567", "id_ciudad": 1}
    enviar("/api/auth/registro", cuenta)
    compra = {"email": cuenta["email"], "id_metodo_pago": metodos[0]["id_metodo"],
              "direccion": "Av. Solano 1-23", "id_ciudad": 1, "items": items}

    # El envio del recibo se reemplaza por un espia: no sale ningun correo real
    with mock.patch.object(pedidos._correo, "enviar_pendientes_en_segundo_plano") as recibo:
        respuesta = enviar("/api/pedidos", compra)
        pedido = respuesta.json().get("pedido") or {}
        comprobar("POST /api/pedidos registra la compra: 201 en estado Pagado",
                  respuesta.status_code == 201 and pedido.get("estado") == "Pagado")
        comprobar("Se cobra exactamente lo que dijo /calcular",
                  pedido.get("total") == calculo["total"])
        comprobar("Se lanza el envio del recibo", recibo.call_count == 1)
        talla_m = NAVEGADOR.get("/api/productos/RGE-HOO-004").json()["tallas"][1]
        comprobar(f"El stock de la talla M bajo de {stock_antes} a {stock_antes - 2}",
                  talla_m["stock"] == stock_antes - 2)

        respuesta = enviar("/api/pedidos", {**compra, "items": []})
        comprobar("Comprar con el carrito vacio: 400 CARRITO_VACIO",
                  respuesta.status_code == 400 and respuesta.json()["error"] == "CARRITO_VACIO")
        respuesta = enviar("/api/pedidos",
                           {**compra, "items": [{"id_producto_talla": id_talla, "cantidad": 999}]})
        comprobar("Comprar mas de lo que hay: 409 STOCK_INSUFICIENTE (lo que espera pago.js)",
                  respuesta.status_code == 409
                  and respuesta.json()["error"] == "STOCK_INSUFICIENTE")
        comprobar("Ese intento no crea otro pedido",
                  navegador.get("/api/pedidos/mios").json()["total"] == 1)
        dos_lineas = [{"id_producto_talla": id_talla, "cantidad": 10}] * 2
        respuesta = enviar("/api/pedidos", {**compra, "items": dos_lineas})
        comprobar("Dos lineas de 10 con solo 18 en stock: la base las frena con 409",
                  respuesta.status_code == 409
                  and navegador.get("/api/pedidos/mios").json()["total"] == 1)

        datos = navegador.get("/api/pedidos/mios").json()
        comprobar("GET /api/pedidos/mios muestra su pedido",
                  datos["total"] == 1
                  and datos["pedidos"][0]["codigo_pedido"] == pedido["codigo_pedido"])
        ruta = "/api/pedidos/" + pedido["codigo_pedido"]
        comprobar("El cliente ve el detalle de su pedido", navegador.get(ruta).status_code == 200)
        comprobar("Un pedido que no existe: 404",
                  navegador.get("/api/pedidos/RGE-2000-9999").status_code == 404)

        otro, enviar_otro = abrir_navegador()
        enviar_otro("/api/auth/registro", {**cuenta, "email": "otro.cliente@example.com",
                                           "cedula": "1710034065"})
        respuesta = otro.get(ruta)
        comprobar("Otro cliente no puede ver ese pedido: 403 PERMISO_DENEGADO",
                  respuesta.status_code == 403 and respuesta.json()["error"] == "PERMISO_DENEGADO")

        admin, enviar_admin = abrir_navegador()
        enviar_admin("/api/auth/login", {"email": os.environ.get("RGE_ADMIN_EMAIL"),
                                         "password": os.environ.get("RGE_ADMIN_PASSWORD")})
        comprobar("El administrador si puede ver cualquier pedido",
                  admin.get(ruta).status_code == 200)
        respuesta = enviar_admin("/api/pedidos", compra)
        comprobar("El administrador no puede comprar: 403", respuesta.status_code == 403)
        comprobar("Solo se lanzo un recibo: el de la compra buena", recibo.call_count == 1)

    logging.disable(logging.NOTSET)

# ---------------- Errores de PostgreSQL con su codigo HTTP ----------------
# En PostgreSQL, un error deja la transaccion inutilizable hasta deshacerlo.
# Por eso cada error se provoca dentro de un SAVEPOINT (transaction.atomic):
# al fallar, solo se deshace ese pedazo y la prueba puede seguir.
def provocar(sql):
    try:
        with transaction.atomic():
            ejecutar(sql)
    except ErrorBaseDatos as error:
        return error
    return None


def probar_errores_postgresql():
    titulo("ERRORES DE POSTGRESQL: codigo correcto y mensaje en espanol")
    logging.disable(logging.CRITICAL)  # todos estos errores son a proposito

    casos = [
        ("RAISE de una regla de negocio", "REGLA_NEGOCIO", 409, "Regla de prueba",
         "DO $$ BEGIN RAISE EXCEPTION 'Regla de prueba'; END $$"),
        ("RAISE ... unique_violation", "DUPLICADO", 409, "Cedula repetida de prueba",
         "DO $$ BEGIN RAISE EXCEPTION 'Cedula repetida de prueba' "
         "USING ERRCODE = 'unique_violation'; END $$"),
        ("RAISE ... no_data_found", "NO_ENCONTRADO", 404, "No existe el pedido de prueba",
         "DO $$ BEGIN RAISE EXCEPTION 'No existe el pedido de prueba' "
         "USING ERRCODE = 'no_data_found'; END $$"),
        ("RAISE ... insufficient_privilege", "PERMISO_DENEGADO", 403, "Nivel insuficiente de prueba",
         "DO $$ BEGIN RAISE EXCEPTION 'Nivel insuficiente de prueba' "
         "USING ERRCODE = 'insufficient_privilege'; END $$"),
        ("Clave foranea real (cliente inexistente)", "REFERENCIA_INVALIDA", 400,
         "El registro referenciado no existe",
         "INSERT INTO direccion_envio (id_cliente, id_ciudad, calle_principal) "
         "VALUES (999999, 1, 'Calle de prueba')"),
        ("Permiso real que falta (rge_flask no lee mensajes)", "ERROR_BASE_DATOS", 500,
         "La aplicacion no tiene permisos para esta operacion",
         "SELECT * FROM mensaje_contacto"),
    ]
    for nombre, codigo, estado, mensaje, sql in casos:
        error = provocar(sql)
        comprobar(f"{nombre}: {codigo} -> {estado}",
                  error is not None and error.codigo == codigo
                  and CODIGOS_HTTP[error.codigo] == estado and error.mensaje == mensaje)

    # Registrar una cedula que ya existe: el RAISE del procedimiento llega con su mensaje
    navegador, enviar = abrir_navegador()
    with transaction.atomic():
        respuesta = enviar("/api/auth/registro", {
            "email": "cedula.repetida@example.com", "password": "clave-segura-123",
            "nombres": "Cedula", "apellidos": "Repetida", "cedula": "1712345675",
            "telefono": "0991234567", "id_ciudad": 1})
        transaction.set_rollback(True)  # deshace el error de la base solo hasta aqui
    comprobar("Cedula repetida al registrarse: 409 DUPLICADO con el mensaje del procedimiento",
              respuesta.status_code == 409 and respuesta.json()["error"] == "DUPLICADO"
              and "cedula" in respuesta.json()["mensaje"])
    logging.disable(logging.NOTSET)

# ---------------- 5E: panel de administracion ----------------
RUTAS_PANEL = [
    "/api/productos/inventario", "/api/contacto/mensajes", "/api/pedidos/todos",
    "/api/pedidos/correos/estado", "/api/reportes/resumen", "/api/reportes/ventas",
    "/api/reportes/clientes", "/api/reportes/stock", "/api/reportes/mensajes",
]


# Para una peticion que provoca un error dentro de PostgreSQL (ver provocar):
# corre en un SAVEPOINT que se deshace al terminar. "peticion" es una
# funcion sin argumentos (lambda) que hace la llamada.
def aislado(peticion):
    with transaction.atomic():
        respuesta = peticion()
        transaction.set_rollback(True)
    return respuesta


def parchar(navegador, ruta, datos):
    return navegador.patch(ruta, datos, content_type="application/json",
                           HTTP_X_CSRFTOKEN=navegador.cookies["csrftoken"].value)


def probar_panel():
    titulo("PANEL: inventario, reposicion, pedidos, correos y reportes")
    logging.disable(logging.CRITICAL)  # los errores de esta seccion son a proposito

    cliente, enviar_cliente = abrir_navegador()
    enviar_cliente("/api/auth/registro", {
        "email": "cliente.panel@example.com", "password": "clave-segura-123",
        "nombres": "Cliente", "apellidos": "Del Panel", "cedula": "0102030400",
        "telefono": "0991234567", "id_ciudad": 1})
    admin, enviar_admin = abrir_navegador()
    enviar_admin("/api/auth/login", {"email": os.environ.get("RGE_ADMIN_EMAIL"),
                                     "password": os.environ.get("RGE_ADMIN_PASSWORD")})

    # --- Proteccion de las rutas del panel ---
    comprobar(f"Las {len(RUTAS_PANEL)} rutas del panel piden sesion: 401 sin login",
              all(NAVEGADOR.get(r).status_code == 401 for r in RUTAS_PANEL))
    comprobar("Un cliente recibe 403 en todas",
              all(cliente.get(r).status_code == 403 for r in RUTAS_PANEL))
    respuestas = [admin.get(r) for r in RUTAS_PANEL]
    comprobar("El administrador recibe 200 en JSON en todas",
              all(r.status_code == 200 and es_json(r) for r in respuestas))

    # --- Inventario y reposicion ---
    datos = admin.get("/api/productos/inventario").json()
    combinaciones = consultar_valor("""SELECT COUNT(*) FROM producto_talla pt
                                       JOIN producto p USING (id_producto) WHERE p.activo""")
    comprobar(f"El inventario trae las {combinaciones} combinaciones de producto y talla activas",
              datos["total"] == combinaciones == len(datos["inventario"]) > 0)

    talla_m = NAVEGADOR.get("/api/productos/RGE-HOO-004").json()["tallas"][1]
    antes = talla_m["stock"]
    reposicion = {"codigo_producto": "RGE-HOO-004", "codigo_talla": "M", "cantidad": 5}
    respuesta = enviar_admin("/api/productos/reponer", reposicion)
    producto = respuesta.json().get("producto") or {}
    comprobar(f"Reponer 5 de COLD SPIRIT talla M: {antes} -> {antes + 5}",
              respuesta.status_code == 200 and producto.get("talla") == "M"
              and producto.get("stock") == antes + 5)
    respuesta = enviar_admin("/api/productos/reponer", {**reposicion, "cantidad": 0})
    comprobar("Reponer 0 unidades: 400 que senala el campo cantidad",
              respuesta.status_code == 400 and respuesta.json()["campo"] == "cantidad")
    respuesta = aislado(lambda: enviar_admin("/api/productos/reponer",
                                             {**reposicion, "codigo_producto": "RGE-XXX-999"}))
    comprobar("Reponer un producto que no existe: 404 con el mensaje del procedimiento",
              respuesta.status_code == 404 and "RGE-XXX-999" in respuesta.json()["mensaje"])
    respuesta = enviar_cliente("/api/productos/reponer", reposicion)
    comprobar("Un cliente no puede reponer stock: 403", respuesta.status_code == 403)

    # --- Pedidos y cambio de estado ---
    metodo = NAVEGADOR.get("/api/pedidos/metodos-pago").json()["metodos"][0]["id_metodo"]
    with mock.patch.object(pedidos._correo, "enviar_pendientes_en_segundo_plano"):
        respuesta = enviar_cliente("/api/pedidos", {
            "email": "cliente.panel@example.com", "id_metodo_pago": metodo,
            "direccion": "Av. del Panel 5-67", "id_ciudad": 1,
            "items": [{"id_producto_talla": talla_m["id_producto_talla"], "cantidad": 1}]})
    codigo = respuesta.json()["pedido"]["codigo_pedido"]
    datos = admin.get("/api/pedidos/todos").json()
    comprobar("GET /api/pedidos/todos incluye el pedido nuevo",
              codigo in [p["codigo_pedido"] for p in datos["pedidos"]])

    ruta = f"/api/pedidos/{codigo}/estado"
    respuesta = parchar(admin, ruta, {"estado": "En preparacion"})
    comprobar("PATCH de Pagado a En preparacion: 200",
              respuesta.status_code == 200
              and respuesta.json()["pedido"]["estado"] == "En preparacion")
    respuesta = aislado(lambda: parchar(admin, ruta, {"estado": "Entregado"}))
    comprobar("Saltar de En preparacion a Entregado: 409 REGLA_NEGOCIO",
              respuesta.status_code == 409 and respuesta.json()["error"] == "REGLA_NEGOCIO"
              and "Transicion no permitida" in respuesta.json()["mensaje"])
    respuesta = aislado(lambda: parchar(admin, ruta, {"estado": "Inventado"}))
    comprobar("Un estado que no existe: 400 con el mensaje del procedimiento",
              respuesta.status_code == 400 and "no existe" in respuesta.json()["mensaje"])
    respuesta = aislado(lambda: parchar(admin, "/api/pedidos/RGE-2000-9999/estado",
                                        {"estado": "Enviado"}))
    comprobar("Cambiar el estado de un pedido que no existe: 404",
              respuesta.status_code == 404)
    comprobar("Un cliente no puede cambiar estados: 403",
              parchar(cliente, ruta, {"estado": "Cancelado"}).status_code == 403)
    comprobar("GET en la ruta de estado no se permite: 405",
              admin.get(ruta).status_code == 405)

    # --- Cola de correos (sin conectarse a Gmail de verdad) ---
    estado_smtp = {"configurado": False, "conectado": False, "mensaje": "prueba"}
    with mock.patch.object(pedidos._correo, "probar_conexion", return_value=estado_smtp):
        comprobar("GET /api/pedidos/correos/estado responde el estado del SMTP",
                  admin.get("/api/pedidos/correos/estado").json() == estado_smtp)
    resumen_cola = {"pendientes": 0, "enviados": 0, "fallidos": 0, "detalles": []}
    with mock.patch.object(pedidos._correo, "enviar_pendientes",
                           return_value=resumen_cola) as procesar:
        respuesta = enviar_admin("/api/pedidos/correos/procesar?limite=5")
        comprobar("POST correos/procesar?limite=5 procesa la cola con ese limite",
                  respuesta.status_code == 200 and procesar.call_args.args == (5,))

    # --- Reportes ---
    activos = consultar_valor("SELECT COUNT(*) FROM producto WHERE activo")
    comprobar(f"El resumen cuenta los {activos} productos activos",
              admin.get("/api/reportes/resumen").json().get("productos") == activos)
    respuesta = admin.get("/api/reportes/ventas?desde=2026-01-01&hasta=2026-12-31")
    comprobar("Ventas con rango de fechas: 200", respuesta.status_code == 200)
    respuesta = admin.get("/api/reportes/ventas?desde=13-12-2026")
    comprobar("Una fecha mal escrita: 400 que senala el campo desde",
              respuesta.status_code == 400 and respuesta.json()["campo"] == "desde")
    respuesta = admin.get("/api/reportes/clientes?limite=5")
    comprobar("El ranking de clientes respeta ?limite=5", respuesta.json()["total"] <= 5)
    respuesta = admin.get("/api/reportes/mensajes?hasta=2026-12-31")
    comprobar("Mensajes de contacto hasta una fecha: 200", respuesta.status_code == 200)

    logging.disable(logging.NOTSET)

# ---------------- 6F: marcar mensajes desde el panel ----------------
# Esta ruta escribe con la conexion del panel (rge_panel), que NO entra en el
# ROLLBACK de esta prueba. Por eso se prueba con un mensaje que no existe (el
# UPDATE real corre y no toca nada) y con un espia para el caso normal.
def navegador_con_sesion(**datos):
    navegador = Client(HTTP_HOST="localhost")
    sesion = import_module(settings.SESSION_ENGINE).SessionStore()
    sesion.update(datos)
    sesion.save()
    navegador.cookies[settings.SESSION_COOKIE_NAME] = sesion.session_key
    return navegador


# Hace un PATCH y devuelve solo el codigo HTTP
def codigo_patch(navegador, ruta, datos):
    return navegador.patch(ruta, datos, content_type="application/json").status_code


def probar_marcar_mensajes():
    titulo("PANEL: marcar mensajes como leidos o respondidos")
    logging.disable(logging.CRITICAL)  # los errores de esta seccion son a proposito

    puede_panel = consultar_uno_admin(
        "SELECT has_table_privilege(current_user, 'mensaje_contacto', 'UPDATE') AS puede")["puede"]
    puede_tienda = consultar_valor(
        "SELECT has_table_privilege(current_user, 'mensaje_contacto', 'UPDATE') AS puede")
    comprobar("En la base, el panel (rge_panel) puede modificar mensajes y la tienda (rge_flask) no",
              puede_panel is True and puede_tienda is False)

    ruta = "/api/contacto/mensajes/999999"
    cliente = navegador_con_sesion(id_usuario=10, email="ana@example.com", rol="cliente",
                                   nombre="Ana Lopez", nivel_acceso=0)
    admin = navegador_con_sesion(id_usuario=1, email="admin@example.com", rol="administrador",
                                 nombre="Felipe Campos", nivel_acceso=1)

    comprobar("Sin sesion: 401", codigo_patch(NAVEGADOR, ruta, {"accion": "leido"}) == 401)
    comprobar("Un cliente: 403", codigo_patch(cliente, ruta, {"accion": "leido"}) == 403)
    respuesta = NAVEGADOR_ESTRICTO.patch(ruta, {"accion": "leido"}, content_type="application/json")
    comprobar("Sin token CSRF: 403", respuesta.status_code == 403)

    respuesta = admin.patch(ruta, {"accion": "borrar"}, content_type="application/json")
    comprobar("Una accion que no existe: 400 que senala el campo accion",
              respuesta.status_code == 400 and respuesta.json()["campo"] == "accion")
    respuesta = admin.patch(ruta, {"accion": "leido"}, content_type="application/json")
    comprobar("Marcar leido un mensaje que no existe: 404 (el UPDATE real no toca nada)",
              respuesta.status_code == 404 and respuesta.json()["error"] == "NO_ENCONTRADO")
    respuesta = admin.patch(ruta, {"accion": "respondido"}, content_type="application/json")
    comprobar("Marcar respondido un mensaje que no existe: 404", respuesta.status_code == 404)
    comprobar("GET en esa ruta no se permite: 405", admin.get(ruta).status_code == 405)

    with mock.patch.object(contacto._repo, "marcar_leido", return_value=True) as leido, \
         mock.patch.object(contacto._repo, "marcar_respondido", return_value=True) as respondido:
        respuesta = admin.patch("/api/contacto/mensajes/7", {"accion": "leido"},
                                content_type="application/json")
        comprobar("Un admin de nivel 1 marca el mensaje 7 como leido: 200",
                  respuesta.status_code == 200 and respuesta.json()["estado"] == "Leido"
                  and leido.call_args.args == (7,))
        respuesta = admin.patch("/api/contacto/mensajes/7", {"accion": "respondido"},
                                content_type="application/json")
        comprobar("Y como respondido, guardando quien respondio (id 1)",
                  respuesta.status_code == 200 and respuesta.json()["estado"] == "Respondido"
                  and respondido.call_args.args == (7, 1))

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
        probar_decoradores()
        probar_cuentas()
        probar_compra()
        probar_errores_postgresql()
        probar_panel()
        probar_marcar_mensajes()
        transaction.set_rollback(True)

    print()
    print("=" * 66)
    print(f"  RESULTADO: {TOTAL - FALLOS} de {TOTAL} comprobaciones superadas")
    print("=" * 66)
    print()
    return 1 if FALLOS else 0


if __name__ == "__main__":
    sys.exit(main())
