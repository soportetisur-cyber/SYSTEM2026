"""
Vistas del modulo de Mantenimientos.
"""
import csv 
from django.db import models
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect

from django.utils import timezone

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db import transaction
from django.shortcuts import redirect, render
from django.db.models import Sum

from inventario.models import EquipoMedico
from catalogos.models import UnidadMedica
from .models import ReporteFalla, OrdenServicio, RefaccionUtilizada, PreventivoProgramado

from django.contrib.auth.models import User, Group  
from django.template.loader import render_to_string
from xhtml2pdf import pisa


def _link_callback_pdf(uri, rel):
    """
    Restringe que xhtml2pdf solo pueda embeber imagenes via data-URI
    (ej. firmas capturadas en base64 desde el pad de firma JS).
    Sin esto, un valor malicioso guardado en firma_ingeniero/
    firma_responsable_medico (ej. una URL interna o file://) haria que
    el SERVIDOR la resuelva al generar el PDF (riesgo de SSRF / lectura
    de archivos locales). Ver auditoria de seguridad, hallazgo H4.
    """
    if not uri.startswith("data:"):
        raise ValueError(
            f"Recurso no permitido en el PDF (solo se aceptan imagenes embebidas en base64): {uri[:60]}"
        )
    return uri


@login_required
def descargar_os_pdf(request, os_id):
    os = get_object_or_404(OrdenServicio, id=os_id)
    reporte = os.reporte
    refacciones = os.refacciones.all() if hasattr(os, 'refacciones') else []

    html_string = render_to_string('mantenimientos/pdf_os.html', {
        'os': os,
        'reporte': reporte,
        'refacciones': refacciones,
    })

    response = HttpResponse(content_type='application/pdf')
    response['Content-Disposition'] = f'inline; filename="Orden_{os.codigo_os}.pdf"'

    # Generar el PDF usando xhtml2pdf (pisa). link_callback restringido:
    # ver _link_callback_pdf arriba (hallazgo H4 de la auditoria).
    try:
        pisa_status = pisa.CreatePDF(html_string, dest=response, link_callback=_link_callback_pdf)
    except ValueError:
        return HttpResponse('La orden de servicio contiene un recurso no válido y no se pudo generar el PDF.', status=400)

    if pisa_status.err:
        return HttpResponse('Hubo un error al generar el PDF', status=500)
        
    return response



@login_required
def asignar_ingeniero_view(request, pk):
    """
    Permite al Coordinador (Brito) asignar el equipo de ingenieros a una falla.
    """
    falla = get_object_or_404(ReporteFalla, pk=pk)
    
    if request.method == "POST":
        principal_id = request.POST.get("ingeniero_principal")
        apoyo_id = request.POST.get("ingeniero_apoyo")
        
        # Asignar objetos de usuario si se seleccionaron
        falla.ingeniero_principal = User.objects.get(id=principal_id) if principal_id else None
        falla.ingeniero_apoyo = User.objects.get(id=apoyo_id) if apoyo_id else None
        
        # Cambiamos el estatus a En Proceso / En atención
        falla.estatus = 'EN_PROCESO'
        falla.save()
        
        messages.success(request, f"Equipo asignado correctamente a la falla F-2026-{falla.id:03d}.")
        return redirect("mantenimientos:lista_fallas")
        
    # Obtenemos todos los usuarios para los selectores (puedes filtrarlos por grupo si tienes un grupo 'Ingenieros')
    ingenieros = User.objects.all()
    
    return render(request, "mantenimientos/asignar_equipo.html", {
        "falla": falla,
        "ingenieros": ingenieros
    })



