# ============================================================
# PRUEBA DE LAS PAGINAS
# Pide cada pagina como lo haria el navegador y revisa el HTML que
# arma Jinja2: menu segun la sesion, enlaces, token CSRF y escapado.
# Crece en cada parte de la fase 6. Lo que escribe en la base
# se deshace al final con ROLLBACK.
#
# Uso:  docker compose exec web python pruebas/prueba_paginas.py
# ============================================================
import json
import logging
import os
import re
import sys
from importlib import import_module
from pathlib import Path
from unittest import mock

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django

django.setup()

from django.conf import settings
from django.contrib.staticfiles import finders
from django.db import transaction
from django.test import Client, override_settings
from nucleo.database import consultar_valor
from nucleo.models import Pedido
from nucleo.services import AuthService, PedidoService, ProductoService
from tienda import views

TOTAL = 0
FALLOS = 0

PAGINAS = {
    "/": "inicio",
    "/categorias/": "categorias",
    "/categorias/hoodies/": "categoria",
    "/productos/": "productos",
    "/login/": "login",
    "/registro/": "registro",
    "/carrito/": "carrito",
    "/contacto/": "contacto",
}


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


# Un navegador con una sesion ya abierta, sin pasar por el login:
# se firma la sesion igual que lo haria Django y se pone en la cookie
def navegador_con_sesion(**datos):
    navegador = Client(HTTP_HOST="localhost")
    sesion = import_module(settings.SESSION_ENGINE).SessionStore()
    sesion.update(datos)
    sesion.save()
    navegador.cookies[settings.SESSION_COOKIE_NAME] = sesion.session_key
    return navegador


def html(navegador, ruta="/"):
    return navegador.get(ruta).content.decode("utf-8")


# ---------------- 6A: estructura comun ----------------
def probar_estructura():
    titulo("ESTRUCTURA: todas las paginas heredan de base.html")
    navegador = Client(HTTP_HOST="localhost")
    respuestas = {ruta: navegador.get(ruta) for ruta in PAGINAS}
    comprobar(f"Las {len(PAGINAS)} paginas responden 200 en HTML",
              all(r.status_code == 200 and r["Content-Type"].startswith("text/html")
                  for r in respuestas.values()))
    comprobar("Todas tienen el menu, el pie y Bootstrap",
              all('id="menu-principal"' in r.content.decode() and "rge-footer" in r.content.decode()
                  and "bootstrap@5.3.3" in r.content.decode() for r in respuestas.values()))
    comprobar("Todas cargan carrito-contador.js desde /static/",
              all('src="/static/js/carrito-contador.js"' in r.content.decode()
                  for r in respuestas.values()))

    portada = respuestas["/"].content.decode()
    comprobar("La portada tiene el banner y los 4 beneficios",
              'class="hero"' in portada and portada.count('class="col benefit"') == 4)
    comprobar("El menu enlaza a las direcciones nuevas de Django",
              all(f'href="{ruta}"' in portada for ruta in
                  ("/categorias/", "/categorias/hoodies/", "/categorias/pantalones/",
                   "/categorias/accesorios/", "/productos/", "/contacto/", "/carrito/")))
    comprobar("Ya no quedan enlaces a .html", ".html\"" not in portada)
    comprobar("El enlace de la pagina actual se marca como activo",
              'nav-link active" href="/productos/"' in html(navegador, "/productos/"))
    logging.disable(logging.WARNING)  # el 404 es a proposito
    comprobar("Una pagina que no existe responde 404",
              navegador.get("/no-existe/").status_code == 404)
    logging.disable(logging.NOTSET)

    comprobar("Los archivos estaticos existen: rge.css, carrito-contador.js e imagenes",
              all(finders.find(archivo) for archivo in
                  ("css/rge.css", "js/carrito-contador.js", "img/banners/banner2.jpg",
                   "img/banners/RedGoatEyesBanner.png", "img/icons/RedGoatEyesIcon.png")))
    comprobar("menu.js ya no se usa (Bootstrap lo reemplaza)", not finders.find("js/menu.js"))


