# ============================================================
# PRUEBA DE LAS PAGINAS
# Pide cada pagina como lo haria el navegador y revisa el HTML que
# arma Jinja2: menu segun la sesion, enlaces, token CSRF y escapado.
# Crece en cada parte de la fase 6. No escribe en la base.
#
# Uso:  docker compose exec web python pruebas/prueba_paginas.py
# ============================================================
import logging
import os
import re
import sys
from importlib import import_module
from unittest import mock

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django

django.setup()

from django.conf import settings
from django.contrib.staticfiles import finders
from django.test import Client
from nucleo.services import AuthService, ProductoService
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
    "/pago/": "pago",
    "/gracias/": "gracias",
    "/contacto/": "contacto",
    "/panel/": "panel",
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

    productos = html(navegador, "/productos/")
    catalogo = servicio.catalogo()
    comprobar("/productos/ muestra los 24 productos de la base",
              len(tarjetas(productos)) == 24 == len(catalogo))
    precios_api = {p["codigo"]: p["precio_final"] for p in catalogo}
    comprobar("El precio de cada tarjeta es el mismo que cobra la API",
              all(f"${precios_api[codigo]:.2f}" in texto for codigo, texto in tarjetas(productos)))
    imagenes = re.findall(r'<img src="/static/(img/productos/[^"]+)"', productos)
    comprobar("Las 24 imagenes de producto existen en static",
              len(imagenes) == 24 and all(finders.find(ruta) for ruta in imagenes))
    comprobar("La pagina trae la ficha (modal) y carga catalogo.js",
              productos.count('id="modal-producto"') == 1 and "/static/js/catalogo.js" in productos)
    comprobar("La portada no carga catalogo.js", "catalogo.js" not in html(navegador))

    hoodies = html(navegador, "/categorias/hoodies/")
    codigos = [codigo for codigo, _ in tarjetas(hoodies)]
    comprobar("/categorias/hoodies/ muestra solo los 8 hoodies",
              len(codigos) == 8 and all(c.startswith("RGE-HOO-") for c in codigos))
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

    print()
    print("=" * 66)
    print(f"  RESULTADO: {TOTAL - FALLOS} de {TOTAL} comprobaciones superadas")
    print("=" * 66)
    print()
    return 1 if FALLOS else 0


if __name__ == "__main__":
    sys.exit(main())
