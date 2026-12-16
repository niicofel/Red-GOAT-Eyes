# ============================================================
# PRUEBA DE LA GESTION DE PRODUCTOS (fase 7C)
# Fotos, precios, permisos y las rutas /api/productos/gestion...
#
# Crear y editar productos escribe con la conexion del panel
# (rge_panel), asi que aqui se deshacen LAS DOS conexiones al
# final con ROLLBACK. Las fotos se guardan en una carpeta
# temporal que se borra sola: tu web/media no se toca.
#
# Uso:  docker compose exec web python pruebas/prueba_productos.py
# ============================================================
import io
import logging
import os
import sys
import tempfile
from decimal import Decimal
from importlib import import_module
from pathlib import Path
from unittest import mock

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django

django.setup()

from api.vistas import productos as vistas_productos
from config.jinja2 import imagen
from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import transaction
from django.test import Client, override_settings
from nucleo.database import ErrorBaseDatos, consultar_todos_admin, consultar_uno_admin
from nucleo.services import FotoService
from nucleo.utils.excepciones import ErrorValidacion
from nucleo.utils.validadores import leer_casilla, validar_precio
from PIL import Image

TOTAL = 0
FALLOS = 0
NAVEGADOR = Client(HTTP_HOST="localhost")



# ---------------- Ayudantes ----------------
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


# Un navegador con una sesion ya abierta (sin pasar por el login)
def navegador_con_sesion(estricto=False, **datos):
    navegador = Client(HTTP_HOST="localhost", enforce_csrf_checks=estricto)
    sesion = import_module(settings.SESSION_ENGINE).SessionStore()
    sesion.update(datos)
    sesion.save()
    navegador.cookies[settings.SESSION_COOKIE_NAME] = sesion.session_key
    return navegador


def admin_de_nivel(nivel):
    return navegador_con_sesion(id_usuario=1, email="admin@example.com", rol="administrador",
                                nombre="Felipe Campos", nivel_acceso=nivel)


# Una foto de mentira hecha con Pillow, en memoria
def foto(ancho=800, alto=600, formato="PNG", modo="RGB", nombre=None, exif=None):
    memoria = io.BytesIO()
    extra = {"exif": exif} if exif is not None else {}
    color = (200, 30, 30, 128) if modo == "RGBA" else (200, 30, 30)  # RGBA: medio transparente
    Image.new(modo, (ancho, alto), color).save(memoria, formato, **extra)
    extension = {"JPEG": "jpg"}.get(formato, formato.lower())
    return SimpleUploadedFile(nombre or f"foto.{extension}", memoria.getvalue(),
                              content_type=f"image/{extension}")


# Devuelve el ErrorValidacion que lanza la funcion, o None si no lanzo nada
def error_de(funcion, *argumentos, **opciones):
    try:
        funcion(*argumentos, **opciones)
    except ErrorValidacion as error:
        return error
    return None


def fotos_guardadas(carpeta):
    destino = Path(carpeta) / "productos"
    return sorted(destino.glob("*.webp")) if destino.exists() else []


def fila_producto(codigo):
    return consultar_uno_admin("SELECT * FROM producto WHERE codigo = %s", (codigo,))


def contar_auditoria(tabla):
    return consultar_uno_admin("SELECT COUNT(*) AS n FROM auditoria WHERE tabla_afectada = %s",
                               (tabla,))["n"]


def ultimo_codigo(prefijo):
    fila = consultar_uno_admin("SELECT MAX(codigo) AS codigo FROM producto WHERE codigo LIKE %s",
                               (f"RGE-{prefijo}-%",))
    return fila["codigo"]


def siguiente(codigo):
    return f"{codigo[:8]}{int(codigo[8:]) + 1:03d}"


# Un formulario de alta valido; cada prueba cambia lo que necesita
def formulario(**cambios):
    datos = {
        "categoria": "hoodies",
        "nombre": "Hoodie de prueba Red Goat",
        "descripcion": "Hoodie oversize hecho solo para la prueba del panel",
        "precio": "45.00",
        "precio_oferta": "39.90",
        "material": "Algodon 400 gsm",
        "genero": "Unisex",
        "destacado": "on",
        "stock_S": "5",
        "stock_M": "10",
        "stock_L": "0",
    }
    datos.update(cambios)
    return {clave: valor for clave, valor in datos.items() if valor is not None}


