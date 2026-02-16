"""
EndpointMetrics model for storing aggregated time-series metrics.

Optimized with:
- Proper indexes for time-series queries
- Composite unique constraint for minute-level granularity
- Efficient field types
- Anomaly detection flag
"""

from django.db import models
from django.utils import timezone


class EndpointMetrics(models.Model):
    """
    Stores aggregated metrics for API endpoints at 1-minute granularity.
    
    Fields:
        service_name: Name of the service
        endpoint: API endpoint path
        minute_bucket: Start of the 1-minute time window
        request_count: Total number of requests in this minute
        avg_response_time: Average response time in milliseconds
        p95_response_time: 95th percentile response time
        error_rate: Percentage of requests with status >= 400
        is_anomaly: Whether this metric was flagged as anomalous
        created_at: When this metric was created
    """
    
    service_name = models.CharField(
        max_length=100,
        db_index=True,
        help_text="Name of the service"
    )
    
    endpoint = models.CharField(
        max_length=255,
        db_index=True,
        help_text="API endpoint path"
    )
    
    minute_bucket = models.DateTimeField(
        db_index=True,
        help_text="Start of the 1-minute aggregation window"
    )
    
    request_count = models.IntegerField(
        default=0,
        help_text="Total number of requests in this minute"
    )
    
    avg_response_time = models.FloatField(
        null=True,
        help_text="Average response time in milliseconds"
    )
    
    p95_response_time = models.FloatField(
        null=True,
        help_text="95th percentile response time in milliseconds"
    )
    
    error_rate = models.FloatField(
        default=0.0,
        help_text="Percentage of requests with errors (status >= 400)"
    )
    
    is_anomaly = models.BooleanField(
        default=False,
        db_index=True,
        help_text="Whether this metric was flagged as anomalous"
    )
    
    created_at = models.DateTimeField(
        auto_now_add=True,
        help_text="When this metric was created"
    )
    
    class Meta:
        db_table = 'endpoint_metrics'
        ordering = ['-minute_bucket']
        verbose_name = 'Endpoint Metric'
        verbose_name_plural = 'Endpoint Metrics'
        
        # Composite indexes for common queries
        indexes = [
            # For endpoint-based time-series queries
            models.Index(
                fields=['endpoint', 'minute_bucket'],
                name='idx_endpoint_minute'
            ),
            # For service-based queries
            models.Index(
                fields=['service_name', 'endpoint', 'minute_bucket'],
                name='idx_service_endpoint_minute'
            ),
            # For anomaly queries
            models.Index(
                fields=['is_anomaly', 'minute_bucket'],
                name='idx_anomaly_minute'
            ),
        ]
        
        # Ensure one metric per endpoint per minute
        constraints = [
            models.UniqueConstraint(
                fields=['endpoint', 'minute_bucket'],
                name='unique_endpoint_minute'
            )
        ]
    
    def __str__(self):
        return f"{self.endpoint} - {self.minute_bucket.strftime('%Y-%m-%d %H:%M')}"
    
    def __repr__(self):
        return (
            f"<EndpointMetrics(id={self.id}, "
            f"endpoint='{self.endpoint}', "
            f"minute='{self.minute_bucket.strftime('%H:%M')}', "
            f"requests={self.request_count})>"
        )
    
    @property
    def has_errors(self):
        """Check if this metric has any errors."""
        return self.error_rate > 0
    
    @property
    def is_high_traffic(self, threshold=100):
        """Check if this is high traffic (> threshold requests/minute)."""
        return self.request_count > threshold
    
    @property
    def is_slow(self, threshold_ms=1000):
        """Check if average response time exceeds threshold."""
        return self.avg_response_time and self.avg_response_time > threshold_ms
