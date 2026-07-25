"""
Middlewares a nivel de proyecto.
"""
from django.shortcuts import redirect
from django.urls import reverse


class ForzarCambioPasswordMiddleware:
    """
    Si el usuario logueado tiene perfil.es_temporal=True, lo manda a
    cambiar su contraseña antes de dejarlo usar cualquier otra parte
    del sistema. Ver auditoria de seguridad, hallazgo H6.
    """

    # Rutas a las que un usuario con contraseña temporal SI puede entrar
    # (la propia pantalla de cambio, y logout -- para no dejarlo atrapado).
    RUTAS_PERMITIDAS = {"usuarios:cambiar_password_obligatorio", "logout"}

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.user.is_authenticated:
            perfil = getattr(request.user, "perfil", None)
            if perfil and perfil.es_temporal:
                rutas_permitidas = {reverse(nombre) for nombre in self.RUTAS_PERMITIDAS}
                if request.path not in rutas_permitidas and not request.path.startswith("/admin/"):
                    return redirect("usuarios:cambiar_password_obligatorio")

        return self.get_response(request)
