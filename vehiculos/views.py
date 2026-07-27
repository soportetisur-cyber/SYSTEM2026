"""
Vistas del modulo de Vehiculos.

Implementado:
    - Gestion de Flota (CRUD vehiculos + fotos)
    - Registros de entrada/salida
    - Solicitudes / Incidencias
    - Calendario (agenda construida a partir de RegistroViaje/SolicitudVehiculo)
    - Documentos (DocumentoVehiculo: tarjeta de circulacion, seguro, etc.)
"""

import calendar as calendar_module
from datetime import date, timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from .models import (
    Vehiculo, FotoVehiculo, RegistroViaje, FotoRegistroViaje, SolicitudVehiculo,
    Incidencia, DocumentoVehiculo,
)


CAMPOS_FOTOS = [
    "foto_frontal",
    "foto_lateral_derecho",
    "foto_lateral_izquierdo",
    "foto_trasera",
    "foto_interior_1",
    "foto_interior_2",
    "foto_interior_3",
]


def _crear_snapshot_fotos(vehiculo, files, notas=""):
    """
    Crea un FotoVehiculo nuevo solo si llego al menos un archivo en
    request.FILES para alguno de los 7 campos. Si no llego ninguna
    foto, no crea nada (evita snapshots vacios en el historial).
    """
    datos = {campo: files.get(campo) for campo in CAMPOS_FOTOS}
    if not any(datos.values()):
        return None

    return FotoVehiculo.objects.create(vehiculo=vehiculo, notas=notas, **datos)


@login_required
def gestion_flota_view(request):
    """
    Listado principal de la flota (excluye los vehiculos dados de baja,
    igual que el modulo original de Flask).
    """
    vehiculos = (
        Vehiculo.objects
        .exclude(estado=Vehiculo.EstadoVehiculo.BAJA)
        .prefetch_related("fotos")
        .order_by("placa")
    )
    # IDs de vehiculos con al menos una incidencia GRAVE sin resolver,
    # para pintar el aviso en su tarjeta.
    vehiculos_con_incidencia_grave = set(
        Incidencia.objects.filter(
            gravedad=Incidencia.Gravedad.GRAVE, resuelta=False
        ).values_list("vehiculo_id", flat=True)
    )
    vehiculos_baja = (
        Vehiculo.objects
        .filter(estado=Vehiculo.EstadoVehiculo.BAJA)
        .order_by("placa")
    )

    return render(request, "vehiculos/gestion_flota.html", {
        "vehiculos": vehiculos,
        "vehiculos_baja": vehiculos_baja,
        "vehiculos_con_incidencia_grave": vehiculos_con_incidencia_grave,
        "tipos": Vehiculo.TipoVehiculo.choices,
    })


@login_required
def agregar_vehiculo_view(request):
    """
    Alta de un vehiculo nuevo. Si la placa ya existe pero esta dada de
    baja, no crea un duplicado: redirige con un mensaje sugiriendo usar
    "Reactivar" en vez de "Agregar".
    """
    if request.method != "POST":
        return redirect("vehiculos:gestion_flota")

    placa = request.POST.get("placa", "").strip().upper()
    if not placa:
        messages.error(request, "La placa es obligatoria.")
        return redirect("vehiculos:gestion_flota")

    existente = Vehiculo.objects.filter(placa=placa).first()
    if existente:
        if existente.estado == Vehiculo.EstadoVehiculo.BAJA:
            messages.warning(
                request,
                f"La placa {placa} ya existe pero está dada de baja. "
                f"Usa 'Reactivar' en vez de crear un vehículo nuevo.",
            )
        else:
            messages.error(request, f"Ya existe un vehículo activo con la placa {placa}.")
        return redirect("vehiculos:gestion_flota")

    vehiculo = Vehiculo.objects.create(
        placa=placa,
        marca=request.POST.get("marca", "").strip(),
        modelo=request.POST.get("modelo", "").strip(),
        anio=request.POST.get("anio") or None,
        tipo=request.POST.get("tipo", Vehiculo.TipoVehiculo.CAMIONETA),
        odometro=request.POST.get("odometro") or 0,
        notas=request.POST.get("notas", "").strip(),
        empresa=request.POST.get("empresa", "Centro Médico").strip(),
    )

    _crear_snapshot_fotos(vehiculo, request.FILES, notas="Registro inicial de fotos.")

    messages.success(request, f"Vehículo {placa} agregado correctamente.")
    return redirect("vehiculos:gestion_flota")


