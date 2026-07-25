"""
Configuración del panel de administración para el módulo de Solicitudes.

Usa SimpleHistoryAdmin para exponer el botón "Historial" en cada
solicitud, mostrando cada edición (incluyendo recálculos de montos)
con usuario y fecha — evidencia de trazabilidad para auditoría ISO.
"""

from django.contrib import admin
from simple_history.admin import SimpleHistoryAdmin

from .models import Solicitud, Comision


@admin.register(Solicitud)
class SolicitudAdmin(SimpleHistoryAdmin):
    """Administración de solicitudes de viáticos, vehículo y compra general."""

    list_display = (
        "tipo",
        "comisionado",
        "proyecto",
        "fecha_inicio",
        "total",
    )
    list_filter = ("tipo", "proyecto")
    search_fields = (
        "comisionado__username",
        "comisionado__first_name",
        "comisionado__last_name",
    )
    autocomplete_fields = ("comisionado",)
    list_per_page = 25
    date_hierarchy = "fecha_inicio"
    ordering = ("-fecha_inicio",)

    # Los campos financieros se calculan solos en Solicitud.save();
    # se dejan de solo lectura en el admin para que nadie los edite
    # a mano y rompa la consistencia con los días de comisión.
    readonly_fields = ("alimentos", "total", "creado_en", "actualizado_en")

    fieldsets = (
        (
            "Tipo y comisión",
            {
                "fields": (
                    "tipo",
                    "comisionado",
                    "es_grupal",
                    "ligar_falla",
                    "num_falla",
                    "proyecto",
                    "empresa",
                )
            },
        ),
        (
            "Destino y tiempos",
            {
                "fields": (
                    "destino",
                    "fecha_inicio",
                    "hora_inicio",
                    "fecha_fin",
                    "hora_fin",
                    "motivo",
                    "forma_pago",
                )
            },
        ),
        (
            "Logística",
            {
                "fields": (
                    "vehiculo_requerido",
                    "tipo_vehiculo_opcional",
                    "comision_emergente",
                    "requiere_hospedaje",
                    "comprobante",
                )
            },
        ),
        (
            "Finanzas",
            {
                "fields": (
                    "alimentos",
                    "hospedaje",
                    "transporte",
                    "casetas",
                    "total",
                )
            },
        ),
        (
            "Auditoría",
            {
                "fields": ("creado_en", "actualizado_en"),
                "classes": ("collapse",),
            },
        ),
    )


@admin.register(Comision)
class ComisionAdmin(SimpleHistoryAdmin):
    list_display = ("id", "unidad_medica", "creado_por", "fecha_inicio", "fecha_fin", "estatus", "requiere_hospedaje")
    list_filter = ("estatus", "requiere_hospedaje", "transporte")
    search_fields = ("unidad_medica__nombre", "creado_por__username", "motivo_servicio")
    autocomplete_fields = ("creado_por", "vehiculo", "unidad_medica", "autorizado_por")
    filter_horizontal = ("ingenieros_asignados",)
    date_hierarchy = "fecha_inicio"
