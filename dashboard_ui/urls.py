from django.urls import path
from . import views

urlpatterns = [
    path('', views.dashboard_view, name='dashboard'),
    path('incidentes/<int:ejecucion_id>/raw-log/', views.ver_log_mongo_json, name='ver_log_mongo_json'),
    path('incidentes/<int:ejecucion_id>/gestionar/', views.gestionar_incidente, name='gestionar_incidente'),
    path('administracion/', views.panel_administracion, name='panel_administracion'),
    path('auditoria/', views.bitacora_auditoria, name='bitacora_auditoria'),
]