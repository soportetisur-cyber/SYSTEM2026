"""
Modelo del modulo de Usuarios: perfil extendido sobre el User de Django
para guardar el rol de negocio y el estatus de cuenta temporal.

No se toca el modelo User de Django directamente (evita migraciones
riesgosas sobre auth_user); en vez de eso se usa un perfil 1-a-1.
"""

from django.conf import settings
from django.db import models


class PerfilUsuario(models.Model):
    """
    Extiende al User de Django con el rol de negocio (usado para permisos
    y para mostrar la columna "Rol" en el listado) y si la cuenta fue
    creada con contraseña temporal (badge "TEMP" en el listado).
    """

    class Rol(models.TextChoices):
        DEVELOPER = "DEVELOPER", "Developer"
        ADMINISTRADOR = "ADMINISTRADOR", "Administrador"
        VISTA = "VISTA", "Vista (solo lectura)"
        DIRECCION = "DIRECCION", "Dirección"
        DIRECCION_GENERAL = "DIRECCION_GENERAL", "Dirección General"
        COMPRAS_AGENTE = "COMPRAS_AGENTE", "Compras · Agente (cotiza)"
        COMPRAS_INGENIERO = "COMPRAS_INGENIERO", "Compras · Ingeniero (val. técnica)"
        TESORERIA_AUXILIAR = "TESORERIA_AUXILIAR", "Tesorería · Auxiliar"
        RECURSOS_MATERIALES = "RECURSOS_MATERIALES", "Recursos Materiales"
        FALLAS_REGISTRO = "FALLAS_REGISTRO", "Fallas (registro)"
        INGENIERO_DIAGNOSTICO = "INGENIERO_DIAGNOSTICO", "Ingeniero (diagnóstico/validación)"
        INGENIERO_BIOMEDICO_MOVIL = "INGENIERO_BIOMEDICO_MOVIL", "Ingeniero Biomédico (móvil)"
        GERENTE_VOBO = "GERENTE_VOBO", "Gerente (VoBo)"
        COORDINADOR_NORTE = "COORDINADOR_NORTE", "Coordinador Norte"
        COORDINADOR_SUR = "COORDINADOR_SUR", "Coordinador Sur"
        COORDINADOR_PEMEX = "COORDINADOR_PEMEX", "Coordinador PEMEX"
        GERENTE_OPERATIVO = "GERENTE_OPERATIVO", "Gerente Operativo"
        COORDINADOR_ADMINISTRATIVO = "COORDINADOR_ADMINISTRATIVO", "Coordinador Administrativo"
        COORDINACION_OPERATIVA = "COORDINACION_OPERATIVA", "Coordinación Operativa"
        # Si tu lista real tiene mas roles debajo del scroll de la captura,
        # agrega mas lineas aqui con el mismo patron: CLAVE = "CLAVE", "Etiqueta"

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="perfil",
        verbose_name="Usuario",
    )
    rol = models.CharField(
        max_length=40,
        choices=Rol.choices,
        default=Rol.VISTA,
        verbose_name="Rol",
    )
    es_temporal = models.BooleanField(
        default=False,
        verbose_name="Cuenta temporal",
        help_text="Se marca automaticamente al crear la cuenta o al resetear la contraseña.",
    )
    creado_en = models.DateTimeField(auto_now_add=True)
    actualizado_en = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Perfil de usuario"
        verbose_name_plural = "Perfiles de usuario"

    def __str__(self):
        return f"{self.user.username} ({self.get_rol_display()})"
