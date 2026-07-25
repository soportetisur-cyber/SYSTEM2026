"""
Modulo de Vehiculos (portado desde el proyecto Flask v02062026, modulo
'flota' -- se excluyo explicitamente el modulo 'servicio' de ese proyecto).

Cubre las 5 areas del modulo original:
    1. Vehiculo + FotoVehiculo      -> Gestion de Flota
    2. RegistroViaje + FotoRegistro -> Registros de entrada/salida
    3. SolicitudVehiculo            -> Solicitudes/reservas
    4. Incidencia                   -> Incidencias
    5. DocumentoVehiculo            -> Documentos (el "Calendario" no es un
       modelo nuevo: se construye a partir de RegistroViaje/SolicitudVehiculo
       ya existentes, en la vista correspondiente).

Auditado con django-simple-history donde aplica, siguiendo el mismo
patron que el resto del sistema (ISO).
"""

from django.conf import settings
from django.db import models

from simple_history.models import HistoricalRecords


# ======================================================================
# 1. GESTION DE FLOTA
# ======================================================================

class Vehiculo(models.Model):
    """
    Catalogo de vehiculos de la flota. Equivale a la tabla `vehiculos`
    del proyecto Flask original.
    """

    class TipoVehiculo(models.TextChoices):
        CAMIONETA = "CAMIONETA", "Camioneta"
        SEDAN = "SEDAN", "Sedán"
        VAN = "VAN", "Van"
        MOTOCICLETA = "MOTOCICLETA", "Motocicleta"
        OTRO = "OTRO", "Otro"

    class EstadoVehiculo(models.TextChoices):
        DISPONIBLE = "DISPONIBLE", "Disponible"
        EN_RUTA = "EN_RUTA", "En Ruta"
        TALLER = "TALLER", "En Taller"
        BAJA = "BAJA", "Baja"

    placa = models.CharField(max_length=20, unique=True, verbose_name="Placa")
    marca = models.CharField(max_length=80, blank=True, verbose_name="Marca")
    modelo = models.CharField(max_length=80, blank=True, verbose_name="Modelo")
    anio = models.PositiveIntegerField(null=True, blank=True, verbose_name="Año")
    tipo = models.CharField(
        max_length=20, choices=TipoVehiculo.choices,
        default=TipoVehiculo.CAMIONETA, verbose_name="Tipo",
    )
    odometro = models.PositiveIntegerField(default=0, verbose_name="Odómetro")
    notas = models.TextField(blank=True, verbose_name="Notas")
    estado = models.CharField(
        max_length=20, choices=EstadoVehiculo.choices,
        default=EstadoVehiculo.DISPONIBLE, verbose_name="Estado",
    )
    # En el schema original era NOT NULL sin default; aqui se le pone un
    # default razonable para no bloquear altas rapidas.
    empresa = models.CharField(max_length=150, default="Centro Médico", verbose_name="Empresa")

    creado_en = models.DateTimeField(auto_now_add=True)
    actualizado_en = models.DateTimeField(auto_now=True)

    history = HistoricalRecords()

    class Meta:
        ordering = ["placa"]
        verbose_name = "Vehículo"
        verbose_name_plural = "Vehículos"

    def __str__(self):
        return f"{self.placa} — {self.marca} {self.modelo}".strip()

    @property
    def foto_actual(self):
        """Ultimo snapshot de fotos registrado para este vehiculo, o None."""
        return self.fotos.first()


