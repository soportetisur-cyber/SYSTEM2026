"""
Vistas a nivel de proyecto (no pertenecen a ninguna app de negocio).
"""
import os

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.http import FileResponse, Http404


@login_required
def servir_media_protegido(request, ruta):
    """
    Sirve archivos de MEDIA_ROOT exigiendo sesion iniciada.

    Antes, MEDIA_URL se servia con django.conf.urls.static.static(),
    que entrega cualquier archivo sin revisar permisos -- cualquiera con
    la URL (documentos de vehiculos, fotos, etc.) los descargaba sin
    login. Ver auditoria de seguridad, hallazgo H3.

    En produccion real (nginx/Apache), lo ideal es que esta vista
    devuelva una cabecera X-Accel-Redirect / X-Sendfile en vez de leer
    el archivo con Python, para que el servidor web lo sirva
    directamente pero Django siga controlando el permiso. Se deja la
    lectura directa aqui porque es la que funciona igual en dev y en
    cualquier hosting sin configuracion adicional.
    """
    path_completo = os.path.abspath(os.path.join(settings.MEDIA_ROOT, ruta))

    # Evita path traversal (ej. ruta = "../../core/settings.py").
    if not path_completo.startswith(os.path.abspath(str(settings.MEDIA_ROOT)) + os.sep):
        raise Http404

    if not os.path.isfile(path_completo):
        raise Http404

    return FileResponse(open(path_completo, "rb"))
