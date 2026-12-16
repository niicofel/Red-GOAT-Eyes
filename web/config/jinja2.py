"""Entorno de Jinja2: funciones de Django disponibles dentro de las plantillas."""
from api.sesion import usuario_actual
from django.conf import settings
from django.templatetags.static import static
from django.urls import reverse
from jinja2 import Environment


# url('categoria', slug='hoodies') -> /categorias/hoodies/
def url(nombre, **parametros):
    return reverse(nombre, kwargs=parametros or None)


# Hay dos tipos de imagenes en la base:
#   - las del catalogo inicial dicen "assets/img/..." (rutas de la version
#     Flask) y viven en static/img/...   -> /static/img/...
#   - las que se suben desde el panel dicen "media/productos/..." y viven
#     en web/media/productos/...         -> /media/productos/...
def imagen(ruta):
    ruta = ruta or ""
    if ruta.startswith("media/"):
        return settings.MEDIA_URL + ruta.removeprefix("media/")
    return static(ruta.removeprefix("assets/"))


def environment(**opciones):
    entorno = Environment(**opciones)
    entorno.globals.update({
        "static": static,                   # {{ static('css/rge.css') }}
        "url": url,                         # {{ url('inicio') }}
        "usuario_actual": usuario_actual,   # quien esta conectado (o None)
        "imagen": imagen,                   # {{ imagen(p.imagen) }}
    })
    return entorno
