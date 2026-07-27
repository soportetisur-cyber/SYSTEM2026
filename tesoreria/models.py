"""
Modulo de Tesoreria - Viaticos.

Se conecta con el gancho que dejamos en Comision.notificar_tesoreria_si_aplica()
(solicitudes/models.py): cuando una comision con hospedaje=True se
autoriza, se crea automaticamente un SolicitudViaticos aqui, para que
Tesoreria le de seguimiento (aprobar monto, marcar pagado).
"""

from django.conf import settings
from django.db import models

from simple_history.models import HistoricalRecords


class SolicitudViaticos(models.Model):
    """Registro de viaticos derivado de una Comision con hospedaje requerido."""

    class Estatus(models.TextChoices):
        PENDIENTE = "PENDIENTE", "Pendiente de revisión"
        APROBADO = "APROBADO", "Aprobado"
        PROGRAMADO = "PROGRAMADO", "Programado para pago"
        PAGADO = "PAGADO", "Pagado"
        RECHAZADO = "RECHAZADO", "Rechazado"

    comision = models.OneToOneField(
        "solicitudes.Comision",
        on_delete=models.CASCADE,
        related_name="solicitud_viaticos",
        verbose_name="Comisión de origen",
    )

    # Snapshot de datos clave de la comision, para que Tesoreria no
    # tenga que andar navegando a otro modulo para ver lo esencial.
    unidad_medica_nombre = models.CharField(max_length=200, editable=False)
    fecha_inicio = models.DateField(editable=False)
    fecha_fin = models.DateField(editable=False)

    monto_solicitado = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name="Monto solicitado")
    monto_aprobado = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True, verbose_name="Monto aprobado")

    # Datos de Reservación de Hotel (Módulo de Hospedaje)
    hotel_nombre = models.CharField(max_length=200, blank=True, verbose_name="Nombre del Hotel")
    folio_reservacion = models.CharField(max_length=100, blank=True, verbose_name="Folio de Reservación")
    fecha_checkin = models.DateField(null=True, blank=True, verbose_name="Fecha Check-in")
    fecha_checkout = models.DateField(null=True, blank=True, verbose_name="Fecha Check-out")
    detalles_hospedaje = models.TextField(blank=True, verbose_name="Detalles adicionales de hospedaje")

    estatus = models.CharField(max_length=20, choices=Estatus.choices, default=Estatus.PENDIENTE)
    revisado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="viaticos_revisados", verbose_name="Revisado por",
    )
    fecha_revision = models.DateTimeField(null=True, blank=True)
    comentario = models.TextField(blank=True, verbose_name="Comentario / motivo de rechazo")

    # --- Programacion y comprobante de pago ---
    # Flujo: PENDIENTE -> APROBADO -> PROGRAMADO (Tesoreria eligio fecha
    # de pago) -> PAGADO (ya se subio el comprobante).
    fecha_pago_programada = models.DateField(null=True, blank=True, verbose_name="Fecha programada de pago")
    comprobante_pago = models.FileField(
        upload_to="tesoreria/comprobantes/%Y/%m/", null=True, blank=True,
        verbose_name="Comprobante de pago",
    )
    programado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="viaticos_programados", verbose_name="Programado por",
    )
    fecha_pago_real = models.DateTimeField(null=True, blank=True, verbose_name="Fecha en que se marco como pagado")

    creado_en = models.DateTimeField(auto_now_add=True)

    history = HistoricalRecords()

    class Meta:
        ordering = ["-creado_en"]
        verbose_name = "Solicitud de viáticos"
        verbose_name_plural = "Solicitudes de viáticos"

    def __str__(self):
        return f"Viáticos — {self.unidad_medica_nombre} ({self.fecha_inicio} a {self.fecha_fin})"
