"""
Vistas del modulo de Tesoreria - Viaticos.
"""

from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from usuarios.permisos import rol_requerido
from usuarios.models import PerfilUsuario

from .models import SolicitudViaticos


ROLES_TESORERIA = [PerfilUsuario.Rol.TESORERIA_AUXILIAR]


@rol_requerido(*ROLES_TESORERIA)
def bandeja_viaticos_view(request):
    """
    Bandeja de Tesoreria: solicitudes de viaticos generadas
    automaticamente desde Comisiones con hospedaje=True.
    """
    if request.method == "POST":
        return _procesar_accion(request)

    pendientes = (
        SolicitudViaticos.objects
        .filter(estatus=SolicitudViaticos.Estatus.PENDIENTE)
        .select_related("comision", "comision__creado_por")
        .order_by("fecha_inicio")
    )
    en_proceso = (
        SolicitudViaticos.objects
        .exclude(estatus=SolicitudViaticos.Estatus.PENDIENTE)
        .select_related("comision")
        .order_by("-creado_en")[:15]
    )

    return render(request, "tesoreria/bandeja_viaticos.html", {
        "pendientes": pendientes,
        "en_proceso": en_proceso,
    })


def _procesar_accion(request):
    solicitud = get_object_or_404(SolicitudViaticos, pk=request.POST.get("solicitud_id"))
    accion = request.POST.get("accion")

    if accion == "aprobar":
        monto = request.POST.get("monto_aprobado")
        if not monto:
            messages.error(request, "Indica el monto aprobado antes de continuar.")
            return redirect("tesoreria:bandeja_viaticos")
        solicitud.monto_aprobado = monto
        solicitud.estatus = SolicitudViaticos.Estatus.APROBADO
        solicitud.revisado_por = request.user
        solicitud.fecha_revision = timezone.now()
        solicitud.save()
        messages.success(request, "Viáticos aprobados.")

    elif accion == "pagar":
        solicitud.estatus = SolicitudViaticos.Estatus.PAGADO
        solicitud.save()
        messages.success(request, "Viáticos marcados como pagados.")

    elif accion == "rechazar":
        solicitud.estatus = SolicitudViaticos.Estatus.RECHAZADO
        solicitud.comentario = request.POST.get("comentario", "").strip()
        solicitud.revisado_por = request.user
        solicitud.fecha_revision = timezone.now()
        solicitud.save()
        messages.success(request, "Solicitud de viáticos rechazada.")

    return redirect("tesoreria:bandeja_viaticos")