@login_required
def editar_vehiculo_view(request, pk):
    """
    GET  -> formulario de edicion precargado.
    POST -> guarda cambios; si llegan fotos nuevas, crea un snapshot
            adicional en el historial (no borra los anteriores).
    """
    vehiculo = get_object_or_404(Vehiculo, pk=pk)

    if request.method == "POST":
        vehiculo.placa = request.POST.get("placa", vehiculo.placa).strip().upper()
        vehiculo.marca = request.POST.get("marca", "").strip()
        vehiculo.modelo = request.POST.get("modelo", "").strip()
        vehiculo.anio = request.POST.get("anio") or None
        vehiculo.tipo = request.POST.get("tipo", vehiculo.tipo)
        vehiculo.odometro = request.POST.get("odometro") or vehiculo.odometro
        vehiculo.notas = request.POST.get("notas", "").strip()
        vehiculo.estado = request.POST.get("estado", vehiculo.estado)
        vehiculo.empresa = request.POST.get("empresa", vehiculo.empresa).strip()
        vehiculo.save()

        _crear_snapshot_fotos(vehiculo, request.FILES, notas="Actualización de fotos.")

        messages.success(request, f"Vehículo {vehiculo.placa} actualizado correctamente.")
        return redirect("vehiculos:gestion_flota")

    return render(request, "vehiculos/editar_vehiculo.html", {
        "vehiculo": vehiculo,
        "tipos": Vehiculo.TipoVehiculo.choices,
        "estados": Vehiculo.EstadoVehiculo.choices,
    })


@login_required
def eliminar_vehiculo_view(request, pk):
    """
    "Eliminar" = baja logica (estado=BAJA), igual que el original en
    Flask. No se borra el registro para no perder el historial de
    viajes/incidencias/documentos ya asociados.
    """
    if request.method != "POST":
        return redirect("vehiculos:gestion_flota")

    vehiculo = get_object_or_404(Vehiculo, pk=pk)
    vehiculo.estado = Vehiculo.EstadoVehiculo.BAJA
    vehiculo.save()

    messages.success(request, f"Vehículo {vehiculo.placa} dado de baja.")
    return redirect("vehiculos:gestion_flota")


@login_required
def reactivar_vehiculo_view(request, pk):
    """Reactiva un vehiculo dado de baja, opcionalmente actualizando sus datos."""
    if request.method != "POST":
        return redirect("vehiculos:gestion_flota")

    vehiculo = get_object_or_404(Vehiculo, pk=pk)
    vehiculo.estado = Vehiculo.EstadoVehiculo.DISPONIBLE
    vehiculo.marca = request.POST.get("marca", vehiculo.marca).strip()
    vehiculo.modelo = request.POST.get("modelo", vehiculo.modelo).strip()
    vehiculo.anio = request.POST.get("anio") or vehiculo.anio
    vehiculo.tipo = request.POST.get("tipo", vehiculo.tipo)
    vehiculo.odometro = request.POST.get("odometro") or vehiculo.odometro
    vehiculo.notas = request.POST.get("notas", vehiculo.notas)
    vehiculo.empresa = request.POST.get("empresa", vehiculo.empresa).strip()
    vehiculo.save()

    messages.success(request, f"Vehículo {vehiculo.placa} reactivado.")
    return redirect("vehiculos:gestion_flota")


# ======================================================================
# REGISTROS DE ENTRADA / SALIDA
# ======================================================================

def _es_admin_o_supervisor(user):
    """Equivalente a los roles 'admin'/'supervisor' del proyecto Flask original."""
    return user.is_staff or user.is_superuser


def _crear_fotos_registro(registro, files):
    """Crea un FotoRegistroViaje por cada archivo recibido en el campo 'fotos'."""
    for archivo in files.getlist("fotos"):
        if archivo:
            FotoRegistroViaje.objects.create(registro=registro, imagen=archivo)


