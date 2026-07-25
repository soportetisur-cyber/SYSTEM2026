"""
Configuración del panel de administración para el módulo de Recursos
Materiales (inventario).

Todos los ModelAdmin heredan de SimpleHistoryAdmin (en vez de
admin.ModelAdmin) para exponer el botón "Historial" en cada registro,
mostrando quién hizo cada cambio y cuándo — esto es lo que se le
enseña a un auditor cuando pide evidencia de trazabilidad.
"""

from django.contrib import admin
from simple_history.admin import SimpleHistoryAdmin

# Importamos únicamente los modelos reales existentes en tu models.py
from .models import AsignacionVehiculo, EquipoMedico, Resguardo


@admin.register(AsignacionVehiculo)
class AsignacionVehiculoAdmin(SimpleHistoryAdmin):
    """
    Administración de la bitácora de asignación de vehículos a ingenieros.
    """

    list_display = (
        "activo",
        "ingeniero",
        "fecha_inicio",
        "fecha_fin",
        "kilometraje_inicial",
    )
    list_filter = ("fecha_inicio", "fecha_fin")
    search_fields = (
        "activo__serie",
        "activo__no_inventario",
        "ingeniero__username",
        "ingeniero__first_name",
        "ingeniero__last_name",
    )
    autocomplete_fields = ("activo", "ingeniero")
    list_per_page = 25
    date_hierarchy = "fecha_inicio"
    ordering = ("-fecha_inicio",)

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        # Filtramos para mostrar solo los registros que correspondan a transporte/vehículos si aplica,
        # por ahora permitimos el queryset limpio sobre EquipoMedico para evitar NameError.
        if db_field.name == "activo":
            kwargs["queryset"] = EquipoMedico.objects.all()
        return super().formfield_for_foreignkey(db_field, request, **kwargs)


@admin.register(Resguardo)
class ResguardoAdmin(SimpleHistoryAdmin):
    """
    Administración de los resguardos: responsable legal/físico vigente
    de cada activo (equipo médico o vehículo).
    """

    list_display = (
        "activo",
        "responsable",
        "fecha_firma",
        "estatus_resguardo",
    )
    list_filter = ("estatus_resguardo", "fecha_firma")
    search_fields = (
        "activo__serie",
        "activo__no_inventario",
        "responsable__username",
        "responsable__first_name",
        "responsable__last_name",
    )
    autocomplete_fields = ("activo", "responsable")
    list_per_page = 25
    date_hierarchy = "fecha_firma"
    ordering = ("-fecha_firma",)


@admin.register(EquipoMedico)
class EquipoMedicoAdmin(SimpleHistoryAdmin):
    """
    Administración del Inventario Maestro de Equipos Médicos.
    """
    list_display = ('no_inventario', 'equipo', 'marca', 'serie', 'ubicacion', 'estado', 'estatus')
    list_filter = ('estatus', 'clasificacion_riesgo', 'uso', 'estado')
    search_fields = ('no_inventario', 'equipo', 'serie', 'ubicacion')
    list_per_page = 25