class FotoVehiculo(models.Model):
    """
    Snapshot de las 7 fotos de un vehiculo en un momento dado (alta,
    reactivacion, actualizacion). Equivale a `historial_fotos`.
    """

    vehiculo = models.ForeignKey(Vehiculo, on_delete=models.CASCADE, related_name="fotos")
    fecha = models.DateTimeField(auto_now_add=True)

    foto_frontal = models.ImageField(upload_to="vehiculos/fotos/%Y/%m/", blank=True, null=True)
    foto_lateral_derecho = models.ImageField(upload_to="vehiculos/fotos/%Y/%m/", blank=True, null=True)
    foto_lateral_izquierdo = models.ImageField(upload_to="vehiculos/fotos/%Y/%m/", blank=True, null=True)
    foto_trasera = models.ImageField(upload_to="vehiculos/fotos/%Y/%m/", blank=True, null=True)
    foto_interior_1 = models.ImageField(upload_to="vehiculos/fotos/%Y/%m/", blank=True, null=True)
    foto_interior_2 = models.ImageField(upload_to="vehiculos/fotos/%Y/%m/", blank=True, null=True)
    foto_interior_3 = models.ImageField(upload_to="vehiculos/fotos/%Y/%m/", blank=True, null=True)

    notas = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["-fecha"]
        verbose_name = "Foto de vehículo"
        verbose_name_plural = "Historial de fotos"

    def __str__(self):
        return f"Fotos de {self.vehiculo.placa} — {self.fecha:%Y-%m-%d}"


# ======================================================================
# 2. REGISTROS DE ENTRADA/SALIDA
# ======================================================================

class RegistroViaje(models.Model):
    """
    Check-in / check-out de un viaje con un vehiculo. Equivale a la
    tabla `registros`.
    """

    class TipoRegistro(models.TextChoices):
        SALIDA = "SALIDA", "Salida"
        ENTRADA = "ENTRADA", "Entrada"

    vehiculo = models.ForeignKey(Vehiculo, on_delete=models.PROTECT, related_name="registros")
    conductor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
        related_name="viajes_como_conductor", verbose_name="Conductor",
    )
    registrado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="viajes_registrados", verbose_name="Registrado por",
    )

    tipo = models.CharField(max_length=10, choices=TipoRegistro.choices, verbose_name="Tipo")
    destino = models.CharField(max_length=200, blank=True)
    motivo = models.CharField(max_length=255, blank=True)
    pasajeros = models.CharField(max_length=255, blank=True, help_text="Nombres separados por coma.")

    odometro_salida = models.PositiveIntegerField(null=True, blank=True)
    odometro_entrada = models.PositiveIntegerField(null=True, blank=True)
    km_recorridos = models.PositiveIntegerField(null=True, blank=True, editable=False)

    descripcion_carga = models.TextField(blank=True)
    notas = models.TextField(blank=True)

    fecha_hora = models.DateTimeField(auto_now_add=True)

    history = HistoricalRecords()

    class Meta:
        ordering = ["-fecha_hora"]
        verbose_name = "Registro de viaje"
        verbose_name_plural = "Registros de viaje"

    def __str__(self):
        return f"{self.get_tipo_display()} — {self.vehiculo.placa} ({self.fecha_hora:%Y-%m-%d %H:%M})"

    def save(self, *args, **kwargs):
        # km_recorridos se calcula solo cuando ya hay ambos odometros
        # (normalmente al cerrar el registro de ENTRADA).
        if self.odometro_salida is not None and self.odometro_entrada is not None:
            self.km_recorridos = max(self.odometro_entrada - self.odometro_salida, 0)
        super().save(*args, **kwargs)


class FotoRegistroViaje(models.Model):
    """Fotos adjuntas a un registro de viaje (evidencia de entrada/salida)."""

    registro = models.ForeignKey(RegistroViaje, on_delete=models.CASCADE, related_name="fotos")
    imagen = models.ImageField(upload_to="vehiculos/registros/%Y/%m/")

    class Meta:
        verbose_name = "Foto de registro"
        verbose_name_plural = "Fotos de registros"


# ======================================================================
# 3. SOLICITUDES / RESERVAS
# ======================================================================

