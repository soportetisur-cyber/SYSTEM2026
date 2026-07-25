"""
URLs del modulo de Tesoreria.
"""

from django.urls import path

from . import views

app_name = "tesoreria"

urlpatterns = [
    path("viaticos/", views.bandeja_viaticos_view, name="bandeja_viaticos"),
]
