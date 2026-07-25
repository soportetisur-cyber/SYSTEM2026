from datetime import timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import render, get_object_or_404, redirect
from django.utils import timezone

from .models import EquipoMedico, SolicitudTransporte, VehiculoFlota
from mantenimientos.models import ReporteFalla, OrdenServicio, PreventivoProgramado

# Asegúrate de que este nombre sea idéntico:
def tablero_inventario(request):
    total_equipos = EquipoMedico.objects.count()
    en_unidades = EquipoMedico.objects.filter(estatus='ACTIVO').count()
    en_bodega = EquipoMedico.objects.filter(estatus='BODEGA').count()
    en_transito = EquipoMedico.objects.filter(estatus='TRANSITO').count()
    pendiente_retiro = EquipoMedico.objects.filter(estatus='PENDIENTE RETIRO').count()
    inactivos = EquipoMedico.objects.filter(estatus='INACTIVO').count()

    equipos = EquipoMedico.objects.all()

    context = {
        'total_equipos': total_equipos,
        'en_unidades': en_unidades,
        'en_bodega': en_bodega,
        'en_transito': en_transito,
        'pendiente_retiro': pendiente_retiro,
        'inactivos': inactivos,
        'equipos': equipos,
    }
    return render(request, 'inventario/tablero_inventario.html', context)

def tablero_solicitudes(request):
    # KPIs principales para el tablero de logística
    solicitudes_activas = SolicitudTransporte.objects.filter(estado__in=['NUEVA', 'POR_ASIGNAR', 'EN_RUTA']).count()
    por_asignar = SolicitudTransporte.objects.filter(estado='POR_ASIGNAR').count()
    en_ruta = SolicitudTransporte.objects.filter(estado='EN_RUTA').count()
    
    # Contadores de la flota vehicular
    vehiculos_en_uso = VehiculoFlota.objects.filter(estatus='EN_RUTA').count()
    total_vehiculos = VehiculoFlota.objects.count() or 16 # Fallback a 16 por diseño
    vehiculos_disponibles = VehiculoFlota.objects.filter(estatus='DISPONIBLE').count()

    # Listado de solicitudes para la tabla principal
    solicitudes = SolicitudTransporte.objects.all()

    context = {
        'solicitudes_activas': solicitudes_activas,
        'por_asignar': por_asignar,
        'en_ruta': en_ruta,
        'vehiculos_en_uso': vehiculos_en_uso,
        'total_vehiculos': total_vehiculos,
        'vehiculos_disponibles': vehiculos_disponibles,
        'solicitudes': solicitudes,
        'mantenimientos_proximos': 0, # Mapeable con tu app de mantenimientos después
    }
    return render(request, 'inventario/tablero_solicitudes.html', context)


def _estado_vencimiento(fecha, hoy, dias_por_vencer=60):
    """Igual patron que ya usamos para documentos de vehiculos, pero con
    ventana de 60 dias para garantias (suelen avisarse con mas anticipacion
    que un documento de circulacion)."""
    if not fecha:
        return "sin_dato"
    if fecha < hoy:
        return "vencida"
    if fecha <= hoy + timedelta(days=dias_por_vencer):
        return "por_vencer"
    return "vigente"


def ficha_equipo_view(request, pk):
    """
    Ficha completa de un EquipoMedico: datos generales, garantia/contrato,
    e historial unificado de fallas, ordenes de servicio y preventivos
    (todo lo que vive en la app mantenimientos, referenciado por FK a
    este equipo).
    """
    equipo = get_object_or_404(EquipoMedico, pk=pk)
    hoy = timezone.localdate()

    fallas = (
        ReporteFalla.objects
        .filter(equipo=equipo)
        .select_related("unidad_medica", "ingeniero_principal")
        .order_by("-fecha")
    )

    servicios = (
        OrdenServicio.objects
        .filter(reporte__equipo=equipo)
        .select_related("reporte")
        .order_by("-fecha_servicio")
    )

    preventivos = (
        PreventivoProgramado.objects
        .filter(equipo=equipo)
        .select_related("ingeniero_asignado")
        .order_by("proxima_fecha")
    )

    context = {
        "equipo": equipo,
        "fallas": fallas,
        "servicios": servicios,
        "preventivos": preventivos,
        "estado_garantia": _estado_vencimiento(equipo.garantia_vence, hoy),
        "total_fallas_abiertas": fallas.exclude(estatus__in=["RESUELTA", "FINALIZADA"]).count(),
        "total_preventivos_vencidos": sum(1 for p in preventivos if p.esta_vencido),
    }
    return render(request, "inventario/ficha_equipo.html", context)