class SolicitudVehiculo(models.Model):
    """Reserva de un vehiculo para una fecha futura. Equivale a `solicitudes`."""

    class EstadoSolicitud(models.TextChoices):
        PENDIENTE = "PENDIENTE", "Pendiente"
        APROBADA = "APROBADA", "Aprobada"
        RECHAZADA = "RECHAZADA", "Rechazada"
        CANCELADA = "CANCELADA", "Cancelada"
        COMPLETADA = "COMPLETADA", "Completada"  # se marca sola al registrar la salida

    solicitante = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
        related_name="solicitudes_vehiculo", verbose_name="Solicitante",
    )
    vehiculo_solicitado = models.ForeignKey(
        Vehiculo, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="solicitudes_como_preferido", verbose_name="Vehículo solicitado",
    )
    vehiculo_asignado = models.ForeignKey(
        Vehiculo, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="solicitudes_asignadas", verbose_name="Vehículo asignado",
    )
    fecha_uso = models.DateField(verbose_name="Fecha de uso")
    motivo = models.CharField(max_length=255, verbose_name="Motivo")
    destino = models.CharField(max_length=200, verbose_name="Destino")
    estado = models.CharField(
        max_length=20, choices=EstadoSolicitud.choices,
        default=EstadoSolicitud.PENDIENTE, verbose_name="Estado",
    )
    creado_en = models.DateTimeField(auto_now_add=True)

    history = HistoricalRecords()

    class Meta:
        ordering = ["-fecha_uso"]
        verbose_name = "Solicitud de vehículo"
        verbose_name_plural = "Solicitudes de vehículo"

    def __str__(self):
        return f"{self.solicitante} — {self.destino} ({self.fecha_uso})"


# ======================================================================
# 4. INCIDENCIAS
# ======================================================================

class Incidencia(models.Model):
    """Reporte de un incidente (choque, falla mecánica, multa, etc.)."""

    class Gravedad(models.TextChoices):
        LEVE = "LEVE", "Leve"
        MODERADA = "MODERADA", "Moderada"
        GRAVE = "GRAVE", "Grave"

    vehiculo = models.ForeignKey(Vehiculo, on_delete=models.PROTECT, related_name="incidencias")
    reportado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
        related_name="incidencias_reportadas", verbose_name="Reportado por",
    )
    fecha = models.DateTimeField(auto_now_add=True)
    gravedad = models.CharField(max_length=10, choices=Gravedad.choices, default=Gravedad.LEVE)
    descripcion = models.TextField()
    resuelta = models.BooleanField(default=False)

    history = HistoricalRecords()

    class Meta:
        ordering = ["-fecha"]
        verbose_name = "Incidencia"
        verbose_name_plural = "Incidencias"

    def __str__(self):
        return f"{self.vehiculo.placa} — {self.get_gravedad_display()} ({self.fecha:%Y-%m-%d})"


# ======================================================================
# 5. DOCUMENTOS
# ======================================================================

class DocumentoVehiculo(models.Model):
    """Archivos asociados a un vehiculo: tarjeta de circulación, seguro, etc."""

    class TipoDocumento(models.TextChoices):
        TARJETA_CIRCULACION = "TARJETA_CIRCULACION", "Tarjeta de Circulación"
        SEGURO = "SEGURO", "Póliza de Seguro"
        VERIFICACION = "VERIFICACION", "Verificación Vehicular"
        OTRO = "OTRO", "Otro"

    vehiculo = models.ForeignKey(Vehiculo, on_delete=models.CASCADE, related_name="documentos")
    tipo_documento = models.CharField(
        max_length=30, choices=TipoDocumento.choices,
        default=TipoDocumento.OTRO, verbose_name="Tipo de documento",
    )
    archivo = models.FileField(upload_to="vehiculos/documentos/%Y/%m/")
    fecha_vencimiento = models.DateField(null=True, blank=True)
    subido_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-subido_en"]
        verbose_name = "Documento de vehículo"
        verbose_name_plural = "Documentos de vehículo"

    def __str__(self):
        return f"{self.get_tipo_documento_display()} — {self.vehiculo.placa}"