@login_required
def registrar_salida_view(request):
    """
    GET  -> formulario con los vehiculos DISPONIBLES y (si el usuario no
            es staff) bloquea el acceso si ya tiene una salida abierta.
    POST -> crea el RegistroViaje tipo SALIDA, pone el vehiculo EN_RUTA
            y actualiza su odometro.
    """
    es_staff = _es_admin_o_supervisor(request.user)

    # Reserva aprobada mas proxima del usuario (para pre-llenar el formulario).
    reserva_activa = None
    if not es_staff:
        reserva_activa = (
            SolicitudVehiculo.objects
            .filter(solicitante=request.user, estado=SolicitudVehiculo.EstadoSolicitud.APROBADA)
            .select_related("vehiculo_asignado")
            .order_by("fecha_uso")
            .first()
        )

    # Si el usuario normal ya tiene un vehiculo en transito a su nombre,
    # no le dejamos abrir una segunda salida (igual que el original).
    salida_abierta = None
    if not es_staff:
        ultimo_registro_por_vehiculo = (
            RegistroViaje.objects
            .filter(conductor=request.user, tipo=RegistroViaje.TipoRegistro.SALIDA)
            .filter(vehiculo__estado=Vehiculo.EstadoVehiculo.EN_RUTA)
            .select_related("vehiculo")
            .order_by("-fecha_hora")
            .first()
        )
        salida_abierta = ultimo_registro_por_vehiculo

    if request.method == "POST":
        if not es_staff and salida_abierta:
            messages.error(request, "Ya tienes una salida abierta. Registra la entrada antes de abrir otra.")
            return redirect("vehiculos:registrar_salida")

        vehiculo = get_object_or_404(Vehiculo, pk=request.POST.get("vehiculo_id"))
        conductor = (
            get_object_or_404(User, pk=request.POST.get("conductor_id"))
            if es_staff and request.POST.get("conductor_id")
            else request.user
        )
        odometro = int(request.POST.get("odometro") or vehiculo.odometro)
        reserva_id = request.POST.get("reserva_id")

        registro = RegistroViaje.objects.create(
            vehiculo=vehiculo,
            conductor=conductor,
            registrado_por=request.user,
            tipo=RegistroViaje.TipoRegistro.SALIDA,
            destino=request.POST.get("destino", "").strip(),
            motivo=request.POST.get("motivo", "").strip(),
            pasajeros=request.POST.get("pasajeros", "").strip(),
            odometro_salida=odometro,
            descripcion_carga=request.POST.get("descripcion_carga", "").strip(),
            notas=request.POST.get("notas", "").strip(),
        )
        _crear_fotos_registro(registro, request.FILES)

        vehiculo.estado = Vehiculo.EstadoVehiculo.EN_RUTA
        vehiculo.odometro = odometro
        vehiculo.save()

        if reserva_id:
            SolicitudVehiculo.objects.filter(
                pk=reserva_id, solicitante=request.user, estado=SolicitudVehiculo.EstadoSolicitud.APROBADA
            ).update(estado=SolicitudVehiculo.EstadoSolicitud.COMPLETADA)

        messages.success(request, f"Salida registrada para {vehiculo.placa}.")
        return redirect("vehiculos:registrar_salida" if not es_staff else "vehiculos:gestion_flota")

    vehiculos = Vehiculo.objects.filter(estado=Vehiculo.EstadoVehiculo.DISPONIBLE).order_by("placa")
    conductores = User.objects.filter(is_active=True).order_by("first_name", "username") if es_staff else None

    return render(request, "vehiculos/registrar_salida.html", {
        "vehiculos": vehiculos,
        "conductores": conductores,
        "es_staff": es_staff,
        "salida_abierta": salida_abierta,
        "reserva_activa": reserva_activa,
    })