# ======================================================================
# ALTA / EDICIÓN DE EQUIPOS
# ======================================================================

# Campos que se leen del formulario (comparten alta y edición). Los que
# no vienen en el form (auto_now_add / auto_now) nunca se tocan aquí.
_CAMPOS_FORM_EQUIPO = [
    "no_inventario", "equipo", "marca", "modelo", "serie",
    "equipo_secundario", "marca_secundario", "modelo_secundario", "serie_secundario",
    "subpartida", "clasificacion_riesgo", "uso",
    "empresa", "cliente", "proyecto_activo", "ubicacion", "municipio", "estado", "zona",
    "estatus", "costo_equipo", "fecha_entrega",
    "area_solicitante", "fecha_instalacion", "garantia_vence", "contrato_numero",
]


def _guardar_equipo_desde_form(request, equipo):
    """Aplica los campos de request.POST sobre una instancia de EquipoMedico
    (nueva o existente) y la guarda. Regresa (ok, error)."""
    datos = request.POST

    if not datos.get("no_inventario") or not datos.get("equipo") or not datos.get("serie"):
        return False, "No. de inventario, equipo y número de serie son obligatorios."

    for campo in _CAMPOS_FORM_EQUIPO:
        valor = datos.get(campo, "").strip()
        if campo in ("costo_equipo",):
            setattr(equipo, campo, valor or 0)
        elif campo in ("fecha_entrega", "fecha_instalacion", "garantia_vence"):
            setattr(equipo, campo, valor or None)
        else:
            setattr(equipo, campo, valor)

    equipo.save()
    return True, None


@login_required
def dar_alta_equipo_view(request):
    if request.method == "POST":
        equipo = EquipoMedico()
        ok, error = _guardar_equipo_desde_form(request, equipo)
        if not ok:
            messages.error(request, error)
            return redirect("inventario:dar_alta_equipo")
        messages.success(request, f"Equipo {equipo.no_inventario} dado de alta.")
        return redirect("inventario:ficha_equipo", pk=equipo.pk)

    return render(request, "inventario/form_equipo.html", {
        "equipo": None,
        "modo": "crear",
        "clasificaciones": EquipoMedico.ClasificacionRiesgo.choices,
        "usos": EquipoMedico.TipoUso.choices,
        "estatus_opciones": EquipoMedico.EstatusEquipo.choices,
    })


@login_required
def editar_equipo_view(request, pk):
    equipo = get_object_or_404(EquipoMedico, pk=pk)

    if request.method == "POST":
        ok, error = _guardar_equipo_desde_form(request, equipo)
        if not ok:
            messages.error(request, error)
            return redirect("inventario:editar_equipo", pk=equipo.pk)
        messages.success(request, f"Equipo {equipo.no_inventario} actualizado.")
        return redirect("inventario:ficha_equipo", pk=equipo.pk)

    return render(request, "inventario/form_equipo.html", {
        "equipo": equipo,
        "modo": "editar",
        "clasificaciones": EquipoMedico.ClasificacionRiesgo.choices,
        "usos": EquipoMedico.TipoUso.choices,
        "estatus_opciones": EquipoMedico.EstatusEquipo.choices,
    })


# ======================================================================
# LISTADOS FILTRADOS (Bodegas / Tránsito / Necesidades de contrato)
# ======================================================================

