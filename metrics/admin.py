"""
Admin configuration for metrics app.

Provides a user-friendly admin interface for viewing metrics and anomalies.
"""

from django.contrib import admin
from .models import EndpointMetrics


@admin.register(EndpointMetrics)
class EndpointMetricsAdmin(admin.ModelAdmin):
    """
    Admin interface for EndpointMetrics model.
    
    Features:
    - List display with key metrics
    - Filtering by service, endpoint, anomaly status, time
    - Search by service name, endpoint
    - Read-only fields (metrics should not be manually edited)
    - Date hierarchy for easy navigation
    """
    
    list_display = [
        'id',
        'service_name',
        'endpoint',
        'minute_bucket',
        'request_count',
        'avg_response_time_display',
        'p95_response_time_display',
        'error_rate_display',
        'is_anomaly',
        'created_at',
    ]
    
    list_filter = [
        'service_name',
        'is_anomaly',
        ('minute_bucket', admin.DateFieldListFilter),
        ('created_at', admin.DateFieldListFilter),
    ]
    
    search_fields = [
        'service_name',
        'endpoint',
    ]
    
    readonly_fields = [
        'id',
        'service_name',
        'endpoint',
        'minute_bucket',
        'request_count',
        'avg_response_time',
        'p95_response_time',
        'error_rate',
        'is_anomaly',
        'created_at',
    ]
    
    date_hierarchy = 'minute_bucket'
    
    ordering = ['-minute_bucket']
    
    list_per_page = 50
    
    # Disable add/edit/delete permissions (metrics are auto-generated)
    def has_add_permission(self, request):
        return False
    
    def has_change_permission(self, request, obj=None):
        return False
    
    def has_delete_permission(self, request, obj=None):
        # Allow deletion for cleanup purposes
        return request.user.is_superuser
    
    def avg_response_time_display(self, obj):
        """Display average response time with formatting."""
        if obj.avg_response_time is None:
            return '-'
        return f"{obj.avg_response_time:.2f} ms"
    avg_response_time_display.short_description = 'Avg Response Time'
    avg_response_time_display.admin_order_field = 'avg_response_time'
    
    def p95_response_time_display(self, obj):
        """Display P95 response time with formatting."""
        if obj.p95_response_time is None:
            return '-'
        return f"{obj.p95_response_time:.2f} ms"
    p95_response_time_display.short_description = 'P95 Response Time'
    p95_response_time_display.admin_order_field = 'p95_response_time'
    
    def error_rate_display(self, obj):
        """Display error rate with formatting."""
        return f"{obj.error_rate:.2f}%"
    error_rate_display.short_description = 'Error Rate'
    error_rate_display.admin_order_field = 'error_rate'
    
    fieldsets = (
        ('Endpoint Information', {
            'fields': (
                'id',
                'service_name',
                'endpoint',
                'minute_bucket',
            )
        }),
        ('Metrics', {
            'fields': (
                'request_count',
                'avg_response_time',
                'p95_response_time',
                'error_rate',
            )
        }),
        ('Anomaly Detection', {
            'fields': (
                'is_anomaly',
            )
        }),
        ('Metadata', {
            'fields': (
                'created_at',
            ),
            'classes': ('collapse',),
        }),
    )
