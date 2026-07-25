"""
URL configuration for core project.
"""

from django.conf import settings
from django.contrib import admin
from django.urls import include, path
from django.views.generic import RedirectView

from .views import servir_media_protegido

urlpatterns = [
    # La raiz del sitio ahora pasa por el dispatcher de roles: decide si
    # manda a Administrador (vista general) o a Coordinador (Comisiones).
    path("", RedirectView.as_view(pattern_name="usuarios:inicio", permanent=False)),

    path("admin/", admin.site.urls),
    path("mantenimientos/", include("mantenimientos.urls")),
    path('inventario/', include('inventario.urls')),
    path('usuarios/', include('usuarios.urls')),
    path('vehiculos/', include('vehiculos.urls')),
    path('solicitudes/', include('solicitudes.urls')),
    path('tesoreria/', include('tesoreria.urls')),

    path('accounts/', include('django.contrib.auth.urls')),

    # Media protegido por login (hallazgo H3 de la auditoria): reemplaza
    # al static() publico que serv­ía cualquier archivo sin control de
    # acceso. Debe ir DESPUES de las apps para no competir con sus rutas.
    path(f"{settings.MEDIA_URL.lstrip('/')}<path:ruta>", servir_media_protegido),
]
