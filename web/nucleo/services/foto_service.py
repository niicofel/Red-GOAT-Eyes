# ============================================================
# FOTO SERVICE
# Guarda las fotos de productos que se suben desde el panel.
# Nunca se guarda el archivo tal como llega: se abre con Pillow,
# se comprueba que de verdad sea una imagen, se endereza, se
# achica y se vuelve a guardar como WebP. Asi se descartan los
# archivos disfrazados y se borran los datos ocultos (EXIF), como
# la ubicacion GPS que guardan las fotos del celular.
# ============================================================
import logging
import re
import uuid
from pathlib import Path

from django.conf import settings
from PIL import Image, ImageOps, UnidentifiedImageError

from nucleo.utils.excepciones import ErrorValidacion

log = logging.getLogger(__name__)

CARPETA = "productos"
FORMATOS_ACEPTADOS = ("JPEG", "PNG", "WEBP")
PESO_MAXIMO = 5 * 1024 * 1024      # 5 MB
PIXELES_MAXIMOS = 40_000_000       # 40 megapixeles: frena las "bombas" de pixeles
LADO_MINIMO = 300                  # px: mas chica se ve borrosa en la tarjeta
LADO_MAXIMO = 1200                 # px: mas grande solo hace lenta la pagina

# Solo se borran archivos con el nombre que pone este servicio
REGEX_FOTO_PROPIA = re.compile(rf"^media/{CARPETA}/[0-9a-f]{{32}}\.webp$")



# ---------------- La clase ----------------
class FotoService:

# ---------------- Guardar una foto nueva ----------------
# Devuelve la ruta que se guarda en la base: "media/productos/<nombre>.webp"
    def guardar(self, archivo):
        if archivo is None:
            raise ErrorValidacion("foto", "Elige una foto del producto")
        if archivo.size > PESO_MAXIMO:
            raise ErrorValidacion("foto", "La foto no puede pesar mas de 5 MB")

        imagen = self._abrir(archivo)

        if min(imagen.size) < LADO_MINIMO:
            raise ErrorValidacion("foto", f"La foto debe medir al menos {LADO_MINIMO} px por lado")

        imagen.thumbnail((LADO_MAXIMO, LADO_MAXIMO))

        carpeta = Path(settings.MEDIA_ROOT) / CARPETA
        carpeta.mkdir(parents=True, exist_ok=True)
        nombre = f"{uuid.uuid4().hex}.webp"
        imagen.save(carpeta / nombre, "WEBP", quality=85)
        return f"media/{CARPETA}/{nombre}"

    @staticmethod

# ---------------- Abrir y comprobar el archivo ----------------
# verify() revisa que el archivo este completo, pero despues de usarlo
# hay que volver a abrirlo para poder trabajar con la imagen
    def _abrir(archivo):
        try:
            with Image.open(archivo) as prueba:
                formato = prueba.format
                if prueba.width * prueba.height > PIXELES_MAXIMOS:
                    raise ErrorValidacion("foto", "La foto tiene demasiados pixeles")
                prueba.verify()

            archivo.seek(0)
            imagen = Image.open(archivo)
            imagen = ImageOps.exif_transpose(imagen)  # endereza las fotos del celular
            imagen.load()
        except (UnidentifiedImageError, Image.DecompressionBombError,
                OSError, SyntaxError, ValueError):
            raise ErrorValidacion("foto", "El archivo no es una imagen valida")

        if formato not in FORMATOS_ACEPTADOS:
            raise ErrorValidacion("foto", "La foto debe ser JPG, PNG o WebP")

        modo = "RGBA" if imagen.mode in ("RGBA", "LA", "P") else "RGB"
        return imagen.convert(modo)


# ---------------- Borrar una foto que ya no se usa ----------------
# Nunca toca las imagenes del catalogo inicial (assets/...) ni nada
# que no tenga exactamente el nombre que pone guardar()
    def borrar(self, ruta):
        if not ruta or not REGEX_FOTO_PROPIA.match(ruta):
            return
        archivo = Path(settings.MEDIA_ROOT) / ruta.removeprefix("media/")
        try:
            archivo.unlink(missing_ok=True)
        except OSError as error:
            log.warning("No se pudo borrar la foto %s: %s", ruta, error)
