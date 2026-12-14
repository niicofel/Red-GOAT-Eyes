"""Entorno de Jinja2: funciones de Django disponibles dentro de las plantillas."""
from api.sesion import usuario_actual
from django.templatetags.static import static
from django.urls import reverse
from jinja2 import Environment


# url('categoria', slug='hoodies') -> /categorias/hoodies/
def url(nombre, **parametros):
    return reverse(nombre, kwargs=parametros or None)


# Las imagenes de la base dicen "assets/img/..." (rutas de la version Flask);
# en Django viven en static/img/...  imagen(p.imagen) -> /static/img/...
def imagen(ruta):
    return static((ruta or "").removeprefix("assets/"))


def environment(**opciones):
    entorno = Environment(**opciones)
    entorno.globals.update({
        "static": static,                   # {{ static('css/rge.css') }}
        "url": url,                         # {{ url('inicio') }}
        "usuario_actual": usuario_actual,   # quien esta conectado (o None)
        "imagen": imagen,                   # {{ imagen('img/logo.png') }}
    })
    return entorno
