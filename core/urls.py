"""
URL configuration for core project.
"""

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from django.views.generic import RedirectView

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
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