def crear(navegador, datos, archivo="nueva"):
    if archivo == "nueva":
        archivo = foto()
    if archivo is not None:
        datos = {**datos, "foto": archivo}
    return navegador.post("/api/productos/gestion/nuevo", datos)



# ---------------- Ajustes, imagen() y la ruta /media/ ----------------
def probar_ajustes(carpeta):
    titulo("AJUSTES: carpeta media, imagen() y la ruta /media/")
    logging.disable(logging.CRITICAL)  # los 404, 405 y el intento de salir con ../ son a proposito

    comprobar("MEDIA_URL es /media/", settings.MEDIA_URL == "/media/")
    comprobar("imagen() sigue llevando el catalogo inicial a /static/",
              imagen("assets/img/productos/Hoodie1.png") == "/static/img/productos/Hoodie1.png")
    comprobar("imagen() lleva las fotos subidas a /media/",
              imagen("media/productos/abc.webp") == "/media/productos/abc.webp")

    destino = Path(carpeta) / "productos"
    destino.mkdir(parents=True, exist_ok=True)
    (destino / "prueba.webp").write_bytes(b"RIFF")

    respuesta = NAVEGADOR.get("/media/productos/prueba.webp")
    comprobar("GET /media/productos/prueba.webp: 200 como image/webp",
              respuesta.status_code == 200 and respuesta["Content-Type"] == "image/webp")
    comprobar("Una foto que no existe: 404",
              NAVEGADOR.get("/media/productos/no-existe.webp").status_code == 404)
    comprobar("No deja salir de la carpeta media con ../",
              NAVEGADOR.get("/media/../config/settings.py").status_code in (400, 404))
    comprobar("No lista el contenido de la carpeta",
              NAVEGADOR.get("/media/productos/").status_code == 404)
    comprobar("Solo acepta GET: POST da 405",
              NAVEGADOR.post("/media/productos/prueba.webp").status_code == 405)
    (destino / "prueba.webp").unlink()
    logging.disable(logging.NOTSET)



# ---------------- Precios y casillas ----------------
def probar_validadores():
    titulo("VALIDADORES: precios y casillas")

    comprobar("'35' es Decimal('35.00')", validar_precio("35") == Decimal("35.00"))
    comprobar("'35,5' (con coma) es Decimal('35.50')", validar_precio("35,5") == Decimal("35.50"))
    comprobar("Un precio opcional vacio es None", validar_precio("", obligatorio=False) is None)
    for valor, motivo in (("", "vacio y obligatorio"), ("0", "cero"), ("-3", "negativo"),
                          ("abc", "texto"), ("1.999", "tres decimales"),
                          ("10000", "mas de 9999.99"), ("NaN", "NaN"), ("Infinity", "infinito")):
        error = error_de(validar_precio, valor)
        comprobar(f"Rechaza un precio {motivo} ({valor!r})",
                  error is not None and error.campo == "precio")
    comprobar("Una casilla marcada ('on') es True", leer_casilla("on") is True)
    comprobar("Una casilla que no llego (None) es False", leer_casilla(None) is False)