@login_required
def registrar_entrada_view(request):
    """
    GET  -> formulario con los vehiculos EN_RUTA (si el usuario no es
            staff, solo los que el mismo saco).
    POST -> crea el RegistroViaje tipo ENTRADA, calcula km_recorridos,
            regresa el vehiculo a DISPONIBLE y actualiza su odometro.
    """
    es_staff = _es_admin_o_supervisor(request.user)

    vehiculos_qs = Vehiculo.objects.filter(estado=Vehiculo.EstadoVehiculo.EN_RUTA)
    if not es_staff:
        # Solo los vehiculos cuya ultima salida abierta sea de este usuario.
        placas_propias = [
            r.vehiculo_id for r in RegistroViaje.objects.filter(
                tipo=RegistroViaje.TipoRegistro.SALIDA, conductor=request.user
            ).order_by("vehiculo_id", "-fecha_hora").distinct("vehiculo_id")
        ]
        vehiculos_qs = vehiculos_qs.filter(pk__in=placas_propias)

    vehiculos = vehiculos_qs.order_by("placa")

    if request.method == "POST":
        vehiculo = get_object_or_404(Vehiculo, pk=request.POST.get("vehiculo_id"))

        ultima_salida = (
            RegistroViaje.objects
            .filter(vehiculo=vehiculo, tipo=RegistroViaje.TipoRegistro.SALIDA)
            .order_by("-fecha_hora")
            .first()
        )
        if not ultima_salida:
            messages.error(request, "No se encontró un registro de salida abierto para este vehículo.")
            return redirect("vehiculos:registrar_entrada")

        odometro_entrada = int(request.POST.get("odometro") or 0)

        registro = RegistroViaje.objects.create(
            vehiculo=vehiculo,
            conductor=ultima_salida.conductor,
            registrado_por=request.user,
            tipo=RegistroViaje.TipoRegistro.ENTRADA,
            odometro_salida=ultima_salida.odometro_salida,
            odometro_entrada=odometro_entrada,
            notas=request.POST.get("notas", "").strip(),
        )
        _crear_fotos_registro(registro, request.FILES)

        vehiculo.estado = Vehiculo.EstadoVehiculo.DISPONIBLE
        vehiculo.odometro = odometro_entrada
        vehiculo.save()

        messages.success(
            request,
            f"Entrada registrada para {vehiculo.placa}. Km recorridos: {registro.km_recorridos}.",
        )
        return redirect("vehiculos:registrar_salida" if not es_staff else "vehiculos:gestion_flota")

    return render(request, "vehiculos/registrar_entrada.html", {
        "vehiculos": vehiculos,
        "es_staff": es_staff,
    })


@login_required
def historial_registros_view(request):
    """Historial paginado de registros (salida/entrada), filtrado por conductor si no es staff."""
    es_staff = _es_admin_o_supervisor(request.user)

    registros = RegistroViaje.objects.select_related("vehiculo", "conductor").order_by("-fecha_hora")
    if not es_staff:
        registros = registros.filter(conductor=request.user)

    paginador = Paginator(registros, 20)
    pagina = request.GET.get("pagina", 1)
    registros_pagina = paginador.get_page(pagina)

    return render(request, "vehiculos/historial.html", {
        "registros": registros_pagina,
        "es_staff": es_staff,
    })


@login_required
def eliminar_registro_view(request, pk):
    """Borra un registro y sus fotos asociadas (el FileField se limpia solo via CASCADE)."""
    if request.method != "POST":
        return redirect("vehiculos:historial_registros")

    if not _es_admin_o_supervisor(request.user):
        messages.error(request, "No tienes permiso para eliminar registros.")
        return redirect("vehiculos:historial_registros")

    registro = get_object_or_404(RegistroViaje, pk=pk)
    registro.delete()
    messages.success(request, "Registro eliminado.")
    return redirect("vehiculos:historial_registros")


# ======================================================================
# SOLICITUDES / RESERVAS DE VEHICULO
# ======================================================================

@login_required
def solicitar_vehiculo_view(request):
    """Cualquier usuario puede pedir un vehiculo para una fecha futura."""
    if request.method == "POST":
        fecha_uso = request.POST.get("fecha_uso")
        motivo = request.POST.get("motivo", "").strip()
        destino = request.POST.get("destino", "").strip()
        vehiculo_id = request.POST.get("vehiculo_solicitado")

        if not (fecha_uso and motivo and destino):
            messages.error(request, "Fecha, motivo y destino son obligatorios.")
            return redirect("vehiculos:solicitar_vehiculo")

        SolicitudVehiculo.objects.create(
            solicitante=request.user,
            vehiculo_solicitado_id=vehiculo_id or None,
            fecha_uso=fecha_uso,
            motivo=motivo,
            destino=destino,
        )
        messages.success(request, "Solicitud enviada. Un coordinador debe aprobarla.")
        return redirect("vehiculos:mis_solicitudes")

    vehiculos = Vehiculo.objects.exclude(estado=Vehiculo.EstadoVehiculo.BAJA).order_by("placa")
    return render(request, "vehiculos/solicitar_vehiculo.html", {"vehiculos": vehiculos})


@login_required
def mis_solicitudes_view(request):
    """Cada usuario ve el estado de sus propias solicitudes."""
    solicitudes = (
        SolicitudVehiculo.objects
        .filter(solicitante=request.user)
        .select_related("vehiculo_solicitado", "vehiculo_asignado")
        .order_by("-fecha_uso")
    )
    return render(request, "vehiculos/mis_solicitudes.html", {"solicitudes": solicitudes})


