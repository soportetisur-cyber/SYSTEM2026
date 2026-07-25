from django.urls import path
from . import views # <-- Esta línea es vital para que reconozca "views.tablero_inventario"

app_name = 'inventario'

urlpatterns = [
    # 🛠️ Cambia views.tabled_solicitudes por views.tablero_solicitudes:
    path('tablero/', views.tablero_solicitudes, name='tablero_recursos'),
    
    path('equipos/', views.tablero_inventario, name='lista_recursos'),
    path('equipos/nuevo/', views.dar_alta_equipo_view, name='dar_alta_equipo'),
    path('equipos/<int:pk>/', views.ficha_equipo_view, name='ficha_equipo'),
    path('equipos/<int:pk>/editar/', views.editar_equipo_view, name='editar_equipo'),

    path('equipos/bodega/', views.lista_bodega_view, name='lista_bodega'),
    path('equipos/transito/', views.lista_transito_view, name='lista_transito'),
    path('equipos/necesidades-contrato/', views.necesidades_contrato_view, name='necesidades_contrato'),
    path('equipos/exportar/', views.exportar_excel_view, name='exportar_excel'),
]