# ---------------- 6A: token CSRF ----------------
def probar_csrf():
    titulo("TOKEN CSRF: la pagina lo entrega para rgeApi()")
    navegador = Client(HTTP_HOST="localhost")
    portada = html(navegador)
    comprobar("Al abrir una pagina queda la cookie csrftoken", "csrftoken" in navegador.cookies)
    comprobar("La pagina trae <meta name=\"csrf-token\">", 'name="csrf-token"' in portada)

    navegador_real = Client(enforce_csrf_checks=True, HTTP_HOST="localhost")
    navegador_real.get("/")
    token = navegador_real.cookies["csrftoken"].value
    respuesta = navegador_real.post("/api/auth/logout", HTTP_X_CSRFTOKEN=token)
    comprobar("Con ese token un POST a la API pasa (200)", respuesta.status_code == 200)
    logging.disable(logging.WARNING)  # el 403 es a proposito
    respuesta = navegador_real.post("/api/auth/logout")
    logging.disable(logging.NOTSET)
    comprobar("Sin el token, el mismo POST se rechaza (403)", respuesta.status_code == 403)


# ---------------- 6A: menu segun la sesion ----------------
def probar_menu_usuario():
    titulo("MENU DEL USUARIO: lo arma el servidor segun la sesion")
    invitado = html(Client(HTTP_HOST="localhost"))
    comprobar("Invitado: ve Iniciar sesion y Crear cuenta",
              'href="/login/"' in invitado and 'href="/registro/"' in invitado)
    comprobar("Invitado: no ve Cerrar sesion ni el panel",
              'id="btn-salir"' not in invitado and 'href="/panel/"' not in invitado)

    cliente = html(navegador_con_sesion(id_usuario=10, email="ana@example.com", rol="cliente",
                                        nombre="Ana Lopez", nivel_acceso=0))
    comprobar("Cliente: ve su nombre, Mi carrito y Cerrar sesion",
              "Ana Lopez" in cliente and "Mi carrito" in cliente and 'id="btn-salir"' in cliente)
    comprobar("Cliente: no ve el panel ni Iniciar sesion",
              'href="/panel/"' not in cliente and 'href="/login/"' not in cliente)

    admin = html(navegador_con_sesion(id_usuario=1, email="admin@example.com",
                                      rol="administrador", nombre="Felipe Campos",
                                      nivel_acceso=3))
    comprobar("Administrador: ve el enlace al panel y su rol",
              'href="/panel/"' in admin and "rol-admin" in admin)
    comprobar("Administrador: no ve Mi carrito (no puede comprar)", "Mi carrito" not in admin)

    trampa = html(navegador_con_sesion(id_usuario=11, email="x@example.com", rol="cliente",
                                       nombre="<script>alert(1)</script>", nivel_acceso=0))
    comprobar("Un nombre con HTML se muestra escapado, no se ejecuta",
              "<script>alert(1)</script>" not in trampa
              and "&lt;script&gt;alert(1)&lt;/script&gt;" in trampa)


# ---------------- 6B: catalogo ----------------
# Cada tarjeta: su codigo y el texto de su precio, sacados del HTML
def tarjetas(pagina):
    return re.findall(r'data-codigo="([^"]+)".*?<p class="precio">(.*?)</p>', pagina, re.DOTALL)