@login_required
def ejecutar_servicio_view(request, pk):
    """
    Procesa el cierre flexible de la orden de servicio por parte del ingeniero.
    """
    reporte = get_object_or_404(ReporteFalla, pk=pk)
    es_solo_lectura = reporte.estatus in ['VALIDACION', 'RESUELTA', 'FINALIZADA']

    if request.method == "POST":
        # Si el reporte ya esta en un estado final, no se permite volver a
        # guardar (evita que alguien reenvie el formulario a mano via POST).
        if es_solo_lectura:
            messages.error(request, "Este servicio ya esta cerrado y no admite mas cambios.")
            return redirect("mantenimientos:ejecutar_servicio", pk=reporte.pk)

        escenario = request.POST.get("escenario")
        estado_situacional = request.POST.get("estado_situacional")

        # Las firmas deben venir como imagen embebida en base64 desde el
        # pad de firma (data:image/png;base64,...). Cualquier otro valor
        # se descarta aqui: si se guardara tal cual, mas adelante
        # descargar_os_pdf lo interpola en un <img src> que xhtml2pdf
        # resuelve del lado del servidor -> riesgo de SSRF / lectura de
        # archivos locales si fuera una URL o un path (hallazgo H4).
        firma_ingeniero_data = request.POST.get("firma_ingeniero_data") or ""
        firma_responsable_data = request.POST.get("firma_responsable_data") or ""
        if firma_ingeniero_data and not firma_ingeniero_data.startswith("data:image/"):
            firma_ingeniero_data = ""
        if firma_responsable_data and not firma_responsable_data.startswith("data:image/"):
            firma_responsable_data = ""

        # 1. Crear o actualizar el registro base de la Orden de Servicio
        os_obj, created = OrdenServicio.objects.update_or_create(
            reporte=reporte,
            defaults={
                'codigo_os': f"OS-2026-{reporte.id:03d}",
                'escenario': escenario,  # <-- antes faltaba, por eso nunca se veia marcado
                'hora_inicio': request.POST.get("hora_inicio"),
                'hora_cierre': request.POST.get("hora_cierre"),
                'diagnostico_tecnico': request.POST.get("diagnostico_tecnico"),
                'clasificacion': request.POST.get("clasificacion"),
                'estado_situacional': estado_situacional,
                'satisfaccion': request.POST.get("satisfaccion", 5),
                'firma_ingeniero': firma_ingeniero_data,
                'nombre_responsable_medico': request.POST.get("nombre_responsable"),
                'cargo_responsable_medico': request.POST.get("cargo_responsable"),
                'firma_responsable_medico': firma_responsable_data,
            }
        )

        # Si se esta actualizando una OS existente, limpiamos las refacciones
        # viejas antes de meter las nuevas de este envio.
        if not created:
            os_obj.refacciones.all().delete()

        # 2. Guardar las refacciones dinamicas de la tabla
        cantidades = request.POST.getlist("cantidades[]")
        unidades = request.POST.getlist("unidades[]")
        descripciones = request.POST.getlist("descripciones[]")
        num_partes = request.POST.getlist("num_partes[]")

        for c, u, d, p in zip(cantidades, unidades, descripciones, num_partes):
            if d.strip():
                RefaccionUtilizada.objects.create(
                    orden_servicio=os_obj,
                    cantidad=c,
                    unidad_medica=u,
                    descripcion=d,
                    num_parte=p,
                )

        # 3. Mapeo de Estatus del Reporte segun el escenario elegido
        if escenario in ["SOLUCIONADO", "COMPRA_SITIO"]:
            reporte.estatus = "VALIDACION"
        elif escenario == "REQUIERE_REQUI":
            reporte.estatus = "EN_PROCESO"
        elif escenario == "REPROGRAMADO":
            reporte.estatus = "REPORTADA"

        reporte.save()
        messages.success(request, f"Servicio {os_obj.codigo_os} guardado correctamente.")

        # Patron Post/Redirect/Get: redirige de vuelta a la misma vista (GET)
        # en vez de renderizar directamente, para que un refresh del
        # navegador no reenvie el formulario por accidente.
        return redirect("mantenimientos:ejecutar_servicio", pk=reporte.pk)

    # --- GET: formulario editable, o vista de solo lectura si ya cerro ---
    if es_solo_lectura:
        return render(request, "mantenimientos/detalle_solo_lectura.html", {
            "reporte": reporte,
            "es_solo_lectura": es_solo_lectura,
            "os": OrdenServicio.objects.filter(reporte=reporte).first(),
        })

    return render(request, "mantenimientos/ejecutar_servicio.html", {
        "reporte": reporte,
        "es_solo_lectura": es_solo_lectura,
        "os": OrdenServicio.objects.filter(reporte=reporte).first(),
    })

