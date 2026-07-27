"""
URLs del modulo de Vehiculos.
"""

from django.urls import path

from . import views

app_name = "vehiculos"

urlpatterns = [
    path("dashboard/", views.dashboard_flota_view, name="dashboard"),
    path("", views.gestion_flota_view, name="gestion_flota"),
    path("agregar/", views.agregar_vehiculo_view, name="agregar_vehiculo"),
    path("<int:pk>/editar/", views.editar_vehiculo_view, name="editar_vehiculo"),
    path("<int:pk>/eliminar/", views.eliminar_vehiculo_view, name="eliminar_vehiculo"),
    path("<int:pk>/reactivar/", views.reactivar_vehiculo_view, name="reactivar_vehiculo"),

    # --- Registros de entrada/salida ---
    path("registrar-salida/", views.registrar_salida_view, name="registrar_salida"),
    path("registrar-entrada/", views.registrar_entrada_view, name="registrar_entrada"),
    path("historial/", views.historial_registros_view, name="historial_registros"),
    path("historial/<int:pk>/eliminar/", views.eliminar_registro_view, name="eliminar_registro"),

    # --- Solicitudes / reservas ---
    path("solicitar/", views.solicitar_vehiculo_view, name="solicitar_vehiculo"),
    path("mis-solicitudes/", views.mis_solicitudes_view, name="mis_solicitudes"),
    path("mis-solicitudes/<int:pk>/cancelar/", views.cancelar_solicitud_view, name="cancelar_solicitud"),
    path("aprobar-solicitudes/", views.aprobar_solicitudes_view, name="aprobar_solicitudes"),

    # --- Incidencias ---
    path("incidencias/reportar/", views.reportar_incidencia_view, name="reportar_incidencia"),
    path("incidencias/", views.lista_incidencias_view, name="lista_incidencias"),
    path("incidencias/<int:pk>/resolver/", views.resolver_incidencia_view, name="resolver_incidencia"),

    # --- Calendario (restaurado: se habia perdido en una reescritura anterior) ---
    path("calendario/", views.calendario_view, name="calendario"),

    # --- Documentos (restaurado: se habia perdido en una reescritura anterior) ---
    path("documentos/", views.lista_documentos_view, name="lista_documentos"),
    path("documentos/subir/", views.subir_documento_view, name="subir_documento"),
    path("documentos/<int:pk>/eliminar/", views.eliminar_documento_view, name="eliminar_documento"),
]
