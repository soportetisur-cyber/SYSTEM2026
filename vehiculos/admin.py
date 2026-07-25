from django.contrib import admin
from simple_history.admin import SimpleHistoryAdmin

from .models import (
    Vehiculo,
    FotoVehiculo,
    RegistroViaje,
    FotoRegistroViaje,
    SolicitudVehiculo,
    Incidencia,
    DocumentoVehiculo,
)


@admin.register(Vehiculo)
class VehiculoAdmin(SimpleHistoryAdmin):
    list_display = ("placa", "marca", "modelo", "anio", "tipo", "estado", "odometro", "empresa")
    list_filter = ("tipo", "estado", "empresa")
    search_fields = ("placa", "marca", "modelo")
    ordering = ("placa",)


@admin.register(FotoVehiculo)
class FotoVehiculoAdmin(admin.ModelAdmin):
    list_display = ("vehiculo", "fecha", "notas")
    list_filter = ("vehiculo",)
    autocomplete_fields = ("vehiculo",)


class FotoRegistroViajeInline(admin.TabularInline):
    model = FotoRegistroViaje
    extra = 0


@admin.register(RegistroViaje)
class RegistroViajeAdmin(SimpleHistoryAdmin):
    list_display = ("vehiculo", "conductor", "tipo", "destino", "odometro_salida", "odometro_entrada", "km_recorridos", "fecha_hora")
    list_filter = ("tipo", "vehiculo")
    search_fields = ("vehiculo__placa", "conductor__username", "destino")
    autocomplete_fields = ("vehiculo", "conductor", "registrado_por")
    inlines = [FotoRegistroViajeInline]


@admin.register(SolicitudVehiculo)
class SolicitudVehiculoAdmin(SimpleHistoryAdmin):
    list_display = ("solicitante", "vehiculo_solicitado", "vehiculo_asignado", "fecha_uso", "estado")
    list_filter = ("estado", "fecha_uso")
    search_fields = ("solicitante__username", "destino", "motivo")
    autocomplete_fields = ("solicitante", "vehiculo_solicitado", "vehiculo_asignado")


@admin.register(Incidencia)
class IncidenciaAdmin(SimpleHistoryAdmin):
    list_display = ("vehiculo", "gravedad", "reportado_por", "fecha", "resuelta")
    list_filter = ("gravedad", "resuelta")
    search_fields = ("vehiculo__placa", "descripcion")
    autocomplete_fields = ("vehiculo", "reportado_por")


@admin.register(DocumentoVehiculo)
class DocumentoVehiculoAdmin(admin.ModelAdmin):
    list_display = ("vehiculo", "tipo_documento", "fecha_vencimiento", "subido_en")
    list_filter = ("tipo_documento",)
    autocomplete_fields = ("vehiculo",)