def probar_catalogo():
    titulo("CATALOGO: categorias y tarjetas armadas desde la base")
    navegador = Client(HTTP_HOST="localhost")
    servicio = ProductoService()

    categorias = html(navegador, "/categorias/")
    comprobar("/categorias/ muestra las 3 categorias con enlace a su catalogo",
              categorias.count('class="card categoria') == 3
              and all(f'href="/categorias/{slug}/"' in categorias
                      for slug in ("hoodies", "pantalones", "accesorios")))
    comprobar("Las portadas de las categorias existen en static",
              all(finders.find(ruta) for ruta in
                  re.findall(r'src="/static/(img/categorias/[^"]+)"', categorias))
              and len(re.findall(r'src="/static/img/categorias/', categorias)) == 3)

    # Cuantos productos hay se pregunta a la base: asi la prueba sigue
    # sirviendo cuando agregas productos desde el panel
    productos = html(navegador, "/productos/")
    catalogo = servicio.catalogo()
    disponibles = consultar_valor("SELECT COUNT(*) FROM v_catalogo_publico WHERE disponible")
    comprobar(f"/productos/ muestra los {disponibles} productos disponibles de la base",
              len(tarjetas(productos)) == disponibles == len(catalogo) > 0)
    precios_api = {p["codigo"]: p["precio_final"] for p in catalogo}
    comprobar("El precio de cada tarjeta es el mismo que cobra la API",
              all(f"${precios_api[codigo]:.2f}" in texto for codigo, texto in tarjetas(productos)))
    estaticas = re.findall(r'<img src="/static/(img/productos/[^"]+)"', productos)
    subidas = re.findall(r'<img src="/media/(productos/[^"]+)"', productos)
    comprobar("Cada producto tiene su imagen y el archivo existe (en static o en media)",
              len(estaticas) + len(subidas) == disponibles
              and all(finders.find(ruta) for ruta in estaticas)
              and all((Path(settings.MEDIA_ROOT) / ruta).exists() for ruta in subidas))
    comprobar("La pagina trae la ficha (modal) y carga catalogo.js",
              productos.count('id="modal-producto"') == 1 and "/static/js/catalogo.js" in productos)
    comprobar("La portada no carga catalogo.js", "catalogo.js" not in html(navegador))

    hoodies = html(navegador, "/categorias/hoodies/")
    codigos = [codigo for codigo, _ in tarjetas(hoodies)]
    en_la_base = consultar_valor("""SELECT COUNT(*) FROM v_catalogo_publico
                                    WHERE disponible AND categoria_slug = 'hoodies'""")
    comprobar(f"/categorias/hoodies/ muestra solo los {en_la_base} hoodies disponibles",
              len(codigos) == en_la_base > 0 and all(c.startswith("RGE-HOO-") for c in codigos))
    comprobar("El titulo y la descripcion salen de la categoria",
              "<h1" in hoodies and ">Hoodies</h1>" in hoodies and "gramaje pesado" in hoodies)
    comprobar("En el menu, Categorias queda marcado como activo",
              "dropdown-toggle active" in hoodies)
    logging.disable(logging.WARNING)  # el 404 es a proposito
    comprobar("Una categoria que no existe responde 404",
              navegador.get("/categorias/no-existe/").status_code == 404)
    logging.disable(logging.NOTSET)

    # Producto inventado para probar lo que hoy no esta en la base:
    # agotado, en oferta y con un nombre que trae HTML
    falso = {"codigo": "RGE-TST-001", "nombre": "<b>Prueba</b>", "categoria": "Hoodies",
             "imagen": "assets/img/productos/Hoodie1.png", "alt": "", "disponible": False,
             "stock": 0, "en_oferta": True, "precio": 40.0, "precio_final": 30.0, "tallas": ["S"]}
    with mock.patch.object(views._productos, "catalogo", return_value=[falso]):
        pagina = html(navegador, "/productos/")
    comprobar("Un producto agotado muestra AGOTADO y su boton desactivado",
              "badge-stock agotado" in pagina and re.search(r"<button[^>]*\sdisabled", pagina))
    comprobar("Un producto en oferta muestra el precio anterior tachado",
              '<span class="precio-anterior">$40.00</span>' in pagina and "$30.00" in pagina)
    comprobar("Un nombre con HTML se muestra escapado",
              "<b>Prueba</b>" not in pagina and "&lt;b&gt;Prueba&lt;/b&gt;" in pagina)