@login_required
def cancelar_solicitud_view(request, pk):
    """El propio solicitante puede cancelar mientras siga PENDIENTE."""
    if request.method != "POST":
        return redirect("vehiculos:mis_solicitudes")

    solicitud = get_object_or_404(SolicitudVehiculo, pk=pk, solicitante=request.user)
    if solicitud.estado != SolicitudVehiculo.EstadoSolicitud.PENDIENTE:
        messages.error(request, "Solo puedes cancelar solicitudes que sigan pendientes.")
        return redirect("vehiculos:mis_solicitudes")

    solicitud.estado = SolicitudVehiculo.EstadoSolicitud.CANCELADA
    solicitud.save()
    messages.success(request, "Solicitud cancelada.")
    return redirect("vehiculos:mis_solicitudes")


@login_required
def aprobar_solicitudes_view(request):
    """
    Bandeja de aprobacion, solo para staff/supervisor. Aprobar requiere
    asignar un vehiculo especifico (puede ser el solicitado u otro
    disponible).
    """
    if not _es_admin_o_supervisor(request.user):
        messages.error(request, "No tienes permiso para aprobar solicitudes.")
        return redirect("vehiculos:gestion_flota")

    if request.method == "POST":
        solicitud = get_object_or_404(SolicitudVehiculo, pk=request.POST.get("solicitud_id"))
        accion = request.POST.get("accion")

        if accion == "aprobar":
            vehiculo_id = request.POST.get("vehiculo_asignado")
            if not vehiculo_id:
                messages.error(request, "Debes asignar un vehículo para aprobar la solicitud.")
                return redirect("vehiculos:aprobar_solicitudes")
            solicitud.vehiculo_asignado_id = vehiculo_id
            solicitud.estado = SolicitudVehiculo.EstadoSolicitud.APROBADA
            solicitud.save()
            messages.success(request, f"Solicitud de {solicitud.solicitante} aprobada.")

        elif accion == "rechazar":
            solicitud.estado = SolicitudVehiculo.EstadoSolicitud.RECHAZADA
            solicitud.save()
            messages.success(request, f"Solicitud de {solicitud.solicitante} rechazada.")

        return redirect("vehiculos:aprobar_solicitudes")

    pendientes = (
        SolicitudVehiculo.objects
        .filter(estado=SolicitudVehiculo.EstadoSolicitud.PENDIENTE)
        .select_related("solicitante", "vehiculo_solicitado")
        .order_by("fecha_uso")
    )
    vehiculos_disponibles = Vehiculo.objects.filter(estado=Vehiculo.EstadoVehiculo.DISPONIBLE).order_by("placa")

    return render(request, "vehiculos/aprobar_solicitudes.html", {
        "pendientes": pendientes,
        "vehiculos_disponibles": vehiculos_disponibles,
    })


# ======================================================================
# INCIDENCIAS
# ======================================================================

@login_required
def reportar_incidencia_view(request):
    """
    Cualquier usuario puede reportar una incidencia sobre un vehiculo.
    Si la gravedad es GRAVE, el vehiculo pasa automaticamente a estado
    TALLER (evita que alguien se lo lleve con un problema serio sin
    darse cuenta). Si no quieres este comportamiento, borra el bloque
    marcado abajo.
    """
    if request.method == "POST":
        vehiculo = get_object_or_404(Vehiculo, pk=request.POST.get("vehiculo_id"))
        gravedad = request.POST.get("gravedad", Incidencia.Gravedad.LEVE)
        descripcion = request.POST.get("descripcion", "").strip()

        if not descripcion:
            messages.error(request, "Describe la incidencia antes de enviarla.")
            return redirect("vehiculos:reportar_incidencia")

        Incidencia.objects.create(
            vehiculo=vehiculo,
            reportado_por=request.user,
            gravedad=gravedad,
            descripcion=descripcion,
        )

        # --- Cambia el estado del vehiculo si la incidencia es grave ---
        if gravedad == Incidencia.Gravedad.GRAVE:
            vehiculo.estado = Vehiculo.EstadoVehiculo.TALLER
            vehiculo.save()
            messages.warning(request, f"Incidencia grave registrada. {vehiculo.placa} se marcó automáticamente 'En Taller'.")
        else:
            messages.success(request, "Incidencia registrada correctamente.")
        # --- fin del bloque opcional ---

        return redirect("vehiculos:lista_incidencias")

    vehiculos = Vehiculo.objects.exclude(estado=Vehiculo.EstadoVehiculo.BAJA).order_by("placa")
    return render(request, "vehiculos/reportar_incidencia.html", {
        "vehiculos": vehiculos,
        "gravedades": Incidencia.Gravedad.choices,
    })


