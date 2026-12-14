from django.urls import include, path

from config import views

urlpatterns = [
    path("", views.inicio, name="inicio"),
    path("api/salud", views.salud, name="salud"),
    path("api/", include("api.urls")),
]
