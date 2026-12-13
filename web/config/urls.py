from django.urls import path

from config import views

urlpatterns = [
    path("", views.inicio, name="inicio"),
    path("api/salud", views.salud, name="salud"),
]