# ---------------- 6C: login y registro ----------------
def probar_cuentas():
    titulo("CUENTAS: login y registro")
    navegador = Client(HTTP_HOST="localhost")

    login = html(navegador, "/login/")
    comprobar("/login/ trae el formulario y carga auth.js",
              'id="loginForm"' in login and "/static/js/auth.js" in login)
    comprobar("Despues de entrar va al catalogo, o al panel si es administrador",
              'data-destino="/productos/"' in login and 'data-panel="/panel/"' in login)
    comprobar("Sin ?destino=pago no aparece el aviso del carrito", "aviso-checkout" not in login)

    desde_carrito = html(navegador, "/login/?destino=pago")
    comprobar("Con ?destino=pago: aviso, vuelta al pago y enlace a registro que lo conserva",
              "aviso-checkout" in desde_carrito and 'data-destino="/pago/"' in desde_carrito
              and 'href="/registro/?destino=pago"' in desde_carrito)

    registro = html(navegador, "/registro/")
    ciudades = AuthService().obtener_ciudades()
    opciones = re.findall(r'<option value="(\d+)">', registro)
    comprobar(f"El registro trae las {len(ciudades)} ciudades de la base en el select",
              len(opciones) == len(ciudades) == 30)
    comprobar("La primera opcion obliga a elegir una ciudad",
              '<option value="">Seleccione una ciudad</option>' in registro)
    with open(finders.find("js/auth.js"), encoding="utf-8") as archivo:
        comprobar("auth.js ya no pide las ciudades a la API", "/ciudades" not in archivo.read())

    cliente = navegador_con_sesion(id_usuario=10, email="ana@example.com", rol="cliente",
                                   nombre="Ana Lopez", nivel_acceso=0)
    respuesta = cliente.get("/login/")
    comprobar("Un cliente con sesion que abre /login/ va directo al catalogo",
              respuesta.status_code == 302 and respuesta["Location"] == "/productos/")
    respuesta = cliente.get("/registro/?destino=pago")
    comprobar("Y si venia del carrito, va directo al pago",
              respuesta.status_code == 302 and respuesta["Location"] == "/pago/")
    admin = navegador_con_sesion(id_usuario=1, email="admin@example.com", rol="administrador",
                                 nombre="Felipe Campos", nivel_acceso=3)
    respuesta = admin.get("/login/")
    comprobar("Un administrador con sesion que abre /login/ va al panel",
              respuesta.status_code == 302 and respuesta["Location"] == "/panel/")