@login_required
def lista_incidencias_view(request):
    """Listado de incidencias con filtro por resuelta/gravedad."""
    incidencias = Incidencia.objects.select_related("vehiculo", "reportado_por").order_by("resuelta", "-fecha")

    filtro_resuelta = request.GET.get("resuelta")
    if filtro_resuelta == "no":
        incidencias = incidencias.filter(resuelta=False)
    elif filtro_resuelta == "si":
        incidencias = incidencias.filter(resuelta=True)

    filtro_gravedad = request.GET.get("gravedad")
    if filtro_gravedad:
        incidencias = incidencias.filter(gravedad=filtro_gravedad)

    return render(request, "vehiculos/lista_incidencias.html", {
        "incidencias": incidencias,
        "gravedades": Incidencia.Gravedad.choices,
        "es_staff": _es_admin_o_supervisor(request.user),
        "filtro_resuelta": filtro_resuelta or "",
        "filtro_gravedad": filtro_gravedad or "",
    })


@login_required
def resolver_incidencia_view(request, pk):
    """Solo staff puede marcar una incidencia como resuelta."""
    if request.method != "POST":
        return redirect("vehiculos:lista_incidencias")

    if not _es_admin_o_supervisor(request.user):
        messages.error(request, "No tienes permiso para resolver incidencias.")
        return redirect("vehiculos:lista_incidencias")

    incidencia = get_object_or_404(Incidencia, pk=pk)
    incidencia.resuelta = True
    incidencia.save()
    messages.success(request, "Incidencia marcada como resuelta.")
    return redirect("vehiculos:lista_incidencias")


# ======================================================================
# DASHBOARD ("Control Vehicular")
# ======================================================================

@login_required
def dashboard_flota_view(request):
    """
    Panel general de la flota: KPIs, grafica de tendencia de 7 dias,
    distribucion por estado, catalogo resumido y actividad reciente.
    """
    import json
    from datetime import timedelta

    hoy = timezone.now().date()

    dias_es = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]
    meses_es = ["", "enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
                "agosto", "septiembre", "octubre", "noviembre", "diciembre"]
    hoy_formateado = f"{dias_es[hoy.weekday()]}, {hoy.day} de {meses_es[hoy.month]} de {hoy.year}"

    # --- KPIs por estado ---
    conteo_por_estado = {
        estado: Vehiculo.objects.filter(estado=estado).count()
        for estado, _ in Vehiculo.EstadoVehiculo.choices
    }

    # --- Salidas / entradas de hoy ---
    salidas_hoy = RegistroViaje.objects.filter(tipo=RegistroViaje.TipoRegistro.SALIDA, fecha_hora__date=hoy).count()
    entradas_hoy = RegistroViaje.objects.filter(tipo=RegistroViaje.TipoRegistro.ENTRADA, fecha_hora__date=hoy).count()

    # --- Tendencia de los ultimos 7 dias (salidas vs entradas por dia) ---
    dias = [hoy - timedelta(days=i) for i in range(6, -1, -1)]
    etiquetas_dias = [d.strftime("%d/%m") for d in dias]
    serie_salidas = [
        RegistroViaje.objects.filter(tipo=RegistroViaje.TipoRegistro.SALIDA, fecha_hora__date=d).count()
        for d in dias
    ]
    serie_entradas = [
        RegistroViaje.objects.filter(tipo=RegistroViaje.TipoRegistro.ENTRADA, fecha_hora__date=d).count()
        for d in dias
    ]

    # --- Catalogo resumido: vehiculos activos + su asignacion actual (si esta EN_RUTA) ---
    vehiculos = Vehiculo.objects.exclude(estado=Vehiculo.EstadoVehiculo.BAJA).order_by("placa")[:10]
    catalogo = []
    for v in vehiculos:
        asignacion = None
        if v.estado == Vehiculo.EstadoVehiculo.EN_RUTA:
            ultima_salida = (
                RegistroViaje.objects.filter(vehiculo=v, tipo=RegistroViaje.TipoRegistro.SALIDA)
                .order_by("-fecha_hora").first()
            )
            if ultima_salida:
                asignacion = {
                    "conductor": ultima_salida.conductor.get_full_name() or ultima_salida.conductor.username,
                    "destino": ultima_salida.destino,
                }
        catalogo.append({"vehiculo": v, "asignacion": asignacion})

    # --- Actividad reciente ---
    actividad_reciente = (
        RegistroViaje.objects.select_related("vehiculo", "conductor")
        .order_by("-fecha_hora")[:8]
    )

    return render(request, "vehiculos/dashboard.html", {
        "conteo_por_estado": conteo_por_estado,
        "salidas_hoy": salidas_hoy,
        "entradas_hoy": entradas_hoy,
        "etiquetas_dias_json": json.dumps(etiquetas_dias),
        "serie_salidas_json": json.dumps(serie_salidas),
        "serie_entradas_json": json.dumps(serie_entradas),
        "catalogo": catalogo,
        "actividad_reciente": actividad_reciente,
        "hoy": hoy,
        "hoy_formateado": hoy_formateado,
    })