# ---------------- Guardar fotos ----------------
def probar_fotos(carpeta):
    titulo("FOTOS: se revisan, se achican y se guardan como WebP")
    fotos = FotoService()

    ruta = fotos.guardar(foto(1600, 1000))
    guardada = Path(carpeta) / ruta.removeprefix("media/")
    comprobar("Devuelve una ruta media/productos/<32 letras>.webp",
              ruta.startswith("media/productos/") and len(Path(ruta).stem) == 32)
    with Image.open(guardada) as abierta:
        comprobar("El archivo queda como WebP", abierta.format == "WEBP")
        comprobar("Una foto de 1600x1000 se achica a 1200x750", abierta.size == (1200, 750))

    exif = Image.Exif()
    exif[0x0112] = 6               # orientacion: el celular la tomo girada
    exif[0x010E] = "dato oculto"   # descripcion escondida en la foto
    ruta = fotos.guardar(foto(400, 300, "JPEG", exif=exif))
    with Image.open(Path(carpeta) / ruta.removeprefix("media/")) as abierta:
        comprobar("Una foto girada del celular se endereza (400x300 -> 300x400)",
                  abierta.size == (300, 400))
        comprobar("Los datos ocultos (EXIF) se borran", len(abierta.getexif()) == 0)

    ruta = fotos.guardar(foto(500, 500, modo="RGBA"))
    with Image.open(Path(carpeta) / ruta.removeprefix("media/")) as abierta:
        comprobar("Un PNG con fondo transparente conserva la transparencia",
                  abierta.mode == "RGBA")

    antes = len(fotos_guardadas(carpeta))
    casos = (
        (None, "Elige una foto", "si no llega ninguna"),
        (SimpleUploadedFile("foto.png", b"esto no es una imagen", content_type="image/png"),
         "no es una imagen", "un texto disfrazado de .png"),
        (SimpleUploadedFile("foto.png", foto().read()[:200], content_type="image/png"),
         "no es una imagen", "un PNG cortado a la mitad"),
        (foto(400, 400, "GIF"), "JPG, PNG o WebP", "un GIF"),
        (foto(200, 800), "al menos 300 px", "una foto de 200 px de ancho"),
        (SimpleUploadedFile("foto.jpg", b"0" * (5 * 1024 * 1024 + 1), content_type="image/jpeg"),
         "5 MB", "una foto de mas de 5 MB"),
    )
    for archivo, texto, motivo in casos:
        error = error_de(fotos.guardar, archivo)
        comprobar(f"Rechaza {motivo}",
                  error is not None and error.campo == "foto" and texto in error.mensaje)
    comprobar("Ninguna foto rechazada deja un archivo", len(fotos_guardadas(carpeta)) == antes)

    estatica = Path(settings.BASE_DIR) / "static/img/productos/Hoodie1.png"
    fotos.borrar("assets/img/productos/Hoodie1.png")
    fotos.borrar("media/productos/../../config/settings.py")
    comprobar("borrar() nunca toca las imagenes del catalogo inicial ni sale de media",
              estatica.exists() and (Path(settings.BASE_DIR) / "config/settings.py").exists())
    ruta = fotos.guardar(foto())
    fotos.borrar(ruta)
    comprobar("borrar() si borra una foto subida",
              not (Path(carpeta) / ruta.removeprefix("media/")).exists())

    for archivo in fotos_guardadas(carpeta):
        archivo.unlink()



# ---------------- Permisos ----------------
def probar_permisos():
    titulo("PERMISOS: ver la lista (cualquier admin) y cambiar (nivel 3)")
    logging.disable(logging.CRITICAL)

    cliente = navegador_con_sesion(id_usuario=10, email="ana@example.com", rol="cliente",
                                   nombre="Ana Lopez", nivel_acceso=0)
    comprobar("GET /api/productos/gestion sin sesion: 401",
              NAVEGADOR.get("/api/productos/gestion").status_code == 401)
    comprobar("Un cliente: 403", cliente.get("/api/productos/gestion").status_code == 403)

    respuesta = admin_de_nivel(1).get("/api/productos/gestion")
    datos = respuesta.json()
    comprobar("Un admin de nivel 1 ve la lista: 200 con los 24 productos",
              respuesta.status_code == 200 and datos["total"] >= 24)
    primero = next(p for p in datos["productos"] if p["codigo"] == "RGE-HOO-001")
    comprobar("Cada producto trae activo, tallas, stock y la direccion de su foto",
              primero["activo"] is True and primero["tallas"] == ["S", "M", "L", "XL"]
              and isinstance(primero["stock"], int)
              and primero["imagen_url"].startswith("/static/img/productos/"))
    comprobar("Trae las 3 categorias y las 7 tallas para armar el formulario",
              len(datos["categorias"]) == 3 and len(datos["tallas"]) == 7)

    for nivel in (1, 2):
        admin = admin_de_nivel(nivel)
        comprobar(f"Un admin de nivel {nivel} no puede crear: 403",
                  crear(admin, formulario()).status_code == 403)
        comprobar("Ni editar: 403",
                  admin.post("/api/productos/gestion/RGE-HOO-001", formulario()).status_code == 403)
        comprobar("Ni desactivar: 403",
                  admin.patch("/api/productos/gestion/RGE-HOO-001/activo", {"activo": False},
                              content_type="application/json").status_code == 403)

    estricto = navegador_con_sesion(estricto=True, id_usuario=1, email="admin@example.com",
                                    rol="administrador", nombre="Felipe Campos", nivel_acceso=3)
    comprobar("Crear sin el token CSRF: 403", crear(estricto, formulario()).status_code == 403)
    comprobar("GET en la ruta de crear: 405",
              admin_de_nivel(3).get("/api/productos/gestion/nuevo").status_code == 405)
    logging.disable(logging.NOTSET)