@login_required
def lista_bodega_view(request):
    equipos = EquipoMedico.objects.filter(estatus=EquipoMedico.EstatusEquipo.BODEGA).order_by("equipo")
    return render(request, "inventario/lista_equipos_filtrados.html", {
        "titulo": "Equipos en Bodega",
        "subtitulo": "Equipos resguardados, disponibles para asignar a una unidad médica.",
        "equipos": equipos,
        "mostrar_garantia": False,
    })


@login_required
def lista_transito_view(request):
    equipos = EquipoMedico.objects.filter(estatus=EquipoMedico.EstatusEquipo.TRANSITO).order_by("equipo")
    return render(request, "inventario/lista_equipos_filtrados.html", {
        "titulo": "Equipos en Tránsito",
        "subtitulo": "Equipos en ruta logística, aún no instalados en su destino.",
        "equipos": equipos,
        "mostrar_garantia": False,
    })


@login_required
def necesidades_contrato_view(request):
    """
    Equipos que necesitan atención de contrato: garantía vencida, por vencer
    en 60 días, o sin número de contrato capturado. No es un estatus del
    equipo, es una alerta administrativa transversal a cualquier estatus.
    """
    hoy = timezone.localdate()
    limite = hoy + timedelta(days=60)

    equipos = (
        EquipoMedico.objects
        .filter(
            Q(garantia_vence__lt=hoy)
            | Q(garantia_vence__lte=limite, garantia_vence__gte=hoy)
            | Q(contrato_numero="")
        )
        .order_by("garantia_vence")
    )

    return render(request, "inventario/lista_equipos_filtrados.html", {
        "titulo": "Necesidades de Contrato",
        "subtitulo": "Garantías vencidas, por vencer en 60 días, o sin número de contrato.",
        "equipos": equipos,
        "mostrar_garantia": True,
        "hoy": hoy,
    })


# ======================================================================
# EXPORTAR A EXCEL
# ======================================================================

@login_required
def exportar_excel_view(request):
    """Exporta el inventario completo de EquipoMedico a un .xlsx."""
    try:
        import openpyxl
        from openpyxl.styles import Font
    except ImportError:
        messages.error(
            request,
            "Falta instalar la librería openpyxl. Corre: pip install openpyxl",
        )
        return redirect("inventario:tablero_recursos")

    columnas = [
        ("No. Inventario", "no_inventario"),
        ("Equipo", "equipo"),
        ("Marca", "marca"),
        ("Modelo", "modelo"),
        ("Serie", "serie"),
        ("Clasificación de riesgo", "get_clasificacion_riesgo_display"),
        ("Uso", "get_uso_display"),
        ("Estatus", "get_estatus_display"),
        ("Cliente", "cliente"),
        ("Proyecto", "proyecto_activo"),
        ("Ubicación", "ubicacion"),
        ("Municipio", "municipio"),
        ("Zona", "zona"),
        ("Área solicitante", "area_solicitante"),
        ("No. Contrato", "contrato_numero"),
        ("Fecha instalación", "fecha_instalacion"),
        ("Garantía vence", "garantia_vence"),
        ("Costo", "costo_equipo"),
    ]

    libro = openpyxl.Workbook()
    hoja = libro.active
    hoja.title = "Inventario"

    hoja.append([titulo for titulo, _ in columnas])
    for celda in hoja[1]:
        celda.font = Font(bold=True)

    for equipo in EquipoMedico.objects.all().order_by("no_inventario"):
        fila = []
        for _, atributo in columnas:
            valor = getattr(equipo, atributo)
            if callable(valor):
                valor = valor()
            fila.append(str(valor) if valor is not None else "")
        hoja.append(fila)

    for columna in hoja.columns:
        ancho = max(len(str(c.value)) for c in columna) + 2
        hoja.column_dimensions[columna[0].column_letter].width = min(ancho, 40)

    response = HttpResponse(
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    nombre_archivo = f"inventario_equipos_{timezone.localdate():%Y%m%d}.xlsx"
    response["Content-Disposition"] = f'attachment; filename="{nombre_archivo}"'
    libro.save(response)
    return response