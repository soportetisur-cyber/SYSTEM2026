"""
Modelo del modulo de Mantenimientos: representa el formulario
"Nuevo registro" de fallas reportadas sobre un activo (equipo medico
o vehiculo).

Auditado con django-simple-history para trazabilidad ISO.
"""

from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone

from simple_history.models import HistoricalRecords

from inventario.models import EquipoMedico
from catalogos.models import UnidadMedica


class ReporteFalla(models.Model):
    """
    Reporte de una falla sobre un equipo del inventario. El folio
    (`num_falla`) se autogenera en save(); el numero de serie se copia
    automaticamente del equipo seleccionado para no depender de que el
    usuario lo teclee manualmente (y evitar errores de captura).
    """

    class Proyecto(models.TextChoices):
        PEMEX_REGION_SUR = "PEMEX_REGION_SUR", "PEMEX Region Sur"
        PEMEX_REGION_NORTE = "PEMEX_REGION_NORTE", "PEMEX Region Norte"
        PEMEX_REGION_MARINA = "PEMEX_REGION_MARINA", "PEMEX Region Marina"
        INTERNO = "INTERNO", "Proyecto Interno"
        OTRO = "OTRO", "Otro"

    proyecto = models.CharField(
        max_length=30,
        choices=Proyecto.choices,
        verbose_name="Proyecto",
    )

    num_falla = models.CharField(
        max_length=20,
        unique=True,
        editable=False,
        blank=True,
        verbose_name="Numero de falla",
        help_text="Folio autogenerado, formato F-<anio>-<consecutivo>.",
    )

    fecha = models.DateField(
        default=timezone.now,
        verbose_name="Fecha del reporte",
    )

    # Campo original (texto libre). Se conserva con otro nombre para no
    # perder el historico ya capturado; el campo nuevo de abajo es el
    # que se usa de aqui en adelante en formularios/plantillas.
    unidad_medica_legado = models.CharField(
        max_length=150,
        blank=True,
        verbose_name="Unidad médica (texto libre, histórico)",
        help_text="Campo original antes de existir el catálogo de unidades médicas. Solo lectura.",
        editable=False,
    )

    unidad_medica = models.ForeignKey(
        UnidadMedica,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="reportes_falla",
        verbose_name="Unidad médica",
    )

    equipo = models.ForeignKey(
        EquipoMedico,
        on_delete=models.PROTECT,
        related_name="reportes_falla",
        verbose_name="Equipo/Activo",
    )

    num_serie = models.CharField(
        max_length=100,
        editable=False,
        blank=True,
        verbose_name="Numero de serie",
        help_text="Se copia automaticamente de EquipoMedico.serie.",
    )

    class TipoFalla(models.TextChoices):
        MECANICA = "MECANICA", "Mecanica"
        ELECTRICA = "ELECTRICA", "Electrica"
        ELECTRONICA = "ELECTRONICA", "Electronica"
        SOFTWARE = "SOFTWARE", "Software"
        OTRA = "OTRA", "Otra"

    tipo_falla = models.CharField(
        max_length=20,
        choices=TipoFalla.choices,
        verbose_name="Tipo de falla",
    )

    class Urgencia(models.TextChoices):
        BAJA = "BAJA", "Baja"
        MEDIA = "MEDIA", "Media"
        ALTA = "ALTA", "Alta"

    urgencia = models.CharField(
        max_length=10,
        choices=Urgencia.choices,
        default=Urgencia.MEDIA,
        verbose_name="Urgencia",
    )

    problema_reportado = models.TextField(
        verbose_name="Problema reportado",
        help_text="Descripcion amplia de la falla observada.",
    )

    creado_en = models.DateTimeField(auto_now_add=True, verbose_name="Registrado el")
    actualizado_en = models.DateTimeField(auto_now=True, verbose_name="Ultima actualizacion")

    history = HistoricalRecords()

    class Meta:
        verbose_name = "Reporte de falla"
        verbose_name_plural = "Reportes de falla"
        ordering = ["-fecha", "-num_falla"]

    def __str__(self):
        return f"{self.num_falla or 'SIN FOLIO'} - {self.equipo} ({self.get_urgencia_display()})"

    def _generar_num_falla(self) -> str:
        anio_actual = timezone.now().year
        prefijo = f"F-{anio_actual}-"

        ultimo_folio = (
            ReporteFalla.objects.filter(num_falla__startswith=prefijo)
            .order_by("-num_falla")
            .values_list("num_falla", flat=True)
            .first()
        )

        if ultimo_folio:
            ultimo_consecutivo = int(ultimo_folio.replace(prefijo, ""))
            siguiente_consecutivo = ultimo_consecutivo + 1
        else:
            siguiente_consecutivo = 1

        return f"{prefijo}{siguiente_consecutivo:04d}"

    def save(self, *args, **kwargs):
        if not self.num_falla:
            self.num_falla = self._generar_num_falla()

        # EquipoMedico.serie es el campo correcto ahora (antes:
        # numero_serie_o_placas, del viejo modelo Activo).
        if self.equipo_id:
            self.num_serie = self.equipo.serie

        super().save(*args, **kwargs)

    ingeniero_principal = models.ForeignKey(
        User, 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True, 
        related_name='fallas_principales'
    )
    ingeniero_apoyo = models.ForeignKey(
        User, 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True, 
        related_name='fallas_apoyo'
    )
    estatus = models.CharField(
        max_length=20, 
        default='REPORTADA'
    ) # Asegúrate de que este campo exista o mantén el tuyo

    def __str__(self):
        return f"Falla {self.id} - {self.unidad_medica}"