# ---------------- Crear ----------------
def probar_crear(carpeta):
    titulo("CREAR: producto, tallas, stock auditado y foto")
    logging.disable(logging.CRITICAL)
    admin = admin_de_nivel(3)

    esperado = siguiente(ultimo_codigo("HOO"))
    auditoria_antes = contar_auditoria("producto_talla")
    respuesta = crear(admin, formulario())
    comprobar(f"Crear un hoodie: 201 con el siguiente codigo libre ({esperado})",
              respuesta.status_code == 201 and respuesta.json()["codigo"] == esperado)

    fila = fila_producto(esperado)
    comprobar("Se guarda con su precio, oferta, destacado y activo",
              fila is not None and fila["precio"] == Decimal("45.00")
              and fila["precio_oferta"] == Decimal("39.90") and fila["destacado"] is True
              and fila["activo"] is True and fila["genero"] == "Unisex")
    tallas = {f["codigo"]: f["stock"] for f in consultar_todos_admin("""
        SELECT t.codigo, pt.stock FROM producto_talla pt JOIN talla t USING (id_talla)
        WHERE pt.id_producto = %s""", (fila["id_producto"],))}
    comprobar("Nacen las tallas S, M y L con su stock (5, 10 y 0)",
              tallas == {"S": 5, "M": 10, "L": 0})
    comprobar("El stock inicial queda en la auditoria (2 reposiciones: S y M)",
              contar_auditoria("producto_talla") == auditoria_antes + 2)
    foto_db = consultar_uno_admin("""
        SELECT url, alt_text FROM imagen_producto WHERE id_producto = %s AND orden = 1""",
        (fila["id_producto"],))
    comprobar("La foto queda en producto y en imagen_producto, con el nombre como texto alternativo",
              foto_db["url"] == fila["imagen_principal"]
              and fila["imagen_principal"].startswith("media/productos/")
              and foto_db["alt_text"] == "Hoodie de prueba Red Goat")
    comprobar("El archivo de la foto existe", len(fotos_guardadas(carpeta)) == 1)

    lista = admin.get("/api/productos/gestion").json()["productos"]
    nuevo = next((p for p in lista if p["codigo"] == esperado), None)
    comprobar("Aparece en la lista del panel con 15 unidades y tallas S, M, L",
              nuevo is not None and nuevo["stock"] == 15 and nuevo["tallas"] == ["S", "M", "L"]
              and nuevo["imagen_url"].startswith("/media/productos/"))

    esperado_acc = siguiente(ultimo_codigo("ACC"))
    respuesta = crear(admin, formulario(categoria="accesorios", nombre="Gorra de prueba",
                                        precio_oferta="", destacado=None, stock_S=None,
                                        stock_M=None, stock_L=None, stock_U="3"))
    comprobar(f"Crear un accesorio con talla unica: 201 ({esperado_acc})",
              respuesta.status_code == 201 and respuesta.json()["codigo"] == esperado_acc)
    fila = fila_producto(esperado_acc)
    comprobar("Sin oferta ni destacado: precio_oferta NULL y destacado FALSE",
              fila["precio_oferta"] is None and fila["destacado"] is False)

    fotos_antes = len(fotos_guardadas(carpeta))
    productos_antes = consultar_uno_admin("SELECT COUNT(*) AS n FROM producto")["n"]
    errores = (
        ("sin foto", formulario(), None, "foto"),
        ("con un texto como foto", formulario(),
         SimpleUploadedFile("x.png", b"hola", content_type="image/png"), "foto"),
        ("con oferta igual al precio", formulario(precio_oferta="45"), "nueva", "precio_oferta"),
        ("un accesorio con talla M", formulario(categoria="accesorios", stock_S=None,
                                                stock_L=None), "nueva", "stock_M"),
        ("un hoodie con talla unica", formulario(stock_U="4"), "nueva", "stock_U"),
        ("sin ninguna talla", formulario(stock_S=None, stock_M=None, stock_L=None), "nueva",
         "tallas"),
        ("con stock negativo", formulario(stock_S="-1"), "nueva", "stock_S"),
        ("en una categoria que no existe", formulario(categoria="zapatos"), "nueva",
         "categoria"),
        ("con un genero que no existe", formulario(genero="Otro"), "nueva", "genero"),
        ("con un precio que no es numero", formulario(precio="gratis"), "nueva", "precio"),
        ("con un nombre de 2 letras", formulario(nombre="Ho"), "nueva", "nombre"),
        ("con una descripcion corta", formulario(descripcion="Corta"), "nueva", "descripcion"),
    )
    for motivo, datos, archivo, campo in errores:
        respuesta = crear(admin, datos, archivo)
        comprobar(f"Crear {motivo}: 400 en el campo {campo}",
                  respuesta.status_code == 400 and respuesta.json().get("campo") == campo)
    comprobar("Ningun intento fallido crea un producto ni deja una foto",
              consultar_uno_admin("SELECT COUNT(*) AS n FROM producto")["n"] == productos_antes
              and len(fotos_guardadas(carpeta)) == fotos_antes)

    with mock.patch.object(vistas_productos._servicio._repo, "crear",
                           side_effect=ErrorBaseDatos("Ya existe", codigo="DUPLICADO")):
        respuesta = crear(admin, formulario())
    comprobar("Si la base rechaza el producto: 409 y la foto que se habia guardado se borra",
              respuesta.status_code == 409 and len(fotos_guardadas(carpeta)) == fotos_antes)
    logging.disable(logging.NOTSET)
    return esperado



