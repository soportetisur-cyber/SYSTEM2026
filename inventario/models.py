from django.db import models
from django.contrib.auth.models import User

class EquipoMedico(models.Model):
    # Opciones de Clasificación de Riesgo
    class ClasificacionRiesgo(models.TextChoices):
        CLASE_I = 'CLASE I', 'Clase I'
        CLASE_IIA = 'CLASE IIA', 'Clase IIa'
        CLASE_IIB = 'CLASE IIB', 'Clase IIb'
        CLASE_III = 'CLASE III', 'Clase III'

    # Opciones de Estatus de Operación
    class EstatusEquipo(models.TextChoices):
        ACTIVO = 'ACTIVO', 'Activo (En Unidad Médica)'
        BODEGA = 'BODEGA', 'En Bodega'
        TRANSITO = 'TRANSITO', 'En Tránsito'
        RETRETE = 'PENDIENTE RETIRO', 'Pendiente de Retiro'
        INACTIVO = 'INACTIVO', 'Inactivo (Sin Operar)'

    # Opciones de Uso
    class TipoUso(models.TextChoices):
        ARRENDAMIENTO = 'ARRENDAMIENTO', 'Arrendamiento'
        PROPIO = 'PROPIO', 'Propio'
        COMODATO = 'COMODATO', 'Comodato'

    # --- EQUIPO PRINCIPAL ---
    no_inventario = models.CharField(max_length=50, unique=True, verbose_name="No. Inventario")
    equipo = models.CharField(max_length=150, verbose_name="Equipo Principal")
    marca = models.CharField(max_length=100, verbose_name="Marca")
    modelo = models.CharField(max_length=100, verbose_name="Modelo")
    serie = models.CharField(max_length=100, unique=True, verbose_name="No. de Serie")

    # --- EQUIPO SECUNDARIO / COMPONENTES ---
    equipo_secundario = models.CharField(max_length=150, blank=True, null=True, verbose_name="Equipo Secundario")
    marca_secundario = models.CharField(max_length=100, blank=True, null=True, verbose_name="Marca Secundaria")
    modelo_secundario = models.CharField(max_length=100, blank=True, null=True, verbose_name="Modelo Secundario")
    serie_secundario = models.CharField(max_length=100, blank=True, null=True, verbose_name="Serie Secundaria")

    # --- CLASIFICACIÓN Y LOGÍSTICA ---
    subpartida = models.CharField(max_length=100, blank=True, null=True, verbose_name="Subpartida")
    clasificacion_riesgo = models.CharField(
        max_length=20, 
        choices=ClasificacionRiesgo.choices, 
        default=ClasificacionRiesgo.CLASE_I,
        verbose_name="Clasificación de Riesgo"
    )
    uso = models.CharField(
        max_length=30,
        choices=TipoUso.choices,
        default=TipoUso.ARRENDAMIENTO,
        verbose_name="Uso / Modalidad"
    )

    # --- CONTROL DE PROYECTO Y UBICACIÓN ---
    empresa = models.CharField(max_length=150, default="HEALTHWORK", verbose_name="Empresa")
    cliente = models.CharField(max_length=150, verbose_name="Cliente")
    proyecto_activo = models.CharField(max_length=200, verbose_name="Identificación de Proyecto Activo")
    ubicacion = models.CharField(max_length=250, verbose_name="Ubicación / Clínica Hospital")
    municipio = models.CharField(max_length=100, verbose_name="Municipio")
    estado = models.CharField(max_length=100, verbose_name="Estado")
    zona = models.CharField(max_length=50, verbose_name="Zona")

    # --- ADMINISTRACIÓN Y COSTOS ---
    estatus = models.CharField(
        max_length=30,
        choices=EstatusEquipo.choices,
        default=EstatusEquipo.ACTIVO,
        verbose_name="Estatus"
    )
    estado = models.CharField(max_length=50, default="BUENO", verbose_name="Estado Físico")
    costo_equipo = models.DecimalField(max_digits=12, decimal_places=2, default=0.00, verbose_name="Costo del Equipo")
    fecha_entrega = models.DateField(blank=True, null=True, verbose_name="Fecha de Entrega")

    # --- Campos rescatados del modulo de servicio (Flask) ---
    area_solicitante = models.CharField(
        max_length=150, blank=True, verbose_name="Área Solicitante",
        help_text="Ej. Mastografía, Urgencias. Aparece en la Orden de Servicio.",
    )
    fecha_instalacion = models.DateField(null=True, blank=True, verbose_name="Fecha de Instalación")
    garantia_vence = models.DateField(null=True, blank=True, verbose_name="Vencimiento de Garantía")
    contrato_numero = models.CharField(max_length=100, blank=True, verbose_name="No. de Contrato")

    # Auditoría básica
    creado_en = models.DateTimeField(auto_now_add=True)
    actualizado_en = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Equipo Médico"
        verbose_name_plural = "Inventario de Equipos Médicos"
        ordering = ['id']

    def __str__(self):
        return f"[{self.no_inventario}] {self.equipo} - {self.serie}"


