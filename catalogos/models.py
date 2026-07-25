"""
Catalogos compartidos del sistema (portado desde schema_servicio.sql del
proyecto Flask original, tablas `unidades_medicas` y `contactos_unidad`).
"""

from django.db import models


class UnidadMedica(models.Model):
    """Hospital / clinica donde se instalan equipos y se reportan fallas."""

    class TipoUnidad(models.TextChoices):
        HOSPITAL = "HOSPITAL", "Hospital"
        CLINICA = "CLINICA", "Clínica"
        IMSS = "IMSS", "IMSS"
        ISSSTE = "ISSSTE", "ISSSTE"
        PRIVADO = "PRIVADO", "Privado"
        OTRO = "OTRO", "Otro"

    clave = models.CharField(max_length=30, unique=True, verbose_name="Clave", help_text="Ej. HGC-001")
    nombre = models.CharField(max_length=200, verbose_name="Nombre")
    tipo = models.CharField(max_length=20, choices=TipoUnidad.choices, default=TipoUnidad.HOSPITAL)
    estado = models.CharField(max_length=100, blank=True, verbose_name="Estado (entidad)")
    municipio = models.CharField(max_length=100, blank=True)
    direccion = models.CharField(max_length=255, blank=True)
    telefono = models.CharField(max_length=30, blank=True)
    email_contacto = models.EmailField(blank=True, verbose_name="Email para envío de órdenes")
    activa = models.BooleanField(default=True)
    notas = models.TextField(blank=True)
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["nombre"]
        verbose_name = "Unidad médica"
        verbose_name_plural = "Unidades médicas"

    def __str__(self):
        return f"[{self.clave}] {self.nombre}"


class ContactoUnidad(models.Model):
    """Contactos de una unidad medica (quien recibe las ordenes de servicio, etc.)."""

    unidad = models.ForeignKey(UnidadMedica, on_delete=models.CASCADE, related_name="contactos")
    nombre = models.CharField(max_length=150)
    cargo = models.CharField(max_length=100, blank=True, help_text="Ej. Jefe de Conservación")
    telefono = models.CharField(max_length=30, blank=True)
    email = models.EmailField(blank=True)
    es_receptor_os = models.BooleanField(
        default=False,
        verbose_name="Recibe órdenes de servicio por correo",
    )
    activo = models.BooleanField(default=True)

    class Meta:
        ordering = ["unidad", "nombre"]
        verbose_name = "Contacto de unidad"
        verbose_name_plural = "Contactos de unidad"

    def __str__(self):
        return f"{self.nombre} — {self.unidad.nombre}"
