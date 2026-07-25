from django.contrib import admin
from simple_history.admin import SimpleHistoryAdmin

from .models import SolicitudViaticos


@admin.register(SolicitudViaticos)
class SolicitudViaticosAdmin(SimpleHistoryAdmin):
    list_display = ("unidad_medica_nombre", "fecha_inicio", "fecha_fin", "estatus", "monto_aprobado")
    list_filter = ("estatus",)
    search_fields = ("unidad_medica_nombre", "comision__creado_por__username")
    autocomplete_fields = ("comision", "revisado_por")