class AsignacionVehiculo(models.Model):
    """Bitácora de asignación de vehículos a ingenieros de campo."""
    activo = models.ForeignKey(EquipoMedico, on_delete=models.CASCADE, verbose_name="Vehículo / Activo", limit_choices_to={'subpartida': 'MÓVIL'})
    ingeniero = models.ForeignKey(User, on_delete=models.CASCADE, verbose_name="Ingeniero Asignado")
    fecha_inicio = models.DateField(verbose_name="Fecha de Inicio")
    fecha_fin = models.DateField(blank=True, null=True, verbose_name="Fecha de Fin")
    kilometraje_inicial = models.IntegerField(default=0, verbose_name="Kilometraje Inicial")
    
    creado_en = models.DateTimeField(auto_now_add=True)
    actualizado_en = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Asignación de Vehículo"
        verbose_name_plural = "Asignaciones de Vehículos"


class Resguardo(models.Model):
    """Control de custodias y resguardos de los activos del sistema."""
    class EstatusResguardo(models.TextChoices):
        VIGENTE = 'VIGENTE', 'Vigente'
        RELEVADO = 'RELEVADO', 'Relevado'
        CANCELADO = 'CANCELADO', 'Cancelado'

    activo = models.ForeignKey(EquipoMedico, on_delete=models.CASCADE, verbose_name="Activo Resguardado")
    responsable = models.ForeignKey(User, on_delete=models.CASCADE, verbose_name="Responsable")
    fecha_firma = models.DateField(verbose_name="Fecha de Firma")
    estatus_resguardo = models.CharField(
        max_length=20,
        choices=EstatusResguardo.choices,
        default=EstatusResguardo.VIGENTE,
        verbose_name="Estatus del Resguardo"
    )
    
    creado_en = models.DateTimeField(auto_now_add=True)
    actualizado_en = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Resguardo"
        verbose_name_plural = "Resguardos"


class VehiculoFlota(models.Model):
    """Catálogo de la flota vehicular disponible para los ingenieros."""
    class EstatusVehiculo(models.TextChoices):
        DISPONIBLE = 'DISPONIBLE', 'Disponible en Patio'
        EN_RUTA = 'EN_RUTA', 'En Ruta / Asignado'
        TALLER = 'TALLER', 'En Mantenimiento'

    economico = models.CharField(max_length=20, unique=True, verbose_name="No. Económico")
    placas = models.CharField(max_length=20, unique=True, verbose_name="Placas")
    marca_modelo = models.CharField(max_length=150, verbose_name="Marca y Modelo")
    estatus = models.CharField(
        max_length=20,
        choices=EstatusVehiculo.choices,
        default=EstatusVehiculo.DISPONIBLE,
        verbose_name="Estatus"
    )

    class Meta:
        verbose_name = "Vehículo de la Flota"
        verbose_name_plural = "Flota Vehicular"

    def __str__(self):
        return f"[{self.economico}] {self.marca_modelo} ({self.placas})"


class SolicitudTransporte(models.Model):
    """Solicitudes de transporte vinculadas a equipos, fallas y viáticos."""
    class EstadoSolicitud(models.TextChoices):
        NUEVA = 'NUEVA', 'Nueva'
        POR_ASIGNAR = 'POR_ASIGNAR', 'Por Asignar'
        EN_RUTA = 'EN_RUTA', 'En Ruta'
        CERRADA = 'CERRADA', 'Cerrada'

    folio = models.CharField(max_length=30, unique=True, verbose_name="Folio (RM-2026-XXX)")
    folio_viaticos = models.CharField(max_length=30, verbose_name="Folio Viáticos (V-2026-XXX)")
    solicita = models.ForeignKey(User, on_delete=models.CASCADE, related_name='solicitudes_hechas', verbose_name="Usuario que Solicita")
    para_ingeniero = models.CharField(max_length=150, verbose_name="Asignado para / Beneficiario")
    destino_motivo = models.CharField(max_length=250, verbose_name="Destino / Motivo del Viaje")
    
    equipo_medico = models.ForeignKey(EquipoMedico, on_delete=models.SET_NULL, blank=True, null=True, verbose_name="Equipo Vinculado")
    vehiculo_asignado = models.ForeignKey(VehiculoFlota, on_delete=models.SET_NULL, blank=True, null=True, verbose_name="Vehículo")
    
    tareas_totales = models.IntegerField(default=1, verbose_name="Número de Tareas")
    tiene_viaticos = models.BooleanField(default=True, verbose_name="¿Tiene Viáticos?")
    estado = models.CharField(
        max_length=20,
        choices=EstadoSolicitud.choices,
        default=EstadoSolicitud.NUEVA,
        verbose_name="Estado de la Solicitud"
    )
    
    fecha_solicitud = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Solicitud de Transporte"
        verbose_name_plural = "Solicitudes de Transporte"
        ordering = ['-fecha_solicitud']

    def __str__(self):
        return f"{self.folio} - {self.destino_motivo[:30]}"