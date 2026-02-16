"""
URL Configuration for API Performance Intelligence Platform.

The `urlpatterns` list routes URLs to views.
"""

from django.contrib import admin
from django.urls import path, include
from core.views import HealthCheckView

urlpatterns = [
    # Admin interface
    path('admin/', admin.site.urls),
    
    # Health check endpoint (public, no auth)
    path('health/', HealthCheckView.as_view(), name='health-check'),
    
    # API endpoints
    path('api/logs/', include('logs.urls')),
    path('api/metrics/', include('metrics.urls')),
]

# Customize admin site
admin.site.site_header = 'API Performance Intelligence Platform'
admin.site.site_title = 'API Monitor Admin'
admin.site.index_title = 'Administration'
