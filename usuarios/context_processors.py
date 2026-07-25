"""
Context processor: expone banderas de rol (es_coordinador, es_administrador)
a TODAS las plantillas automaticamente, sin que cada vista tenga que
agregarlas a su contexto. Se registra en TEMPLATES/OPTIONS/context_processors
en settings.py.
"""

from .permisos import es_administrador, es_coordinador


def flags_de_rol(request):
    if not request.user.is_authenticated:
        return {"es_coordinador_flag": False, "es_administrador_flag": False}

    return {
        "es_coordinador_flag": es_coordinador(request.user) and not es_administrador(request.user),
        "es_administrador_flag": es_administrador(request.user),
    }