class OrdenServicio(models.Model):
    reporte = models.OneToOneField(ReporteFalla, on_delete=models.CASCADE, related_name='orden_servicio')
    codigo_os = models.CharField(max_length=50, unique=True)
    fecha_servicio = models.DateField(auto_now_add=True)

    class Escenario(models.TextChoices):
        SOLUCIONADO = "SOLUCIONADO", "Resuelto al Momento"
        COMPRA_SITIO = "COMPRA_SITIO", "Compra en Sitio"
        REQUIERE_REQUI = "REQUIERE_REQUI", "Requiere Requisicion"
        REPROGRAMADO = "REPROGRAMADO", "Reprogramar Visita"

    # Este campo faltaba por completo: el template y la vista ya lo leian
    # y lo escribian (os.escenario / defaults={'escenario': ...}), pero
    # nunca existio en el modelo, asi que nunca se guardaba ni se mostraba.
    escenario = models.CharField(
        max_length=20,
        choices=Escenario.choices,
        blank=True,
        null=True,
        verbose_name="Escenario del servicio",
    )

    hora_inicio = models.TimeField()
    hora_cierre = models.TimeField()
    diagnostico_tecnico = models.TextField()

    class Clasificacion(models.TextChoices):
        PREVENTIVO = 'PREVENTIVO', 'Mantenimiento preventivo'
        CORRECTIVO = 'CORRECTIVO', 'Mantenimiento correctivo'
        INSTALACION = 'INSTALACION', 'Instalacion'
        OTRO = 'OTRO', 'Otro'

    clasificacion = models.CharField(max_length=20, choices=Clasificacion.choices, default=Clasificacion.CORRECTIVO)
    estado_situacional = models.CharField(max_length=20, default='FUNCIONAL')
    satisfaccion = models.IntegerField(default=5)

    firma_ingeniero = models.TextField(blank=True, null=True)
    nombre_responsable_medico = models.CharField(max_length=150)
    cargo_responsable_medico = models.CharField(max_length=100, blank=True, null=True)
    firma_responsable_medico = models.TextField(blank=True, null=True)

    def __str__(self):
        return self.codigo_os
    reporte = models.OneToOneField(ReporteFalla, on_delete=models.CASCADE, related_name='orden_servicio')
    codigo_os = models.CharField(max_length=50, unique=True)
    fecha_servicio = models.DateField(auto_now_add=True)
    hora_inicio = models.TimeField()
    hora_cierre = models.TimeField()
    diagnostico_tecnico = models.TextField()
    
    class Clasificacion(models.TextChoices):
        PREVENTIVO = 'PREVENTIVO', 'Mantenimiento preventivo'
        CORRECTIVO = 'CORRECTIVO', 'Mantenimiento correctivo'
        INSTALACION = 'INSTALACION', 'Instalación'
        OTRO = 'OTRO', 'Otro'
        
    clasificacion = models.CharField(max_length=20, choices=Clasificacion.choices, default=Clasificacion.CORRECTIVO)
    estado_situacional = models.CharField(max_length=20, default='FUNCIONAL')
    satisfaccion = models.IntegerField(default=5)
    
    # Almacenamos los trazos de firmas de canvas como Base64 largo
    firma_ingeniero = models.TextField(blank=True, null=True)
    nombre_responsable_medico = models.CharField(max_length=150)
    cargo_responsable_medico = models.CharField(max_length=100, blank=True, null=True)
    firma_responsable_medico = models.TextField(blank=True, null=True)

    def __str__(self):
        return self.codigo_os


