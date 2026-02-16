"""
URL configuration for metrics app.
"""

from django.urls import path
from .views import MetricsListView, AnomaliesListView, MetricsSummaryView

app_name = 'metrics'

urlpatterns = [
    # Metrics list with filtering
    path('', MetricsListView.as_view(), name='list'),
    
    # Anomalies list
    path('anomalies/', AnomaliesListView.as_view(), name='anomalies'),
    
    # Summary statistics
    path('summary/', MetricsSummaryView.as_view(), name='summary'),
]
