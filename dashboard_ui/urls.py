from django.urls import path
from .views import (
    dashboard_view,
    ver_log_mongo_json,
    gestionar_incidente,
    panel_administracion,
)

urlpatterns = [
    path('', dashboard_view, name='dashboard'),
    path('incidentes/<int:ejecucion_id>/raw-log/', ver_log_mongo_json, name='ver_log_mongo_json'),
    path('incidentes/<int:ejecucion_id>/gestionar/', gestionar_incidente, name='gestionar_incidente'),
    path('administracion/', panel_administracion, name='panel_administracion'),
]