# ---------------- 6D: carrito, pago y comprobante ----------------
def probar_compra():
    titulo("COMPRA: carrito, pago y comprobante")
    invitado = Client(HTTP_HOST="localhost")
    cliente = navegador_con_sesion(id_usuario=10, email="ana@example.com", rol="cliente",
                                   nombre="Ana Lopez", nivel_acceso=0)
    admin = navegador_con_sesion(id_usuario=1, email="admin@example.com", rol="administrador",
                                 nombre="Felipe Campos", nivel_acceso=3)

    # --- Carrito ---
    carrito = html(invitado, "/carrito/")
    comprobar("/carrito/ carga carrito.js y muestra el IVA de la base (15%)",
              "/static/js/carrito.js" in carrito and "IVA (15%)" in carrito)
    comprobar("Sin sesion, Continuar al pago lleva al login",
              'href="/login/?destino=pago"' in carrito)
    comprobar("Con sesion de cliente, lleva directo al pago",
              'href="/pago/"' in html(cliente, "/carrito/"))
    del_admin = html(admin, "/carrito/")
    comprobar("Un administrador ve un aviso y no tiene boton de pagar",
              "no pueden comprar" in del_admin and 'id="btn-continuar"' not in del_admin)

    # --- Pago ---
    respuesta = invitado.get("/pago/")
    comprobar("/pago/ sin sesion manda al login antes de mostrar el formulario",
              respuesta.status_code == 302 and respuesta["Location"] == "/login/?destino=pago")
    respuesta = admin.get("/pago/")
    comprobar("/pago/ con un administrador vuelve al carrito",
              respuesta.status_code == 302 and respuesta["Location"] == "/carrito/")

    metodos = PedidoService().metodos_pago()
    guardada = [{"calle_principal": "Av. Solano 1-23"}]
    with mock.patch.object(views._auth, "obtener_direcciones", return_value=guardada):
        pago = html(cliente, "/pago/")
    comprobar("El pago trae el nombre y el correo de la sesion",
              'value="Ana Lopez"' in pago and 'value="ana@example.com"' in pago)
    comprobar("Y la direccion principal guardada del cliente", 'value="Av. Solano 1-23"' in pago)
    comprobar(f"Los {len(metodos)} metodos de pago salen de la base con su id",
              pago.count('name="metodo"') == len(metodos)
              and all(f'value="{m["id_metodo"]}"' in pago for m in metodos))
    comprobar("pago.js carga y el IVA es el de la base",
              "/static/js/pago.js" in pago and "IVA (15%)" in pago)

    with open(finders.find("js/carrito-contador.js"), encoding="utf-8") as archivo:
        comprobar("El JavaScript ya no tiene el IVA escrito a mano",
                  "RGE_IVA" not in archivo.read())
    comprobar("gracias.js ya no existe: el comprobante lo arma el servidor",
              not finders.find("js/gracias.js"))

    # --- Comprobante, con un pedido real que se deshace al final ---
    logging.disable(logging.WARNING)  # los 404 son a proposito
    with transaction.atomic():
        comprador = AuthService().registrar({
            "email": "comprobante@example.com", "password": "clave-segura-123",
            "nombres": "Cliente", "apellidos": "Comprobante", "cedula": "0926687856",
            "telefono": "0991234567", "id_ciudad": 1})
        talla_m = ProductoService().detalle("RGE-HOO-004")["tallas"][1]
        pedido = PedidoService().registrar(comprador.id_usuario, {
            "email": comprador.email, "id_metodo_pago": metodos[0]["id_metodo"],
            "direccion": "Av. Solano 1-23", "referencia": "Casa <b>roja</b>", "id_ciudad": 1,
            "items": [{"id_producto_talla": talla_m["id_producto_talla"], "cantidad": 2}]})

        ruta = f"/gracias/{pedido['codigo_pedido']}/"
        dueno = navegador_con_sesion(id_usuario=comprador.id_usuario, email=comprador.email,
                                     rol="cliente", nombre=comprador.nombre_completo,
                                     nivel_acceso=0)
        comprobante = html(dueno, ruta)
        comprobar("El dueno ve su comprobante con el codigo y el total cobrado ($80.50)",
                  pedido["codigo_pedido"] in comprobante and "$80.50" in comprobante)
        comprobar("Lista COLD SPIRIT talla M: 2 a $35.00 = $70.00",
                  "COLD SPIRIT" in comprobante and "<td>M</td>" in comprobante
                  and "$35.00" in comprobante and "$70.00" in comprobante)
        comprobar("La referencia con HTML se muestra escapada",
                  "Casa &lt;b&gt;roja&lt;/b&gt;" in comprobante)
        comprobar("Otro cliente recibe 404: ni siquiera sabe que el pedido existe",
                  cliente.get(ruta).status_code == 404)
        comprobar("El administrador si puede verlo", admin.get(ruta).status_code == 200)
        respuesta = invitado.get(ruta)
        comprobar("Sin sesion, manda al login",
                  respuesta.status_code == 302 and respuesta["Location"] == "/login/")
        comprobar("Un codigo que no existe responde 404",
                  dueno.get("/gracias/RGE-2000-9999/").status_code == 404)
        transaction.set_rollback(True)
    logging.disable(logging.NOTSET)

# ---------------- 6E: contacto ----------------
def probar_contacto():
    titulo("CONTACTO: asuntos y ciudades desde la base")
    invitado = html(Client(HTTP_HOST="localhost"), "/contacto/")

    comprobar("/contacto/ trae el formulario y carga validaciones.js",
              'id="contactForm"' in invitado and "/static/js/validaciones.js" in invitado)
    asuntos = re.findall(r'<option value="([A-Za-z]+)">', invitado)
    comprobar("Los asuntos salen de la base: Consulta, Reclamo y Sugerencia",
              asuntos == ["Consulta", "Reclamo", "Sugerencia"])
    comprobar("Las 30 ciudades vienen en el select desde el principio",
              len(re.findall(r'<option value="(\d+)">', invitado)) == 30)
    comprobar("Ya no hay campo de foto (nunca se enviaba)", 'type="file"' not in invitado)
    comprobar("Sin sesion, nombre y correo empiezan vacios",
              re.search(r'id="nombre"[^>]*value=""', invitado)
              and re.search(r'id="email"[^>]*value=""', invitado))

    cliente = html(navegador_con_sesion(id_usuario=10, email="ana@example.com", rol="cliente",
                                        nombre="Ana <Lopez>", nivel_acceso=0), "/contacto/")
    comprobar("Con sesion, el nombre y el correo ya vienen llenos (y escapados)",
              'value="Ana &lt;Lopez&gt;"' in cliente and 'value="ana@example.com"' in cliente)

    with open(finders.find("js/validaciones.js"), encoding="utf-8") as archivo:
        codigo = archivo.read()
    comprobar("validaciones.js ya no pide sesion, asuntos ni ciudades a la API",
              "rgeCargarSesion" not in codigo and "/ciudades" not in codigo
              and "/contacto/asuntos" not in codigo)

