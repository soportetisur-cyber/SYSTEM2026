"""
Helpers de control de acceso por rol (RBAC), construidos sobre
PerfilUsuario.rol (usuarios/models.py). Este es el unico lugar del
proyecto donde se debe decidir "que rol puede que cosa" -- si manana
cambian las reglas de negocio, se edita aqui, no en cada vista.
"""

from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied

from .models import PerfilUsuario


# Roles que se consideran "Administrador" para efectos de visibilidad total.
ROLES_ADMIN = {
    PerfilUsuario.Rol.DEVELOPER,
    PerfilUsuario.Rol.ADMINISTRADOR,
    PerfilUsuario.Rol.DIRECCION,
    PerfilUsuario.Rol.DIRECCION_GENERAL,
}

# Cualquier rol que empiece con "COORDINADOR" o "COORDINACION" se trata
# como coordinador para efectos de este modulo.
def _es_rol_coordinador(rol: str) -> bool:
    return rol.startswith("COORDINADOR") or rol.startswith("COORDINACION")


def obtener_rol(user) -> str:
    """Devuelve el rol del usuario, o '' si no tiene perfil todavia."""
    if not user.is_authenticated:
        return ""
    if user.is_superuser:
        return PerfilUsuario.Rol.ADMINISTRADOR
    perfil = getattr(user, "perfil", None)
    return perfil.rol if perfil else ""


def es_administrador(user) -> bool:
    return user.is_superuser or obtener_rol(user) in ROLES_ADMIN


def es_coordinador(user) -> bool:
    return _es_rol_coordinador(obtener_rol(user))


def rol_requerido(*roles_permitidos):
    """
    Decorador para vistas: exige login Y que el rol del usuario este en
    roles_permitidos (o que sea Administrador -- un Administrador
    siempre puede entrar a cualquier vista de cualquier rol).

    Uso:
        @rol_requerido(PerfilUsuario.Rol.COORDINADOR_NORTE, PerfilUsuario.Rol.COORDINADOR_SUR)
        def mi_vista(request): ...
    """
    def decorador(vista_func):
        @login_required
        @wraps(vista_func)
        def envoltura(request, *args, **kwargs):
            if es_administrador(request.user):
                return vista_func(request, *args, **kwargs)
            if obtener_rol(request.user) in roles_permitidos:
                return vista_func(request, *args, **kwargs)
            raise PermissionDenied("No tienes permiso para acceder a esta sección.")
        return envoltura
    return decorador
