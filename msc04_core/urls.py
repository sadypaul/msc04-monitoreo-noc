from django.contrib import admin
from django.urls import path, include

handler403 = 'core_auth.views.error_403_view'

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/', include('api_ingesta.urls')),
    path('', include('core_auth.urls')),
    path('', include('dashboard_ui.urls')),
]