@login_required
def lista_fallas_view(request):
    """
    Listado dinámico de fallas con soporte de filtros backend y cálculo de KPIs.
    """
    reportes = ReporteFalla.objects.select_related("equipo").all()

    # --- LÓGICA DE FILTROS ---
    q = request.GET.get('q', '').strip()
    proyecto = request.GET.get('proyecto', '')
    urgencia = request.GET.get('urgencia', '')

    if q:
        reportes = reportes.filter(
            models.Q(num_falla__icontains=q) | 
            models.Q(equipo__equipo__icontains=q) | 
            models.Q(num_serie__icontains=q)
        )
    if proyecto:
        reportes = reportes.filter(proyecto=proyecto)
    if urgencia:
        reportes = reportes.filter(urgencia=urgencia)

    # --- INDICADORES KPI ---
    total_fallas = ReporteFalla.objects.count()
    # Tu modelo maneja la Urgencia como estado natural temporal. Mapeamos contadores rápidos:
    reportadas = ReporteFalla.objects.filter(urgencia=ReporteFalla.Urgencia.ALTA).count()
    en_proceso = ReporteFalla.objects.filter(urgencia=ReporteFalla.Urgencia.MEDIA).count()
    resueltas = ReporteFalla.objects.filter(urgencia=ReporteFalla.Urgencia.BAJA).count()

    context = {
        "reportes": reportes,
        "total_fallas": total_fallas,
        "reportadas": reportadas,
        "en_proceso": en_proceso,
        "resueltas": resueltas,
        "proyectos": ReporteFalla.Proyecto.choices,
        "urgencias": ReporteFalla.Urgencia.choices,
        "query_q": q,
        "query_proyecto": proyecto,
        "query_urgencia": urgencia,
    }
    return render(request, "mantenimientos/lista_fallas.html", context)

@login_required
def detalle_falla_view(request, pk):
    reporte = get_object_or_404(ReporteFalla, pk=pk)
    
    context = {
        "reporte": reporte,
        "edicion": True,
        "equipos": EquipoMedico.objects.filter(estatus=EquipoMedico.EstatusEquipo.ACTIVO),
        "proyectos": ReporteFalla.Proyecto.choices,
        "tipos_falla": ReporteFalla.TipoFalla.choices,
        "urgencias": ReporteFalla.Urgencia.choices,
        "unidades_medicas": UnidadMedica.objects.filter(activa=True).order_by("nombre"),
    }
    return render(request, "mantenimientos/nueva_falla.html", context)

@login_required
def eliminar_falla_view(request, pk):
    """ Borrado seguro vía POST """
    if request.method == "POST":
        reporte = get_object_or_404(ReporteFalla, pk=pk)
        folio = reporte.num_falla
        reporte.delete()
        messages.success(request, f"El reporte {folio} ha sido eliminado correctamente.")
    return redirect("mantenimientos:lista_fallas")

@login_required
def exportar_fallas_csv(request):
    """ Genera y descarga un reporte CSV compatible con Excel """
    response = HttpResponse(content_type='text/csv; charset=utf-8')
    response['Content-Disposition'] = 'attachment; filename="reporte_fallas.csv"'
    
    writer = csv.writer(response)
    writer.writerow(['Folio', 'Proyecto', 'Fecha', 'Unidad Médica', 'Equipo', 'Número de Serie', 'Urgencia'])
    
    for r in ReporteFalla.objects.all():
        writer.writerow([r.num_falla, r.get_proyecto_display(), r.fecha, r.unidad_medica, r.equipo, r.num_serie, r.get_urgencia_display()])
        
    return response

@login_required
def nueva_falla_view(request):
    """
    GET  -> Renderiza el formulario "Nuevo registro" de fallas.
    POST -> Valida y guarda un ReporteFalla nuevo. El numero de serie
            NUNCA se toma de lo que llegue del formulario: siempre se
            jala directo del EquipoMedico seleccionado en el servidor,
            para que no se pueda falsificar desde el navegador.
    """

    if request.method == "POST":
        return _procesar_nueva_falla(request)

    context = {
        "proyectos": ReporteFalla.Proyecto.choices,
        "tipos_falla": ReporteFalla.TipoFalla.choices,
        "urgencias": ReporteFalla.Urgencia.choices,
        "equipos": EquipoMedico.objects.filter(estatus=EquipoMedico.EstatusEquipo.ACTIVO),
        "unidades_medicas": UnidadMedica.objects.filter(activa=True).order_by("nombre"),
    }
    return render(request, "mantenimientos/nueva_falla.html", context)