# ---------------- 6F: panel de administracion ----------------
def probar_panel():
    titulo("PANEL: solo administradores, con Bootstrap y botones segun el nivel")
    invitado = Client(HTTP_HOST="localhost")
    cliente = navegador_con_sesion(id_usuario=10, email="ana@example.com", rol="cliente",
                                   nombre="Ana Lopez", nivel_acceso=0)
    admin_total = navegador_con_sesion(id_usuario=1, email="admin@example.com",
                                       rol="administrador", nombre="Felipe Campos",
                                       nivel_acceso=3)
    admin_consulta = navegador_con_sesion(id_usuario=2, email="consulta@example.com",
                                          rol="administrador", nombre="Solo Consulta",
                                          nivel_acceso=1)

    respuesta = invitado.get("/panel/")
    comprobar("Sin sesion, /panel/ manda al login",
              respuesta.status_code == 302 and respuesta["Location"] == "/login/")
    respuesta = cliente.get("/panel/")
    comprobar("Un cliente que abre /panel/ vuelve a la portada",
              respuesta.status_code == 302 and respuesta["Location"] == "/")

    panel = html(admin_total, "/panel/")
    comprobar("El administrador ve las 5 pestanas de Bootstrap y carga admin.js",
              panel.count('data-bs-toggle="tab"') == 5 and "/static/js/admin.js" in panel)
    comprobar("Nivel 3: puede reponer stock y cambiar estados",
              'id="form-reponer"' in panel and "Cambiar estado</th>" in panel
              and 'data-puede-gestionar="si"' in panel)
    comprobar("Nivel 3: ve el boton Nuevo producto, la columna Acciones y el formulario",
              'id="btn-nuevo-producto"' in panel and "Acciones</th>" in panel
              and 'id="modal-producto"' in panel and 'data-puede-editar-productos="si"' in panel)
    campos = ("categoria", "genero", "nombre", "descripcion", "precio", "precio_oferta",
              "destacado", "material", "foto")
    comprobar("El formulario de productos usa los mismos nombres de campo que la API",
              all(f'name="{campo}"' in panel for campo in campos))
    comprobar("La foto solo acepta JPG, PNG o WebP",
              'accept="image/jpeg,image/png,image/webp"' in panel)
    bloque = re.search(r'<script type="application/json" id="transiciones">(.*?)</script>',
                       panel, re.DOTALL)
    comprobar("Las transiciones de estado llegan desde Pedido.TRANSICIONES",
              bloque and json.loads(bloque.group(1))
              == {estado: list(destinos) for estado, destinos in Pedido.TRANSICIONES.items()})
    comprobar("Cada pedido enlaza a su comprobante",
              'data-comprobante="/gracias/CODIGO/"' in panel)
    comprobar("El mensaje se abre en un modal con los botones de leido y respondido",
              'id="modal-mensaje"' in panel and 'id="btn-marcar-leido"' in panel
              and 'id="btn-marcar-respondido"' in panel)

    admin_operador = navegador_con_sesion(id_usuario=3, email="operador@example.com",
                                          rol="administrador", nombre="Solo Operador",
                                          nivel_acceso=2)
    operador = html(admin_operador, "/panel/")
    comprobar("Nivel 2: repone stock pero no crea, edita ni desactiva productos",
              'id="form-reponer"' in operador and 'id="btn-nuevo-producto"' not in operador
              and 'id="modal-producto"' not in operador and "Acciones</th>" not in operador
              and 'data-puede-editar-productos="no"' in operador and "nivel 3" in operador)

    consulta = html(admin_consulta, "/panel/")
    comprobar("Nivel 1: no ve el formulario de reponer ni la columna de cambiar estado",
              'id="form-reponer"' not in consulta and "Cambiar estado</th>" not in consulta
              and 'data-puede-gestionar="no"' in consulta and "nivel 2 o superior" in consulta)

    with open(finders.find("js/admin.js"), encoding="utf-8") as archivo:
        codigo = archivo.read()
    comprobar("admin.js ya no revisa la sesion ni maneja pestanas a mano",
              "rgeCargarSesion" not in codigo and "tab-btn" not in codigo and '.html"' not in codigo)
    comprobar("admin.js pide todos los productos a /productos/gestion y manda la foto con FormData",
              '"/productos/gestion"' in codigo and "new FormData(formProducto)" in codigo)
    comprobar("Ya no queda ninguna pagina provisional (Muy pronto)",
              not hasattr(views, "proximamente"))


