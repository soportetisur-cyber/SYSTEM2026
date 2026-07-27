from django.contrib import messages
from django.db.models import Sum, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from usuarios.permisos import rol_requerido
from usuarios.models import PerfilUsuario
from catalogos.models import UnidadMedica

from .models import SolicitudViaticos


ROLES_TESORERIA = [PerfilUsuario.Rol.TESORERIA_AUXILIAR]


@rol_requerido(*ROLES_TESORERIA)
def bandeja_viaticos_view(request):
    """
    Tablero de Tesoreria: KPIs del dia filtrados + dos vistas (Pagos / Historial)
    con filtros de busqueda, proyecto, fecha exacta y estatus.
    """
    if request.method == "POST":
        return _procesar_accion(request)

    hoy = timezone.localdate()

    # --- 1. CAPTURAR FILTROS DE LA URL ---
    tab = request.GET.get("tab", "pagos")
    busqueda = request.GET.get("q", "").strip()
    proyecto_id = request.GET.get("proyecto", "")
    dia_exacto = request.GET.get("dia", "")
    pill = request.GET.get("estado", "todos")

    # --- 2. QUERYSET BASE (Aplica los filtros de búsqueda y proyecto para los KPIs y la tabla) ---
    queryset_base = SolicitudViaticos.objects.select_related(
        "comision", "comision__creado_por", "comision__unidad_medica"
    )

    if proyecto_id:
        queryset_base = queryset_base.filter(comision__unidad_medica_id=proyecto_id)

    if busqueda:
        queryset_base = queryset_base.filter(
            Q(comision__creado_por__first_name__icontains=busqueda)
            | Q(comision__creado_por__last_name__icontains=busqueda)
            | Q(comision__creado_por__username__icontains=busqueda)
            | Q(unidad_medica_nombre__icontains=busqueda)
        )

    if dia_exacto:
        queryset_base = queryset_base.filter(fecha_pago_programada=dia_exacto)

    # --- 3. CÁLCULO DE KPIs DINÁMICOS (Basados en el queryset base filtrado) ---
    por_pagar_hoy = (
        queryset_base
        .filter(estatus=SolicitudViaticos.Estatus.PROGRAMADO, fecha_pago_programada=hoy)
        .aggregate(total=Sum("monto_aprobado"))["total"] or 0
    )
    
    por_aprobar = (
        queryset_base
        .filter(estatus=SolicitudViaticos.Estatus.PENDIENTE)
        .count()
    )
    
    # Corregido con __gte=hoy para que tome los programados de hoy en adelante de forma coherente
    programado_futuro = (
        queryset_base
        .filter(
            estatus=SolicitudViaticos.Estatus.PROGRAMADO,
            fecha_pago_programada__gte=hoy
        )
        .aggregate(total=Sum("monto_aprobado"))["total"] or 0
    )
    
    pagado_del_mes = (
        queryset_base
        .filter(
            estatus=SolicitudViaticos.Estatus.PAGADO, 
            fecha_pago_real__year=hoy.year, 
            fecha_pago_real__month=hoy.month
        )
        .aggregate(total=Sum("monto_aprobado"))["total"] or 0
    )

    # --- 4. APLICAR FILTROS ESPECÍFICOS DE LAS PESTAÑAS (TABS / PILLS) PARA LA TABLA ---
    solicitudes = queryset_base

    if tab == "pagos":
        solicitudes = solicitudes.filter(estatus__in=[
            SolicitudViaticos.Estatus.PENDIENTE,
            SolicitudViaticos.Estatus.APROBADO,
            SolicitudViaticos.Estatus.PROGRAMADO,
        ])
    else:
        if pill == "sin_pago":
            solicitudes = solicitudes.filter(estatus__in=[
                SolicitudViaticos.Estatus.PENDIENTE, 
                SolicitudViaticos.Estatus.APROBADO,
            ])
        elif pill == "tramitado":
            solicitudes = solicitudes.filter(estatus=SolicitudViaticos.Estatus.PROGRAMADO)
        elif pill == "completado":
            solicitudes = solicitudes.filter(estatus=SolicitudViaticos.Estatus.PAGADO)

    solicitudes = solicitudes.distinct().order_by("-creado_en")[:100]

    return render(request, "tesoreria/bandeja_viaticos.html", {
        "por_pagar_hoy": por_pagar_hoy,
        "por_aprobar": por_aprobar,
        "programado_futuro": programado_futuro,
        "pagado_del_mes": pagado_del_mes,
        "tab": tab,
        "busqueda": busqueda,
        "proyecto_id": proyecto_id,
        "dia_exacto": dia_exacto,
        "pill": pill,
        "solicitudes": solicitudes,
        "unidades_medicas": UnidadMedica.objects.filter(activa=True).order_by("nombre"),
        "hoy": hoy,
    })


def _procesar_accion(request):
    solicitud = get_object_or_404(SolicitudViaticos, pk=request.POST.get("solicitud_id"))
    accion = request.POST.get("accion")

    if accion == "aprobar":
        monto = request.POST.get("monto_aprobado")
        if not monto:
            messages.error(request, "Indica el monto aprobado antes de continuar.")
            return redirect("tesoreria:bandeja_viaticos")

        solicitud.hotel_nombre = request.POST.get("hotel_nombre", "")
        solicitud.folio_reservacion = request.POST.get("folio_reservacion", "")
        solicitud.fecha_checkin = request.POST.get("fecha_checkin") or None
        solicitud.fecha_checkout = request.POST.get("fecha_checkout") or None
        solicitud.detalles_hospedaje = request.POST.get("detalles_hospedaje", "")

        solicitud.monto_aprobado = monto
        solicitud.estatus = SolicitudViaticos.Estatus.APROBADO
        solicitud.revisado_por = request.user
        solicitud.fecha_revision = timezone.now()
        solicitud.save()
        messages.success(request, "Viáticos y reservación de hospedaje registrados correctamente.")

    elif accion == "programar":
        fecha = request.POST.get("fecha_pago_programada")
        if not fecha:
            messages.error(request, "Indica la fecha programada de pago.")
            return redirect("tesoreria:bandeja_viaticos")
        solicitud.fecha_pago_programada = fecha
        solicitud.estatus = SolicitudViaticos.Estatus.PROGRAMADO
        solicitud.programado_por = request.user
        solicitud.save()
        messages.success(request, "Pago programado.")

    elif accion == "subir_comprobante":
        archivo = request.FILES.get("comprobante_pago")
        if not archivo:
            messages.error(request, "Adjunta el comprobante de pago para poder marcarlo como completado.")
            return redirect("tesoreria:bandeja_viaticos")
        solicitud.comprobante_pago = archivo
        solicitud.estatus = SolicitudViaticos.Estatus.PAGADO
        solicitud.fecha_pago_real = timezone.now()
        solicitud.save()
        messages.success(request, "Comprobante registrado. Viáticos marcados como pagados.")

    elif accion == "rechazar":
        solicitud.estatus = SolicitudViaticos.Estatus.RECHAZADO
        solicitud.comentario = request.POST.get("comentario", "").strip()
        solicitud.revisado_por = request.user
        solicitud.fecha_revision = timezone.now()
        solicitud.save()
        messages.success(request, "Solicitud de viáticos rechazada.")

    return redirect("tesoreria:bandeja_viaticos")