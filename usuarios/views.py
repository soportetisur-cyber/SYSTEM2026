"""
Vistas del modulo de Usuarios: listado y administracion de cuentas +
asignacion de roles.
"""

import secrets

from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.contrib.auth.models import User
from django.shortcuts import get_object_or_404, redirect, render

from .models import PerfilUsuario


def _generar_password_temporal() -> str:
    """Genera una contraseña temporal legible (evita caracteres ambiguos)."""
    alfabeto = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnpqrstuvwxyz23456789"
    return "".join(secrets.choice(alfabeto) for _ in range(10))


@login_required
@permission_required("auth.change_user", raise_exception=True)
def lista_usuarios_view(request):
    """
    Listado de usuarios con su perfil (rol, estatus temporal). Se usa
    select_related para no disparar una consulta extra por cada fila.
    """
    usuarios = User.objects.select_related("perfil").order_by("username")

    return render(request, "usuarios/lista_usuarios.html", {
        "usuarios": usuarios,
        "roles": PerfilUsuario.Rol.choices,
        "total_usuarios": usuarios.count(),
    })


@login_required
@permission_required("auth.add_user", raise_exception=True)
def crear_usuario_view(request):
    """
    Crea un usuario nuevo con contraseña temporal generada por el
    sistema (el admin la ve una sola vez en pantalla para compartirla).
    """
    if request.method != "POST":
        return redirect("usuarios:lista_usuarios")

    username = request.POST.get("username", "").strip()
    nombre_completo = request.POST.get("nombre", "").strip()
    email = request.POST.get("email", "").strip()
    rol = request.POST.get("rol")
    activo = request.POST.get("activo") == "on"

    if not username:
        messages.error(request, "El nombre de usuario es obligatorio.")
        return redirect("usuarios:lista_usuarios")

    if User.objects.filter(username=username).exists():
        messages.error(request, f"Ya existe un usuario con el username '{username}'.")
        return redirect("usuarios:lista_usuarios")

    # Separamos "Nombre completo" en first_name / last_name de forma simple.
    partes = nombre_completo.split(" ", 1)
    first_name = partes[0] if partes else ""
    last_name = partes[1] if len(partes) > 1 else ""

    password_temporal = _generar_password_temporal()

    user = User.objects.create_user(
        username=username,
        email=email,
        password=password_temporal,
        first_name=first_name,
        last_name=last_name,
        is_active=activo,
    )

    PerfilUsuario.objects.create(
        user=user,
        rol=rol,
        es_temporal=True,
    )

    messages.success(
        request,
        f"Usuario '{username}' creado. Contraseña temporal (compártela una sola vez): {password_temporal}",
    )
    return redirect("usuarios:lista_usuarios")


@login_required
@permission_required("auth.change_user", raise_exception=True)
def editar_usuario_view(request, pk):
    """Actualiza nombre, email, rol y estatus activo de un usuario existente."""
    user = get_object_or_404(User, pk=pk)
    perfil, _ = PerfilUsuario.objects.get_or_create(user=user)

    if request.method != "POST":
        return redirect("usuarios:lista_usuarios")

    nombre_completo = request.POST.get("nombre", "").strip()
    partes = nombre_completo.split(" ", 1)
    user.first_name = partes[0] if partes else ""
    user.last_name = partes[1] if len(partes) > 1 else ""
    user.email = request.POST.get("email", "").strip()
    user.is_active = request.POST.get("activo") == "on"
    user.save()

    perfil.rol = request.POST.get("rol")
    perfil.save()

    messages.success(request, f"Usuario '{user.username}' actualizado correctamente.")
    return redirect("usuarios:lista_usuarios")


@login_required
@permission_required("auth.change_user", raise_exception=True)
def reset_password_view(request, pk):
    """
    Genera una nueva contraseña temporal para el usuario y marca su
    perfil como es_temporal=True otra vez (para que el badge "TEMP"
    reaparezca en el listado).
    """
    if request.method != "POST":
        return redirect("usuarios:lista_usuarios")

    user = get_object_or_404(User, pk=pk)
    nueva_password = _generar_password_temporal()
    user.set_password(nueva_password)
    user.save()

    perfil, _ = PerfilUsuario.objects.get_or_create(user=user)
    perfil.es_temporal = True
    perfil.save()

    messages.success(
        request,
        f"Contraseña de '{user.username}' reseteada. Nueva contraseña temporal (compártela una sola vez): {nueva_password}",
    )
    return redirect("usuarios:lista_usuarios")