# ---------------- 7E: modo produccion ----------------
# Con DEBUG=False Django usa las plantillas 404.html y 500.html. Aqui se
# fuerza DEBUG=False solo durante estas comprobaciones: asi la prueba
# sirve igual en modo desarrollo y en modo produccion.
def probar_produccion():
    titulo("PRODUCCION: paginas de error, WhiteNoise y ajustes de seguridad")
    navegador = Client(HTTP_HOST="localhost", raise_request_exception=False)
    logging.disable(logging.CRITICAL)  # los errores de esta seccion son a proposito

    with override_settings(DEBUG=False):
        respuesta = navegador.get("/no-existe/")
        pagina = respuesta.content.decode()
        comprobar("Una pagina que no existe: 404 con el menu y el pie de la tienda",
                  respuesta.status_code == 404 and "Página no encontrada" in pagina
                  and 'id="menu-principal"' in pagina and "rge-footer" in pagina)
        respuesta = navegador.get("/api/no-existe")
        comprobar("En la API, el 404 sigue llegando en JSON",
                  respuesta.status_code == 404 and respuesta.json()["error"] == "NO_ENCONTRADO")

        with mock.patch.object(views._productos, "categorias",
                               side_effect=RuntimeError("fallo de prueba")):
            respuesta = navegador.get("/categorias/")
        pagina = respuesta.content.decode()
        comprobar("Un error inesperado: 500 con su propia pagina y sin mostrar el detalle",
                  respuesta.status_code == 500 and "Algo salió mal" in pagina
                  and "fallo de prueba" not in pagina and "Traceback" not in pagina)
    logging.disable(logging.NOTSET)

    comprobar("WhiteNoise va justo despues de SecurityMiddleware",
              settings.MIDDLEWARE[:2] == ["django.middleware.security.SecurityMiddleware",
                                          "whitenoise.middleware.WhiteNoiseMiddleware"])
    comprobar("Los estaticos se juntan en web/staticfiles y se sirven comprimidos",
              settings.STATIC_ROOT == Path(settings.BASE_DIR) / "staticfiles"
              and settings.STORAGES["staticfiles"]["BACKEND"]
              == "whitenoise.storage.CompressedStaticFilesStorage")
    comprobar("Las cookies solo cifradas dependen de HTTPS, no de DEBUG",
              settings.SESSION_COOKIE_SECURE == settings.CSRF_COOKIE_SECURE == settings.HTTPS)
    comprobar("Los errores de Django quedan en los logs (docker compose logs web)",
              any(isinstance(h, logging.StreamHandler)
                  for h in logging.getLogger("django").handlers))

def main():
    print()
    print("#" * 66)
    print("#  RED GOAT EYES - Prueba de las paginas (Jinja2 + Bootstrap)")
    print("#" * 66)

    probar_estructura()
    probar_csrf()
    probar_menu_usuario()
    probar_catalogo()
    probar_cuentas()
    probar_compra()
    probar_contacto()
    probar_panel()
    probar_produccion()

    print()
    print("=" * 66)
    print(f"  RESULTADO: {TOTAL - FALLOS} de {TOTAL} comprobaciones superadas")
    print("=" * 66)
    print()
    return 1 if FALLOS else 0


if __name__ == "__main__":
    sys.exit(main())