# ---------------- Editar ----------------
def probar_editar(carpeta, codigo):
    titulo("EDITAR: datos, foto nueva y la auditoria")
    logging.disable(logging.CRITICAL)
    admin = admin_de_nivel(3)
    ruta = f"/api/productos/gestion/{codigo}"

    auditoria_antes = contar_auditoria("producto")
    foto_vieja = fila_producto(codigo)["imagen_principal"]
    respuesta = admin.post(ruta, formulario(nombre="Hoodie editado", precio="50",
                                            precio_oferta="", destacado=None, genero="Hombre"))
    fila = fila_producto(codigo)
    comprobar("Editar sin foto: 200 y se guardan los datos nuevos",
              respuesta.status_code == 200 and fila["nombre"] == "Hoodie editado"
              and fila["precio"] == Decimal("50.00") and fila["precio_oferta"] is None
              and fila["destacado"] is False and fila["genero"] == "Hombre")
    comprobar("Sin foto nueva, se queda la que tenia", fila["imagen_principal"] == foto_vieja)
    comprobar("El trigger guarda el cambio en la auditoria",
              contar_auditoria("producto") == auditoria_antes + 1)
    alt = consultar_uno_admin("""
        SELECT alt_text FROM imagen_producto WHERE id_producto = %s AND orden = 1""",
        (fila["id_producto"],))["alt_text"]
    comprobar("El texto alternativo de la foto sigue al nombre nuevo", alt == "Hoodie editado")

    respuesta = admin.post(ruta, {**formulario(), "foto": foto(900, 900)})
    fila = fila_producto(codigo)
    comprobar("Editar con foto nueva: 200 y la ruta cambia",
              respuesta.status_code == 200 and fila["imagen_principal"] != foto_vieja)
    comprobar("La foto vieja se borra y queda solo la nueva",
              not (Path(carpeta) / foto_vieja.removeprefix("media/")).exists()
              and (Path(carpeta) / fila["imagen_principal"].removeprefix("media/")).exists())

    respuesta = admin.post("/api/productos/gestion/RGE-HOO-001",
                           {**formulario(), "foto": foto(900, 900)})
    comprobar("Cambiar la foto de un producto del catalogo inicial no borra su imagen de static/",
              respuesta.status_code == 200
              and (Path(settings.BASE_DIR) / "static/img/productos/Hoodie1.png").exists()
              and fila_producto("RGE-HOO-001")["imagen_principal"].startswith("media/"))

    comprobar("Editar un producto que no existe: 404",
              admin.post("/api/productos/gestion/RGE-HOO-999", formulario()).status_code == 404)
    respuesta = admin.post("/api/productos/gestion/abc", formulario())
    comprobar("Un codigo con mal formato: 400 en el campo codigo",
              respuesta.status_code == 400 and respuesta.json()["campo"] == "codigo")

    fotos_antes = len(fotos_guardadas(carpeta))
    respuesta = admin.post(ruta, {**formulario(precio="-5"), "foto": foto()})
    comprobar("Datos invalidos con foto: 400 y la foto ni se guarda",
              respuesta.status_code == 400 and len(fotos_guardadas(carpeta)) == fotos_antes)
    actual = fila_producto(codigo)["imagen_principal"]
    with mock.patch.object(vistas_productos._servicio._repo, "actualizar",
                           side_effect=ErrorBaseDatos("falla", codigo="REGLA_NEGOCIO")):
        respuesta = admin.post(ruta, {**formulario(), "foto": foto()})
    comprobar("Si la base rechaza el cambio: 409, la foto nueva se borra y la vieja sigue",
              respuesta.status_code == 409 and len(fotos_guardadas(carpeta)) == fotos_antes
              and (Path(carpeta) / actual.removeprefix("media/")).exists())
    logging.disable(logging.NOTSET)



