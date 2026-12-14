"""Entorno de Jinja2: funciones de Django disponibles dentro de las plantillas."""
from api.sesion import usuario_actual
from django.templatetags.static import static
from django.urls import reverse
from jinja2 import Environment


# url('categoria', slug='hoodies') -> /categorias/hoodies/
def url(nombre, **parametros):
    return reverse(nombre, kwargs=parametros or None)


def environment(**opciones):
    entorno = Environment(**opciones)
    entorno.globals.update({
        "static": static,                   # {{ static('css/rge.css') }}
        "url": url,                         # {{ url('inicio') }}
        "usuario_actual": usuario_actual,   # quien esta conectado (o None)
    })
    return entorno
