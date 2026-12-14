# ============================================================
# URLS DE LA API
# Todas cuelgan de /api/ (ver config/urls.py). Van sin barra
# final, igual que en Flask, para que el JavaScript no cambie.
# ============================================================
from django.urls import path

from api.vistas import auth, categorias, contacto, productos

urlpatterns = [
    # ---------------- Catalogos ----------------
    path("categorias", categorias.categorias),
    path("ciudades", categorias.ciudades),

    # ---------------- Productos ----------------
    # OJO con el orden: productos/<codigo> va al final, porque si no
    # capturaria "destacados" como si fuera un codigo de producto
    path("productos", productos.listar),
    path("productos/destacados", productos.destacados),
    path("productos/disponibilidad/<int:id_producto_talla>", productos.disponibilidad),
    path("productos/<str:codigo>", productos.detalle),

    # ---------------- Contacto ----------------
    path("contacto", contacto.enviar),
    path("contacto/asuntos", contacto.asuntos),


    # ---------------- Cuentas y sesion ----------------
    path("auth/login", auth.login),
    path("auth/registro", auth.registro),
    path("auth/logout", auth.logout),
    path("auth/sesion", auth.sesion),
    path("auth/direcciones", auth.direcciones),
]
