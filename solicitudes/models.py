"""
Modelo del módulo de Solicitudes: representa el formulario "Generar
solicitud" (viáticos, vehículo o compra general).

Auditado con django-simple-history para trazabilidad ISO: cada edición
del formulario (incluyendo cambios de montos) queda registrada con
usuario y fecha.
"""

from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone

from simple_history.models import HistoricalRecords


# Tarifa fija de alimentación por día de comisión: $150 desayuno + $150 comida.
TARIFA_ALIMENTOS_POR_DIA = Decimal("300.00")


class Solicitud(models.Model):
    """
    Solicitud de viáticos, vehículo o compra general, generada por o para
    un comisionado. Los campos financieros (alimentos, total) se calculan
    automáticamente en save() a partir de la duración de la comisión.
    """

    # --- 1. Tipo ---
    class TipoSolicitud(models.TextChoices):
        VIATICOS = "VIATICOS", "Viáticos"
        VEHICULO = "VEHICULO", "Solicitud de Vehículo"
        COMPRA_GENERAL = "COMPRA_GENERAL", "Compra General"

    tipo = models.CharField(
        max_length=20,
        choices=TipoSolicitud.choices,
        verbose_name="Tipo de solicitud",
    )

    # --- 2. Datos de la comisión ---
    class Proyecto(models.TextChoices):
        PEMEX_REGION_SUR = "PEMEX_REGION_SUR", "PEMEX Región Sur"
        PEMEX_REGION_NORTE = "PEMEX_REGION_NORTE", "PEMEX Región Norte"
        PEMEX_REGION_MARINA = "PEMEX_REGION_MARINA", "PEMEX Región Marina"
        INTERNO = "INTERNO", "Proyecto Interno"
        OTRO = "OTRO", "Otro"
        # Ajusta este catálogo a tus proyectos reales.

    comisionado = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="solicitudes_comisionado",
        verbose_name="Comisionado",
    )
    es_grupal = models.BooleanField(
        default=False,
        verbose_name="¿Es comisión grupal?",
    )
    ligar_falla = models.BooleanField(
        default=False,
        verbose_name="¿Ligar a una falla/reporte de mantenimiento?",
    )

    # NOTA DE ARQUITECTURA:
    # Se deja como texto libre (folio de falla) porque el modelo `Falla`
    # aún no existe en la app `mantenimientos`. En cuanto lo crees,
    # reemplaza este campo por:
    #
    #   num_falla = models.ForeignKey(
    #       "mantenimientos.Falla",
    #       on_delete=models.PROTECT,
    #       null=True,
    #       blank=True,
    #       related_name="solicitudes",
    #       verbose_name="Falla asociada",
    #   )
    #
    # y corre makemigrations/migrate de nuevo.
    num_falla = models.CharField(
        max_length=50,
        null=True,
        blank=True,
        verbose_name="Número de falla / reporte",
        help_text="Folio de la falla de mantenimiento asociada (si aplica).",
    )

    proyecto = models.CharField(
        max_length=30,
        choices=Proyecto.choices,
        verbose_name="Proyecto",
    )
    empresa = models.CharField(
        max_length=150,
        verbose_name="Empresa",
        help_text="Razón social a la que se factura o reporta la comisión.",
    )

    # --- 3. Destino y tiempos ---
    class FormaPago(models.TextChoices):
        TARJETA = "TARJETA", "Tarjeta"
        EFECTIVO = "EFECTIVO", "Efectivo"

    destino = models.CharField(max_length=200, verbose_name="Destino")
    fecha_inicio = models.DateField(verbose_name="Fecha de inicio")
    hora_inicio = models.TimeField(verbose_name="Hora de inicio")
    fecha_fin = models.DateField(verbose_name="Fecha de fin")
    hora_fin = models.TimeField(verbose_name="Hora de fin")
    motivo = models.TextField(verbose_name="Motivo de la comisión")
    forma_pago = models.CharField(
        max_length=20,
        choices=FormaPago.choices,
        verbose_name="Forma de pago",
    )

    # --- 4. Logística ---
    vehiculo_requerido = models.BooleanField(
        default=False,
        verbose_name="¿Requiere vehículo?",
    )
    tipo_vehiculo_opcional = models.CharField(
        max_length=100,
        null=True,
        blank=True,
        verbose_name="Tipo de vehículo (opcional)",
        help_text="Ej. camioneta, sedán, pick-up. Solo si vehiculo_requerido está activo.",
    )
    comision_emergente = models.BooleanField(
        default=False,
        verbose_name="¿Es comisión emergente?",
    )
    requiere_hospedaje = models.BooleanField(
        default=False,
        verbose_name="¿Requiere hospedaje?",
    )
    comprobante = models.FileField(
        upload_to="solicitudes/comprobantes/%Y/%m/",
        null=True,
        blank=True,
        verbose_name="Comprobante adjunto",
    )

    # --- 5. Finanzas ---
    # `alimentos` y `total` se recalculan automáticamente en save().
    # Se dejan editables en el modelo (no editable=False) para permitir
    # ajustes manuales excepcionales desde el admin, pero el flujo normal
    # del formulario los sobreescribe con el cálculo automático.
    alimentos = models.DecimalField(
        max_digits=10, decimal_places=2, default=Decimal("0.00"),
        verbose_name="Alimentos",
    )
    hospedaje = models.DecimalField(
        max_digits=10, decimal_places=2, default=Decimal("0.00"),
        verbose_name="Hospedaje",
    )
    transporte = models.DecimalField(
        max_digits=10, decimal_places=2, default=Decimal("0.00"),
        verbose_name="Transporte",
    )
    casetas = models.DecimalField(
        max_digits=10, decimal_places=2, default=Decimal("0.00"),
        verbose_name="Casetas",
    )
    total = models.DecimalField(
        max_digits=10, decimal_places=2, default=Decimal("0.00"),
        verbose_name="Total",
    )

    creado_en = models.DateTimeField(auto_now_add=True, verbose_name="Creado el")
    actualizado_en = models.DateTimeField(auto_now=True, verbose_name="Última actualización")

    history = HistoricalRecords()

    class Meta:
        verbose_name = "Solicitud"
        verbose_name_plural = "Solicitudes"
        ordering = ["-fecha_inicio"]

    def __str__(self):
        return f"Solicitud #{self.pk or 'nueva'} - {self.comisionado} ({self.get_tipo_display()})"

    # ------------------------------------------------------------------
    # Validaciones de negocio
    # ------------------------------------------------------------------
    def clean(self):
        super().clean()

        if self.fecha_inicio and self.fecha_fin and self.fecha_fin < self.fecha_inicio:
            raise ValidationError(
                {"fecha_fin": "La fecha de fin no puede ser anterior a la fecha de inicio."}
            )

        if self.ligar_falla and not self.num_falla:
            raise ValidationError(
                {"num_falla": "Debes indicar el número de falla si activaste 'ligar_falla'."}
            )

    # ------------------------------------------------------------------
    # Cálculo automático de días y montos
    # ------------------------------------------------------------------
    def calcular_dias_comision(self) -> int:
        """
        Días de diferencia entre fecha_inicio y fecha_fin.
        Cálculo literal (fecha_fin - fecha_inicio); si tu política de
        viáticos cuenta el día de inicio como día completo, cambia esto
        por (self.fecha_fin - self.fecha_inicio).days + 1.
        """
        if not (self.fecha_inicio and self.fecha_fin):
            return 0
        dias = (self.fecha_fin - self.fecha_inicio).days
        return max(dias, 0)

    def calcular_alimentos(self) -> Decimal:
        """Días de comisión × tarifa fija de alimentación ($300/día)."""
        dias = self.calcular_dias_comision()
        return Decimal(dias) * TARIFA_ALIMENTOS_POR_DIA

    def calcular_total(self) -> Decimal:
        """
        Suma de todos los rubros financieros. Si hospedaje, transporte
        y casetas están en 0 (no hay otros gastos), el total queda
        igual a `alimentos`, tal como se pidió.
        """
        return (
            self.alimentos
            + (self.hospedaje or Decimal("0.00"))
            + (self.transporte or Decimal("0.00"))
            + (self.casetas or Decimal("0.00"))
        )

    def save(self, *args, **kwargs):
        # 1. Recalcular alimentos según días de comisión.
        self.alimentos = self.calcular_alimentos()

        # 2. Recalcular total general (alimentos + otros gastos, si los hay).
        self.total = self.calcular_total()

        super().save(*args, **kwargs)


