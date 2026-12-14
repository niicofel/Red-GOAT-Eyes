# ============================================================
# URLS DE LAS PAGINAS
# Direcciones limpias, al estilo Django: /carrito/ en vez de
# pages/carrito.html. El name= es el que usa url() en las plantillas.
# ============================================================
from django.urls import path

from tienda import views

urlpatterns = [
    path("", views.inicio, name="inicio"),

    # ---------------- Catalogo (6B) ----------------
    path("categorias/", views.categorias, name="categorias"),
    path("categorias/<slug:slug>/", views.catalogo, name="categoria"),
    path("productos/", views.catalogo, name="productos"),

    # ---------------- Pendientes de migrar (fase 6C en adelante) ----------------
    path("login/", views.proximamente, {"titulo": "Iniciar sesión"}, name="login"),
    path("registro/", views.proximamente, {"titulo": "Crear cuenta"}, name="registro"),
    path("carrito/", views.proximamente, {"titulo": "Carrito"}, name="carrito"),
    path("pago/", views.proximamente, {"titulo": "Pago"}, name="pago"),
    path("gracias/", views.proximamente, {"titulo": "Gracias por tu compra"}, name="gracias"),
    path("contacto/", views.proximamente, {"titulo": "Contacto"}, name="contacto"),
    path("panel/", views.proximamente, {"titulo": "Panel de administración"}, name="panel"),
]
