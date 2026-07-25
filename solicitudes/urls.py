"""
URLs del modulo de Solicitudes / Gestion de Comisiones.
"""

from django.urls import path

from . import views

app_name = "solicitudes"

urlpatterns = [
    path("comisiones/", views.dashboard_comisiones_view, name="dashboard_comisiones"),
    path("comisiones/<int:pk>/cancelar/", views.cancelar_comision_view, name="cancelar_comision"),
    path("comisiones/autorizar/", views.autorizar_comisiones_view, name="autorizar_comisiones"),
]
