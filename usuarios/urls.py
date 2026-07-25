"""
URLs del modulo de Usuarios.
"""

from django.urls import path

from . import views

app_name = "usuarios"

urlpatterns = [
    path("", views.lista_usuarios_view, name="lista_usuarios"),
    path("crear/", views.crear_usuario_view, name="crear_usuario"),
    path("<int:pk>/editar/", views.editar_usuario_view, name="editar_usuario"),
    path("<int:pk>/reset-password/", views.reset_password_view, name="reset_password"),
    path("<int:pk>/eliminar/", views.eliminar_usuario_view, name="eliminar_usuario"),
    path("inicio/", views.inicio_view, name="inicio"),
    path("cambiar-password/", views.cambiar_password_obligatorio_view, name="cambiar_password_obligatorio"),
]
