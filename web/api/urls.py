# ============================================================
# URLS DE LA API
# Todas cuelgan de /api/ (ver config/urls.py). Van sin barra
# final, igual que en Flask, para que el JavaScript no cambie.
# ============================================================
from django.urls import path

from api.vistas import categorias

urlpatterns = [
    # ---------------- Catalogos ----------------
    path("categorias", categorias.categorias),
    path("ciudades", categorias.ciudades),
]
