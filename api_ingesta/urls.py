from django.urls import path
from .views import ingestar_log

urlpatterns = [
    path('logs', ingestar_log, name='api_ingestar_log'),
]