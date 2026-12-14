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

    # ---------------- Cuentas (6C) ----------------
    path("login/", views.login, name="login"),
    path("registro/", views.registro, name="registro"),

    # ---------------- Pendientes de migrar (fase 6D en adelante) ----------------
       # ---------------- Compra (6D) ----------------
    path("carrito/", views.carrito, name="carrito"),
    path("pago/", views.pago, name="pago"),
    path("gracias/<str:codigo>/", views.gracias, name="gracias"),

    # ---------------- Pendientes de migrar (fase 6E en adelante) ----------------
    path("contacto/", views.proximamente, {"titulo": "Contacto"}, name="contacto"),
    path("panel/", views.proximamente, {"titulo": "Panel de administración"}, name="panel"),
]