# ======================================================================
# CALENDARIO (agenda construida a partir de RegistroViaje / SolicitudVehiculo)
# Restaurado: estas vistas se habian perdido en una reescritura anterior
# del archivo (los templates seguian ahi, pero las vistas y las rutas no).
# ======================================================================

@login_required
def calendario_view(request):
    """
    Vista de calendario mensual. No usa un modelo propio: junta en un
    mismo mes las reservas aprobadas (SolicitudVehiculo) y los registros
    de entrada/salida (RegistroViaje) ya existentes, agrupados por dia.
    """
    hoy = timezone.localdate()

    try:
        anio = int(request.GET.get("anio", hoy.year))
        mes = int(request.GET.get("mes", hoy.month))
        date(anio, mes, 1)  # valida que el par anio/mes sea real
    except (TypeError, ValueError):
        anio, mes = hoy.year, hoy.month

    # Semanas del mes, cada una con 7 fechas (incluye dias de meses
    # vecinos para completar la primera/ultima semana). Empieza en domingo.
    cal = calendar_module.Calendar(firstweekday=6)
    semanas = cal.monthdatescalendar(anio, mes)

    reservas_por_dia = {}
    for reserva in (
        SolicitudVehiculo.objects
        .filter(estado=SolicitudVehiculo.EstadoSolicitud.APROBADA, fecha_uso__year=anio, fecha_uso__month=mes)
        .select_related("solicitante", "vehiculo_asignado", "vehiculo_solicitado")
    ):
        reservas_por_dia.setdefault(reserva.fecha_uso, []).append(reserva)

    registros_por_dia = {}
    for registro in (
        RegistroViaje.objects
        .filter(fecha_hora__year=anio, fecha_hora__month=mes)
        .select_related("vehiculo", "conductor")
    ):
        dia = timezone.localtime(registro.fecha_hora).date()
        registros_por_dia.setdefault(dia, []).append(registro)

    dias_calendario = []
    for semana in semanas:
        fila = []
        for dia in semana:
            fila.append({
                "fecha": dia,
                "es_mes_actual": dia.month == mes,
                "es_hoy": dia == hoy,
                "reservas": reservas_por_dia.get(dia, []),
                "registros": registros_por_dia.get(dia, []),
            })
        dias_calendario.append(fila)

    # Dia seleccionado (para el detalle debajo del calendario).
    dia_seleccionado = None
    dia_param = request.GET.get("dia")
    if dia_param:
        try:
            dia_seleccionado = date.fromisoformat(dia_param)
        except ValueError:
            dia_seleccionado = None

    detalle_reservas = reservas_por_dia.get(dia_seleccionado, []) if dia_seleccionado else []
    detalle_registros = registros_por_dia.get(dia_seleccionado, []) if dia_seleccionado else []

    # Mes anterior / siguiente (con manejo de cambio de anio).
    primer_dia_mes = date(anio, mes, 1)
    mes_anterior = primer_dia_mes - timedelta(days=1)
    mes_siguiente = (primer_dia_mes + timedelta(days=32)).replace(day=1)

    return render(request, "vehiculos/calendario.html", {
        "dias_calendario": dias_calendario,
        "dias_semana": ["Dom", "Lun", "Mar", "Mié", "Jue", "Vie", "Sáb"],
        "anio": anio,
        "mes": mes,
        "nombre_mes": calendar_module.month_name[mes].capitalize(),
        "mes_anterior": mes_anterior,
        "mes_siguiente": mes_siguiente,
        "dia_seleccionado": dia_seleccionado,
        "detalle_reservas": detalle_reservas,
        "detalle_registros": detalle_registros,
    })


