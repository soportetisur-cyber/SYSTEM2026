from django.contrib import admin

from .models import UnidadMedica, ContactoUnidad


class ContactoUnidadInline(admin.TabularInline):
    model = ContactoUnidad
    extra = 1


@admin.register(UnidadMedica)
class UnidadMedicaAdmin(admin.ModelAdmin):
    list_display = ("clave", "nombre", "tipo", "municipio", "estado", "activa")
    list_filter = ("tipo", "activa", "estado")
    search_fields = ("clave", "nombre", "municipio")
    inlines = [ContactoUnidadInline]


@admin.register(ContactoUnidad)
class ContactoUnidadAdmin(admin.ModelAdmin):
    list_display = ("nombre", "unidad", "cargo", "email", "es_receptor_os", "activo")
    list_filter = ("es_receptor_os", "activo")
    search_fields = ("nombre", "unidad__nombre", "email")
    autocomplete_fields = ("unidad",)