def _procesar_nueva_falla(request):
    datos = request.POST

    campos_requeridos = [
        "proyecto",
        "fecha",
        "unidad_medica",
        "equipo",
        "tipo_falla",
        "urgencia",
        "problema_reportado",
    ]
    faltantes = [campo for campo in campos_requeridos if not datos.get(campo)]

    if faltantes:
        messages.error(
            request,
            f"Faltan campos obligatorios: {', '.join(faltantes)}.",
        )
        return _reintentar_formulario(request)

    try:
        equipo = EquipoMedico.objects.get(pk=datos.get("equipo"))
    except (EquipoMedico.DoesNotExist, ValueError, TypeError):
        messages.error(request, "El equipo seleccionado no es valido o ya no existe en inventario.")
        return _reintentar_formulario(request)

    try:
        unidad_medica = UnidadMedica.objects.get(pk=datos.get("unidad_medica"))
    except (UnidadMedica.DoesNotExist, ValueError, TypeError):
        messages.error(request, "La unidad medica seleccionada no es valida.")
        return _reintentar_formulario(request)

    reporte = ReporteFalla(
        proyecto=datos.get("proyecto"),
        fecha=datos.get("fecha"),
        unidad_medica=unidad_medica,
        equipo=equipo,
        tipo_falla=datos.get("tipo_falla"),
        urgencia=datos.get("urgencia"),
        problema_reportado=datos.get("problema_reportado"),
    )

    reporte._history_user = request.user

    try:
        reporte.full_clean()
    except ValidationError as error:
        for campo, errores in error.message_dict.items():
            for mensaje in errores:
                messages.error(request, f"{campo}: {mensaje}")
        return _reintentar_formulario(request)

    with transaction.atomic():
        reporte.save()

    messages.success(
        request,
        f"Falla registrada correctamente con folio {reporte.num_falla}.",
    )
    return redirect("mantenimientos:lista_fallas")


def _reintentar_formulario(request):
    context = {
        "proyectos": ReporteFalla.Proyecto.choices,
        "tipos_falla": ReporteFalla.TipoFalla.choices,
        "urgencias": ReporteFalla.Urgencia.choices,
        "equipos": EquipoMedico.objects.filter(estatus=EquipoMedico.EstatusEquipo.ACTIVO),
        "unidades_medicas": UnidadMedica.objects.filter(activa=True).order_by("nombre"),
    }
    return render(request, "mantenimientos/nueva_falla.html", context, status=400)




@login_required
def panel_ingeniero_view(request):
    """
    Muestra al ingeniero logueado únicamente las fallas que tiene asignadas.
    """
    # Filtramos los reportes donde el usuario actual sea el principal o de apoyo
    # y que sigan en estado activo (no finalizadas)
    fallas_asignadas = ReporteFalla.objects.filter(
        models.Q(ingeniero_principal=request.user) | models.Q(ingeniero_apoyo=request.user)
    ).exclude(estatus='FINALIZADA').select_related('equipo')
    
    return render(request, "mantenimientos/panel_ingeniero.html", {"fallas": fallas_asignadas})

def asignar_equipo(request, pk):
    falla = get_object_or_404(ReporteFalla, pk=pk)
    
    if request.method == 'POST':
        ingeniero_id = request.POST.get('ingeniero')
        falla.ingeniero_principal_id = ingeniero_id
        falla.estatus = 'ASIGNADA' # O el estado que prefieras
        falla.save()
        return redirect('mantenimientos:seguimiento_kamba')
        
    # Filtrar usuarios que tengan permiso de ser ingenieros
    ingenieros = User.objects.all() 
    return render(request, 'mantenimientos/asignar_falla.html', {'falla': falla, 'ingenieros': ingenieros})