# ======================================================================
# DOCUMENTOS (DocumentoVehiculo: tarjeta de circulacion, seguro, etc.)
# ======================================================================

def _estado_vencimiento(fecha_vencimiento, hoy):
    """Clasifica un documento segun su fecha de vencimiento (o falta de ella)."""
    if not fecha_vencimiento:
        return "sin_vencimiento"
    if fecha_vencimiento < hoy:
        return "vencido"
    if fecha_vencimiento <= hoy + timedelta(days=30):
        return "por_vencer"
    return "vigente"


@login_required
def lista_documentos_view(request):
    """
    Listado de documentos de toda la flota, con filtro por vehiculo y
    por estado de vencimiento (?vehiculo=<id>&estado=vencido|por_vencer|vigente|sin_vencimiento).
    """
    hoy = timezone.localdate()

    documentos = DocumentoVehiculo.objects.select_related("vehiculo").order_by("-subido_en")

    filtro_vehiculo = request.GET.get("vehiculo", "")
    if filtro_vehiculo:
        documentos = documentos.filter(vehiculo_id=filtro_vehiculo)

    # El estado de vencimiento no vive en la BD (se deriva de hoy), asi
    # que se calcula en Python y se filtra despues.
    documentos_con_estado = [
        (documento, _estado_vencimiento(documento.fecha_vencimiento, hoy))
        for documento in documentos
    ]

    filtro_estado = request.GET.get("estado", "")
    if filtro_estado:
        documentos_con_estado = [
            (documento, estado) for documento, estado in documentos_con_estado if estado == filtro_estado
        ]

    return render(request, "vehiculos/lista_documentos.html", {
        "documentos_con_estado": documentos_con_estado,
        "vehiculos": Vehiculo.objects.exclude(estado=Vehiculo.EstadoVehiculo.BAJA).order_by("placa"),
        "tipos_documento": DocumentoVehiculo.TipoDocumento.choices,
        "filtro_vehiculo": filtro_vehiculo,
        "filtro_estado": filtro_estado,
    })


@login_required
def subir_documento_view(request):
    """Sube un documento nuevo para un vehiculo (tarjeta, seguro, verificacion, etc.)."""
    if request.method == "POST":
        vehiculo_id = request.POST.get("vehiculo")
        tipo_documento = request.POST.get("tipo_documento")
        archivo = request.FILES.get("archivo")
        fecha_vencimiento = request.POST.get("fecha_vencimiento") or None

        vehiculo = get_object_or_404(Vehiculo, pk=vehiculo_id)

        if not archivo:
            messages.error(request, "Debes adjuntar un archivo.")
            return redirect("vehiculos:subir_documento")

        if tipo_documento not in DocumentoVehiculo.TipoDocumento.values:
            messages.error(request, "Selecciona un tipo de documento válido.")
            return redirect("vehiculos:subir_documento")

        DocumentoVehiculo.objects.create(
            vehiculo=vehiculo,
            tipo_documento=tipo_documento,
            archivo=archivo,
            fecha_vencimiento=fecha_vencimiento,
        )
        messages.success(request, f"Documento subido para {vehiculo.placa}.")
        return redirect("vehiculos:lista_documentos")

    vehiculos = Vehiculo.objects.exclude(estado=Vehiculo.EstadoVehiculo.BAJA).order_by("placa")
    return render(request, "vehiculos/subir_documento.html", {
        "vehiculos": vehiculos,
        "tipos_documento": DocumentoVehiculo.TipoDocumento.choices,
    })


@login_required
def eliminar_documento_view(request, pk):
    """Borra un documento y su archivo asociado. Solo staff/supervisor."""
    if request.method != "POST":
        return redirect("vehiculos:lista_documentos")

    if not _es_admin_o_supervisor(request.user):
        messages.error(request, "No tienes permiso para eliminar documentos.")
        return redirect("vehiculos:lista_documentos")

    documento = get_object_or_404(DocumentoVehiculo, pk=pk)
    placa = documento.vehiculo.placa
    if documento.archivo:
        documento.archivo.delete(save=False)
    documento.delete()

    messages.success(request, f"Documento de {placa} eliminado.")
    return redirect("vehiculos:lista_documentos")
