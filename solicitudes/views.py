"""
Vistas del modulo de Gestion de Comisiones (panel del Coordinador +
autorizacion del Administrador).
"""

from django.contrib import messages
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from catalogos.models import UnidadMedica
from vehiculos.models import Vehiculo
from usuarios.permisos import rol_requerido, es_administrador
from usuarios.models import PerfilUsuario

from .models import Comision


# Cualquier variante de "Coordinador" puede usar el dashboard.
ROLES_COORDINADOR = [
    r for r in PerfilUsuario.Rol.values
    if r.startswith("COORDINADOR") or r.startswith("COORDINACION")
]


@rol_requerido(*ROLES_COORDINADOR)
def dashboard_comisiones_view(request):
    """
    Panel unificado del Coordinador: ve sus comisiones (en cualquier
    estatus) y puede crear una nueva desde el mismo lugar.
    """
    if request.method == "POST":
        return _procesar_nueva_comision(request)

    comisiones = (
        Comision.objects
        .filter(creado_por=request.user)
        .select_related("unidad_medica", "vehiculo")
        .prefetch_related("ingenieros_asignados")
        .order_by("-creado_en")
    )

    # Calculamos viaticos reales para las comisiones autorizadas que tengan vehiculo
    for c in comisiones:
        if c.estatus == Comision.Estatus.AUTORIZADA and c.vehiculo:
            c.viaticos_calculados = c.calcular_viaticos_comida_reales()
        else:
            c.viaticos_calculados = None

    return render(request, "solicitudes/dashboard_comisiones.html", {
        "comisiones": comisiones,
        "ingenieros": User.objects.filter(is_active=True).order_by("first_name", "username"),
        "vehiculos": Vehiculo.objects.filter(estado=Vehiculo.EstadoVehiculo.DISPONIBLE).order_by("placa"),
        "unidades_medicas": UnidadMedica.objects.filter(activa=True).order_by("nombre"),
        "transportes": Comision.Transporte.choices,
    })


def _procesar_nueva_comision(request):
    datos = request.POST

    campos_requeridos = ["unidad_medica", "motivo_servicio", "fecha_inicio", "fecha_fin"]
    faltantes = [c for c in campos_requeridos if not datos.get(c)]
    ingenieros_ids = request.POST.getlist("ingenieros_asignados")

    if faltantes or not ingenieros_ids:
        messages.error(request, "Faltan campos obligatorios (incluyendo al menos un ingeniero asignado).")
        return redirect("solicitudes:dashboard_comisiones")

    comision = Comision(
        creado_por=request.user,
        vehiculo_id=datos.get("vehiculo") or None,
        requiere_hospedaje=datos.get("requiere_hospedaje") == "on",
        transporte=datos.get("transporte", Comision.Transporte.NA),
        unidad_medica_id=datos.get("unidad_medica"),
        motivo_servicio=datos.get("motivo_servicio", "").strip(),
        fecha_inicio=datos.get("fecha_inicio"),
        fecha_fin=datos.get("fecha_fin"),
        estatus=Comision.Estatus.PENDIENTE,
    )

    try:
        comision.full_clean(exclude=["ingenieros_asignados"])
    except ValidationError as error:
        for campo, errores in error.message_dict.items():
            for mensaje in errores:
                messages.error(request, f"{campo}: {mensaje}")
        return redirect("solicitudes:dashboard_comisiones")

    comision.save()
    comision.ingenieros_asignados.set(ingenieros_ids)

    # --- 1. Asignacion: ya quedo reflejada via ingenieros_asignados (M2M).
    #     Si mas adelante quieres que esto tambien cree/actualice un
    #     RegistroViaje o bloquee agenda, aqui es donde se conecta.

    # --- 2. Autorizacion y VoBo: el estatus PENDIENTE ya la deja en la
    #     bandeja de autorizacion del Administrador (ver autorizar_comision_view).

    # --- 3. Integracion con Tesoreria: automatico si hospedaje=True.
    comision.notificar_tesoreria_si_aplica()

    messages.success(request, "Comisión enviada para autorización.")
    return redirect("solicitudes:dashboard_comisiones")


@rol_requerido(*ROLES_COORDINADOR)
def cancelar_comision_view(request, pk):
    if request.method != "POST":
        return redirect("solicitudes:dashboard_comisiones")

    comision = get_object_or_404(Comision, pk=pk, creado_por=request.user)
    if comision.estatus != Comision.Estatus.PENDIENTE:
        messages.error(request, "Solo puedes cancelar comisiones que sigan pendientes.")
        return redirect("solicitudes:dashboard_comisiones")

    comision.delete()
    messages.success(request, "Comisión cancelada.")
    return redirect("solicitudes:dashboard_comisiones")


# ======================================================================
# AUTORIZACION (solo Administrador / Direccion / Gerente VoBo)
# ======================================================================

@rol_requerido(PerfilUsuario.Rol.ADMINISTRADOR, PerfilUsuario.Rol.DIRECCION, PerfilUsuario.Rol.GERENTE_VOBO)
def autorizar_comisiones_view(request):
    if request.method == "POST":
        comision = get_object_or_404(Comision, pk=request.POST.get("comision_id"))
        accion = request.POST.get("accion")

        if accion == "autorizar":
            comision.estatus = Comision.Estatus.AUTORIZADA
            comision.autorizado_por = request.user
            comision.fecha_autorizacion = timezone.now()
            comision.save()
            messages.success(request, "Comisión autorizada.")
        elif accion == "rechazar":
            comision.estatus = Comision.Estatus.RECHAZADA
            comision.autorizado_por = request.user
            comision.fecha_autorizacion = timezone.now()
            comision.comentario_autorizacion = request.POST.get("comentario", "").strip()
            comision.save()
            messages.success(request, "Comisión rechazada.")

        return redirect("solicitudes:autorizar_comisiones")

    pendientes = (
        Comision.objects
        .filter(estatus=Comision.Estatus.PENDIENTE)
        .select_related("creado_por", "unidad_medica", "vehiculo")
        .prefetch_related("ingenieros_asignados")
        .order_by("fecha_inicio")
    )
    return render(request, "solicitudes/autorizar_comisiones.html", {"pendientes": pendientes})