@login_required
@permission_required("auth.delete_user", raise_exception=True)
def eliminar_usuario_view(request, pk):
    """
    Borrado real del usuario. OJO: dependiendo de como esten
    configuradas las relaciones en otras apps (AsignacionVehiculo,
    Resguardo, ReporteFalla.ingeniero_principal, etc.), borrar un
    usuario puede arrastrar en cascada registros relacionados si esos
    campos usan on_delete=models.CASCADE. Si prefieres evitar ese
    riesgo, cambia esta vista para solo desactivar (is_active=False)
    en vez de borrar.
    """
    if request.method != "POST":
        return redirect("usuarios:lista_usuarios")

    user = get_object_or_404(User, pk=pk)

    if user == request.user:
        messages.error(request, "No puedes eliminar tu propia cuenta.")
        return redirect("usuarios:lista_usuarios")

    username = user.username
    user.delete()
    messages.success(request, f"Usuario '{username}' eliminado.")
    return redirect("usuarios:lista_usuarios")


# ======================================================================
# DISPATCHER DE LOGIN (Administrador vs. Coordinador)
# ======================================================================

@login_required
def inicio_view(request):
    """
    Punto de entrada tras el login (LOGIN_REDIRECT_URL apunta aqui).
    Decide a donde mandar a cada quien segun su rol:
        - Administrador / Direccion / Developer -> vista general (lista_fallas)
        - Coordinador (cualquier variante)       -> Dashboard de Comisiones
        - Cualquier otro rol                     -> vista general por defecto
    """
    from django.shortcuts import redirect
    from .permisos import es_administrador, es_coordinador

    if es_coordinador(request.user) and not es_administrador(request.user):
        return redirect("solicitudes:dashboard_comisiones")

    return redirect("mantenimientos:lista_fallas")


@login_required
def cambiar_password_obligatorio_view(request):
    """
    Pantalla de cambio de contraseña forzado para cuentas con
    perfil.es_temporal=True (recien creadas o recien reseteadas).

    Antes, es_temporal solo prendia un badge visual "TEMP" en el
    listado de usuarios, pero nada obligaba a cambiarla realmente -- la
    contraseña temporal en texto plano podia quedar vigente
    indefinidamente. Ver auditoria de seguridad, hallazgo H6.
    Se combina con ForzarCambioPasswordMiddleware (core/middleware.py),
    que redirige aqui a cualquier usuario con es_temporal=True antes de
    dejarlo usar el resto del sistema.
    """
    from django.contrib.auth import update_session_auth_hash
    from django.contrib.auth.password_validation import validate_password
    from django.core.exceptions import ValidationError as DjangoValidationError

    perfil, _ = PerfilUsuario.objects.get_or_create(user=request.user)

    if request.method == "POST":
        nueva = request.POST.get("nueva_password", "")
        confirmar = request.POST.get("confirmar_password", "")

        if nueva != confirmar:
            messages.error(request, "Las contraseñas no coinciden.")
            return render(request, "usuarios/cambiar_password.html")

        try:
            validate_password(nueva, user=request.user)
        except DjangoValidationError as errores:
            for error in errores:
                messages.error(request, error)
            return render(request, "usuarios/cambiar_password.html")

        request.user.set_password(nueva)
        request.user.save()
        perfil.es_temporal = False
        perfil.save()

        # Sin esto, Django cerraria la sesion actual al cambiar el hash
        # de la contraseña (el usuario tendria que volver a loguearse).
        update_session_auth_hash(request, request.user)

        messages.success(request, "Contraseña actualizada correctamente.")
        return redirect("usuarios:inicio")

    return render(request, "usuarios/cambiar_password.html")