@login_required
def seguimiento_kanban(request):
    reportes_todos = ReporteFalla.objects.all()
    
    # Columnas basadas en el estado real
    context = {
        'col_reportadas': reportes_todos.filter(estatus='REPORTADA'),
        'col_diagnostico': reportes_todos.filter(estatus='DIAGNOSTICO'),
        'col_proceso': reportes_todos.filter(estatus='EN_PROCESO'),
        'col_validacion': reportes_todos.filter(estatus='VALIDACION'), # Nueva columna
        'col_resueltas': reportes_todos.filter(estatus='RESUELTA'),
        
        'total_fallas': reportes_todos.count(),
        'total_resueltas': reportes_todos.filter(estatus='RESUELTA').count(),
        'gasto_total': RefaccionUtilizada.objects.filter(orden_servicio__reporte__estatus='RESUELTA').aggregate(Sum('cantidad'))['cantidad__sum'] or 0,
        'equipos_afectados': reportes_todos.values('equipo').distinct().count(),
    }
    
    # Cálculo del porcentaje
    total = context['total_fallas']
    context['porcentaje_resueltas'] = round((context['total_resueltas'] / total * 100) if total > 0 else 0, 1)
    
    return render(request, 'mantenimientos/seguimiento_kanban.html', context)

@login_required
def aprobar_falla_vobo(request, pk):
    """Sara da el VoBo y cambia a RESUELTA"""
    falla = get_object_or_404(ReporteFalla, pk=pk)
    
    # Solo permitir si el estado es VALIDACION
    if falla.estatus == 'VALIDACION':
        falla.estatus = 'RESUELTA'
        falla.save()
        messages.success(request, f"Falla {falla.num_falla} cerrada con éxito.")
    
    return redirect('mantenimientos:seguimiento_kanban')

@login_required
def preventivos_view(request):
    """
    Dashboard de mantenimiento preventivo: separa vencidos, proximos
    (30 dias) y el resto, para que sea facil ver que se debe programar.
    """
    from datetime import timedelta
    hoy = timezone.now().date()
    limite_proximos = hoy + timedelta(days=30)

    base_qs = PreventivoProgramado.objects.select_related("equipo", "ingeniero_asignado").filter(
        estado=PreventivoProgramado.EstadoPreventivo.PENDIENTE
    )

    vencidos = base_qs.filter(proxima_fecha__lt=hoy).order_by("proxima_fecha")
    proximos = base_qs.filter(proxima_fecha__gte=hoy, proxima_fecha__lte=limite_proximos).order_by("proxima_fecha")
    resto = base_qs.filter(proxima_fecha__gt=limite_proximos).order_by("proxima_fecha")

    return render(request, "mantenimientos/preventivos.html", {
        "vencidos": vencidos,
        "proximos": proximos,
        "resto": resto,
    })


@login_required
def marcar_preventivo_realizado_view(request, pk):
    """Marca un preventivo como realizado y calcula la siguiente fecha segun su frecuencia."""
    if request.method != "POST":
        return redirect("mantenimientos:preventivos")

    from datetime import timedelta
    from dateutil.relativedelta import relativedelta

    preventivo = get_object_or_404(PreventivoProgramado, pk=pk)
    hoy = timezone.now().date()

    dias_por_frecuencia = {
        PreventivoProgramado.Frecuencia.MENSUAL: relativedelta(months=1),
        PreventivoProgramado.Frecuencia.TRIMESTRAL: relativedelta(months=3),
        PreventivoProgramado.Frecuencia.SEMESTRAL: relativedelta(months=6),
        PreventivoProgramado.Frecuencia.ANUAL: relativedelta(years=1),
    }

    preventivo.ultima_fecha = hoy
    preventivo.proxima_fecha = hoy + dias_por_frecuencia.get(preventivo.frecuencia, timedelta(days=180))
    preventivo.estado = PreventivoProgramado.EstadoPreventivo.PENDIENTE  # se re-agenda automaticamente
    preventivo.save()

    messages.success(
        request,
        f"Preventivo de {preventivo.equipo} realizado. Reagendado para {preventivo.proxima_fecha}.",
    )
    return redirect("mantenimientos:preventivos")
