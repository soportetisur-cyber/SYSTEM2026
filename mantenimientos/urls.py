"""
URLs del modulo de Mantenimientos.
"""

from django.urls import path

from . import views

app_name = "mantenimientos"

urlpatterns = [
    path("", views.lista_fallas_view, name="lista_fallas"),
    path("nueva/", views.nueva_falla_view, name="nueva_falla"),
    path('seguimiento/', views.seguimiento_kanban, name='seguimiento_kanban'),

    # 🚀 NUEVAS RUTAS FUNCIONALES
    path("ver/<int:pk>/", views.detalle_falla_view, name="detalle_falla"),
    path("eliminar/<int:pk>/", views.eliminar_falla_view, name="eliminar_falla"),
    path("exportar/", views.exportar_fallas_csv, name="exportar_fallas"),
    path('ejecutar/<int:pk>/', views.ejecutar_servicio_view, name='ejecutar_servicio'),
    path('mis-servicios/', views.panel_ingeniero_view, name='panel_ingeniero'),
    path('asignar/<int:pk>/', views.asignar_ingeniero_view, name='asignar_equipo'),
    path('os/<int:os_id>/pdf/', views.descargar_os_pdf, name='descargar_os_pdf'),
    path('aprobar-falla/<int:pk>/', views.aprobar_falla_vobo, name='aprobar_falla_vobo'),
    path('preventivos/', views.preventivos_view, name='preventivos'),
    path('preventivos/<int:pk>/realizado/', views.marcar_preventivo_realizado_view, name='marcar_preventivo_realizado'),

]