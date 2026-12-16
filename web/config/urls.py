from django.urls import include, path

from config import views

urlpatterns = [
    path("api/salud", views.salud, name="salud"),
    path("api/", include("api.urls")),
    path("media/<path:ruta>", views.foto, name="foto"),
    path("", include("tienda.urls")),
]