# ---------------- Activar y desactivar ----------------
def probar_activar(codigo):
    titulo("ACTIVAR Y DESACTIVAR")
    logging.disable(logging.CRITICAL)
    admin = admin_de_nivel(3)
    ruta = f"/api/productos/gestion/{codigo}/activo"

    def cambiar(valor):
        return admin.patch(ruta, {"activo": valor}, content_type="application/json")

    respuesta = cambiar(False)
    comprobar("Desactivar: 200 y en la base queda activo = FALSE",
              respuesta.status_code == 200 and respuesta.json()["activo"] is False
              and fila_producto(codigo)["activo"] is False)
    lista = admin.get("/api/productos/gestion").json()["productos"]
    comprobar("Sigue en la lista del panel, marcado como inactivo",
              any(p["codigo"] == codigo and p["activo"] is False for p in lista))
    respuesta = cambiar(True)
    comprobar("Activar de nuevo: 200 y activo = TRUE",
              respuesta.status_code == 200 and fila_producto(codigo)["activo"] is True)
    respuesta = cambiar("no")
    comprobar("Un valor que no es true/false: 400 en el campo activo",
              respuesta.status_code == 400 and respuesta.json()["campo"] == "activo")
    comprobar("Un producto que no existe: 404",
              admin.patch("/api/productos/gestion/RGE-HOO-999/activo", {"activo": False},
                          content_type="application/json").status_code == 404)
    comprobar("POST en la ruta de activar: 405", admin.post(ruta).status_code == 405)
    logging.disable(logging.NOTSET)



# ---------------- Programa principal ----------------
def main():
    print()
    print("#" * 66)
    print("#  RED GOAT EYES - Prueba de la gestion de productos")
    print("#" * 66)

    with tempfile.TemporaryDirectory() as carpeta, override_settings(MEDIA_ROOT=carpeta):
        with transaction.atomic(), transaction.atomic(using="panel"):
            probar_ajustes(carpeta)
            probar_validadores()
            probar_fotos(carpeta)
            probar_permisos()
            codigo = probar_crear(carpeta)
            probar_editar(carpeta, codigo)
            probar_activar(codigo)
            transaction.set_rollback(True)
            transaction.set_rollback(True, using="panel")

    print()
    print("=" * 66)
    print(f"  RESULTADO: {TOTAL - FALLOS} de {TOTAL} comprobaciones superadas")
    print("=" * 66)
    print()
    return 1 if FALLOS else 0


if __name__ == "__main__":
    sys.exit(main())
