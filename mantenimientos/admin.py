"""
Configuración del panel de administración para el módulo de
Mantenimientos (reportes de falla).

Usa SimpleHistoryAdmin para exponer el botón "Historial" en cada
reporte, mostrando cambios de urgencia, reasignaciones de equipo, etc.
con usuario y fecha — evidencia de trazabilidad para auditoría ISO.
"""

from django.contrib import admin
from simple_history.admin import SimpleHistoryAdmin

from .models import ReporteFalla, PreventivoProgramado


@admin.register(ReporteFalla)
class ReporteFallaAdmin(SimpleHistoryAdmin):
    """Administración de reportes de falla sobre activos del inventario."""

    list_display = (
        "num_falla",
        "proyecto",
        "fecha",
        "unidad_medica",
        "equipo",
        "urgencia",
    )
    list_filter = ("proyecto", "urgencia")
    search_fields = (
        "num_falla",
        "problema_reportado",
    )
    autocomplete_fields = ("equipo",)
    list_per_page = 25
    date_hierarchy = "fecha"
    ordering = ("-fecha", "-num_falla")

    # num_falla y num_serie se generan/sincronizan solos en
    # ReporteFalla.save(); se muestran de solo lectura para que quede
    # claro que no se capturan a mano.
    readonly_fields = ("num_falla", "num_serie", "creado_en", "actualizado_en")

    fieldsets = (
        (
            "Identificación",
            {"fields": ("num_falla", "proyecto", "fecha", "unidad_medica")},
        ),
        (
            "Equipo afectado",
            {"fields": ("equipo", "num_serie")},
        ),
        (
            "Detalle de la falla",
            {"fields": ("tipo_falla", "urgencia", "problema_reportado")},
        ),
        (
            "Auditoría",
            {
                "fields": ("creado_en", "actualizado_en"),
                "classes": ("collapse",),
            },
        ),
    )

@admin.register(PreventivoProgramado)
class PreventivoProgramadoAdmin(SimpleHistoryAdmin):
    list_display = ("equipo", "frecuencia", "proxima_fecha", "estado", "ingeniero_asignado")
    list_filter = ("frecuencia", "estado")
    search_fields = ("equipo__equipo", "equipo__no_inventario")
    autocomplete_fields = ("equipo", "ingeniero_asignado", "reporte_generado")
    date_hierarchy = "proxima_fecha"
