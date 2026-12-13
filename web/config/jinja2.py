"""Entorno de Jinja2: funciones de Django disponibles dentro de las plantillas."""
from django.templatetags.static import static
from django.urls import reverse
from jinja2 import Environment


def environment(**opciones):
    entorno = Environment(**opciones)
    entorno.globals.update({
        "static": static,   # {{ static('css/tienda.css') }}
        "url": reverse,     # {{ url('inicio') }}
    })
    return entorno