class RefaccionUtilizada(models.Model):
    orden_servicio = models.ForeignKey(OrdenServicio, on_delete=models.CASCADE, related_name='refacciones')
    cantidad = models.IntegerField(default=1)
    unidad_medica = models.CharField(max_length=20, default="PZ") # Mapeado como lo pusimos en la vista
    descripcion = models.CharField(max_length=255)
    num_parte = models.CharField(max_length=100, blank=True, null=True)

    def __str__(self):
        return f"{self.cantidad} x {self.descripcion}"

class PreventivoProgramado(models.Model):
    """
    Mantenimiento preventivo agendado sobre un equipo (portado de
    schema_servicio.sql, tabla `preventivos_programados`). A diferencia
    de ReporteFalla (reactivo: algo ya se descompuso), esto es
    proactivo: mantenimiento calendarizado por frecuencia.
    """

    class Frecuencia(models.TextChoices):
        MENSUAL = "MENSUAL", "Mensual"
        TRIMESTRAL = "TRIMESTRAL", "Trimestral"
        SEMESTRAL = "SEMESTRAL", "Semestral"
        ANUAL = "ANUAL", "Anual"

    class EstadoPreventivo(models.TextChoices):
        PENDIENTE = "PENDIENTE", "Pendiente"
        REALIZADO = "REALIZADO", "Realizado"
        VENCIDO = "VENCIDO", "Vencido"

    equipo = models.ForeignKey(
        EquipoMedico, on_delete=models.CASCADE, related_name="preventivos",
        verbose_name="Equipo",
    )
    ingeniero_asignado = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="preventivos_asignados", verbose_name="Ingeniero asignado",
    )
    frecuencia = models.CharField(max_length=20, choices=Frecuencia.choices, default=Frecuencia.SEMESTRAL)
    proxima_fecha = models.DateField(verbose_name="Próxima fecha")
    ultima_fecha = models.DateField(null=True, blank=True, verbose_name="Última fecha realizada")
    estado = models.CharField(max_length=20, choices=EstadoPreventivo.choices, default=EstadoPreventivo.PENDIENTE)

    # Cuando el preventivo se realiza, se liga al ReporteFalla/OrdenServicio
    # generado para ese servicio (mismo flujo que una falla normal).
    reporte_generado = models.ForeignKey(
        ReporteFalla, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="preventivo_origen", verbose_name="Reporte generado",
    )

    notas = models.TextField(blank=True)
    creado_en = models.DateTimeField(auto_now_add=True)

    history = HistoricalRecords()

    class Meta:
        ordering = ["proxima_fecha"]
        verbose_name = "Preventivo programado"
        verbose_name_plural = "Preventivos programados"

    def __str__(self):
        return f"{self.equipo} — {self.get_frecuencia_display()} ({self.proxima_fecha})"

    @property
    def esta_vencido(self):
        return self.estado == self.EstadoPreventivo.PENDIENTE and self.proxima_fecha < timezone.now().date()