# ======================================================================
# GESTION DE COMISIONES (Panel del Coordinador)
# ======================================================================

class Comision(models.Model):
    """
    Comision de servicio que un Coordinador arma y envia a autorizacion:
    quien(es) van, en que vehiculo, a que unidad medica, si necesitan
    hospedaje (dispara aviso a Tesoreria) y que transporte usan.
    """

    class Transporte(models.TextChoices):
        NA = "NA", "N/A"
        VUELO = "VUELO", "Vuelo"
        UBER = "UBER", "Uber"
        TAXI = "TAXI", "Taxi"
        ADO = "ADO", "ADO"

    class Estatus(models.TextChoices):
        BORRADOR = "BORRADOR", "Borrador"
        PENDIENTE = "PENDIENTE", "Pendiente de autorización"
        AUTORIZADA = "AUTORIZADA", "Autorizada"
        RECHAZADA = "RECHAZADA", "Rechazada"

    # --- Quien la crea y a quien(es) asigna ---
    creado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
        related_name="comisiones_creadas", verbose_name="Coordinador",
    )
    ingenieros_asignados = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        related_name="comisiones_asignadas",
        verbose_name="Ingeniero(s) Asignado(s)",
    )

    # --- Logistica ---
    vehiculo = models.ForeignKey(
        "vehiculos.Vehiculo", on_delete=models.SET_NULL, null=True, blank=True,
        related_name="comisiones", verbose_name="Vehículo",
    )
    requiere_hospedaje = models.BooleanField(default=False, verbose_name="Hospedaje")
    transporte = models.CharField(
        max_length=10, choices=Transporte.choices, default=Transporte.NA,
        verbose_name="Transporte",
    )

    # --- Destino y motivo ---
    unidad_medica = models.ForeignKey(
        "catalogos.UnidadMedica", on_delete=models.PROTECT,
        related_name="comisiones", verbose_name="Unidad Médica / Hospital",
    )
    motivo_servicio = models.TextField(verbose_name="Motivo del Servicio")

    # --- Fechas ---
    fecha_inicio = models.DateField(verbose_name="Fecha de Inicio")
    fecha_fin = models.DateField(verbose_name="Fecha de Fin")

    # --- Flujo de autorizacion ---
    estatus = models.CharField(max_length=20, choices=Estatus.choices, default=Estatus.PENDIENTE)
    autorizado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="comisiones_autorizadas", verbose_name="Autorizado por",
    )
    fecha_autorizacion = models.DateTimeField(null=True, blank=True)
    comentario_autorizacion = models.TextField(blank=True, verbose_name="Comentario (rechazo u observaciones)")

    # --- Integracion con Tesoreria (seam: Tesoreria como app todavia no existe;
    #     esto es el "gancho" donde esa app leera lo que necesita atender) ---
    notificado_tesoreria = models.BooleanField(default=False, editable=False)
    fecha_notificacion_tesoreria = models.DateTimeField(null=True, blank=True, editable=False)

    creado_en = models.DateTimeField(auto_now_add=True)

    history = HistoricalRecords()

    class Meta:
        ordering = ["-creado_en"]
        verbose_name = "Comisión"
        verbose_name_plural = "Comisiones"

    def __str__(self):
        return f"Comisión {self.pk} — {self.unidad_medica} ({self.fecha_inicio} a {self.fecha_fin})"

    def clean(self):
        super().clean()
        if self.fecha_fin and self.fecha_inicio and self.fecha_fin < self.fecha_inicio:
            raise ValidationError({"fecha_fin": "La fecha de fin no puede ser anterior a la fecha de inicio."})

    def notificar_tesoreria_si_aplica(self):
        """
        Regla de negocio: si requiere_hospedaje es True, se crea (o
        actualiza) la SolicitudViaticos correspondiente en la app
        `tesoreria`, para que ese equipo le de seguimiento.
        """
        if not self.requiere_hospedaje:
            return

        from tesoreria.models import SolicitudViaticos

        SolicitudViaticos.objects.update_or_create(
            comision=self,
            defaults={
                "unidad_medica_nombre": self.unidad_medica.nombre,
                "fecha_inicio": self.fecha_inicio,
                "fecha_fin": self.fecha_fin,
            },
        )

        if not self.notificado_tesoreria:
            self.notificado_tesoreria = True
            self.fecha_notificacion_tesoreria = timezone.now()
            self.save(update_fields=["notificado_tesoreria", "fecha_notificacion_tesoreria"])

    def gestionar_reserva_vehiculo(self):
        """
        Si la comision tiene un vehiculo asignado, crea automaticamente
        la solicitud de reserva en el modulo de Control Vehicular.
        """
        if not self.vehiculo:
            return

        from vehiculos.models import SolicitudVehiculo

        SolicitudVehiculo.objects.get_or_create(
            solicitante=self.creado_por,
            vehiculo_asignado=self.vehiculo,
            fecha_uso=self.fecha_inicio,
            defaults={
                "motivo": f"Comisión {self.pk}: {self.motivo_servicio[:200]}",
                "destino": self.unidad_medica.nombre,
                "estado": SolicitudVehiculo.EstadoSolicitud.APROBADA,
            }
        )

    def calcular_viaticos_comida_reales(self):
        """
        Calcula viaticos basados en la bitacora real de vehiculos.
        Reglas:
        - Desayuno ($150): Salida <= 07:59
        - Comida ($150): Salida <= 14:59 Y Regreso > 14:59
        - Cena ($150): Regreso > 19:59
        """
        if not self.vehiculo:
            return Decimal("0.00")

        from vehiculos.models import RegistroViaje
        
        # Buscamos los registros de esta comision para este vehiculo
        # NOTA: Se asume que el RegistroViaje tiene una fecha que coincide con la comision
        registros = RegistroViaje.objects.filter(
            vehiculo=self.vehiculo,
            fecha_hora__date__range=[self.fecha_inicio, self.fecha_fin]
        ).order_by('fecha_hora')

        total_viaticos = Decimal("0.00")
        monto_comida = Decimal("150.00")

        # Agrupamos por dia para aplicar la regla "por dia, no acumulable"
        dias_registrados = set(r.fecha_hora.date() for r in registros)

        for dia in dias_registrados:
            regs_dia = [r for r in registros if r.fecha_hora.date() == dia]
            
            # Buscamos la primera salida y el ultimo regreso del dia
            salida = next((r for r in regs_dia if r.tipo == RegistroViaje.TipoRegistro.SALIDA), None)
            regreso = next((r for r in reversed(regs_dia) if r.tipo == RegistroViaje.TipoRegistro.ENTRADA), None)

            if salida:
                hora_salida = salida.fecha_hora.time()
                # Desayuno: salida <= 07:59
                if hora_salida.hour < 8:
                    total_viaticos += monto_comida
                
                if regreso:
                    hora_regreso = regreso.fecha_hora.time()
                    # Comida: salida <= 14:59 y regreso > 14:59
                    if hora_salida.hour < 15 and (hora_regreso.hour > 14 or (hora_regreso.hour == 14 and hora_regreso.minute > 59)):
                        total_viaticos += monto_comida
                    
                    # Cena: regreso > 19:59
                    if hora_regreso.hour >= 20:
                        total_viaticos += monto_comida
        
        return total_viaticos

    def save(self, *args, **kwargs):
        is_new = self.pk is None
        old_estatus = None
        if not is_new:
            try:
                old_estatus = Comision.objects.get(pk=self.pk).estatus
            except Comision.DoesNotExist:
                old_estatus = None

        super().save(*args, **kwargs)

        # Acciones al autorizar
        if self.estatus == self.Estatus.AUTORIZADA and old_estatus != self.Estatus.AUTORIZADA:
            self.notificar_tesoreria_si_aplica()
            self.gestionar_reserva_vehiculo()
