from django.urls import include, path

from config import views

urlpatterns = [
    path("api/salud", views.salud, name="salud"),
    path("api/", include("api.urls")),
    path("", include("tienda.urls")),
]
