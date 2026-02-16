"""
Metrics aggregation service.

Handles database-level aggregation of API logs into time-series metrics.
Uses PostgreSQL's Percentile function for P95 calculation.
"""

from django.db import models
from django.db.models import Count, Avg, Q, F, FloatField, ExpressionWrapper
from django.db.models.functions import TruncMinute
from django.contrib.postgres.aggregates import Percentile
from django.utils import timezone
from datetime import timedelta
from logs.models import APILog
from .models import EndpointMetrics
import logging

logger = logging.getLogger(__name__)


class MetricsAggregationService:
    """
    Service for aggregating API logs into metrics.
    
    Uses database-level aggregation for optimal performance.
    """
    
    # Anomaly detection thresholds
    ERROR_RATE_THRESHOLD = 10.0  # 10% error rate
    P95_THRESHOLD_MS = 2000.0    # 2 seconds
    
    @staticmethod
    def aggregate_for_time_window(start_time, end_time):
        """
        Aggregate logs for a specific time window.
        
        Args:
            start_time (datetime): Start of aggregation window
            end_time (datetime): End of aggregation window
        
        Returns:
            int: Number of metrics created
        """
        logger.info(
            f"Starting aggregation for window: {start_time} to {end_time}"
        )
        
        # Database-level aggregation with chained annotate() calls
        # This is the CORRECTED version from technical_corrections.md
        aggregated_data = (
            APILog.objects
            .filter(timestamp__gte=start_time, timestamp__lt=end_time)
            .annotate(
                # Truncate timestamp to minute bucket
                minute=TruncMinute('timestamp')
            )
            .values('endpoint', 'service_name', 'minute')
            .annotate(
                # Step 1: Count total requests
                request_count=Count('id'),
                # Step 2: Calculate average response time
                avg_response_time=Avg('response_time'),
                # Step 3: PostgreSQL percentile_cont for P95 calculation
                # Requires PostgreSQL 9.4+ and Django 2.2+
                p95_response_time=Percentile(
                    'response_time',
                    percentile=0.95,
                    output_field=FloatField()
                ),
                # Step 4: Count errors (status_code >= 400)
                error_count=Count('id', filter=Q(status_code__gte=400)),
            )
            .annotate(
                # Step 5: Calculate error rate using previously annotated fields
                # Must be in separate annotate() to reference error_count
                error_rate=ExpressionWrapper(
                    F('error_count') * 100.0 / F('request_count'),
                    output_field=FloatField()
                )
            )
        )
        
        metrics_created = 0
        
        for data in aggregated_data:
            # Detect anomalies
            is_anomaly = MetricsAggregationService._detect_anomaly(data)
            
            # Create or update metric
            metric, created = EndpointMetrics.objects.update_or_create(
                endpoint=data['endpoint'],
                minute_bucket=data['minute'],
                defaults={
                    'service_name': data['service_name'],
                    'request_count': data['request_count'],
                    'avg_response_time': data['avg_response_time'],
                    'p95_response_time': data['p95_response_time'],
                    'error_rate': data['error_rate'],
                    'is_anomaly': is_anomaly,
                }
            )
            
            if created:
                metrics_created += 1
                
                if is_anomaly:
                    logger.warning(
                        f"Anomaly detected: {metric.endpoint} at {metric.minute_bucket} - "
                        f"Error rate: {metric.error_rate:.2f}%, "
                        f"P95: {metric.p95_response_time:.2f}ms",
                        extra={
                            'endpoint': metric.endpoint,
                            'minute_bucket': metric.minute_bucket.isoformat(),
                            'error_rate': metric.error_rate,
                            'p95_response_time': metric.p95_response_time,
                        }
                    )
        
        logger.info(
            f"Aggregation complete: {metrics_created} metrics created, "
            f"{aggregated_data.count()} total data points"
        )
        
        return metrics_created
    
    @staticmethod
    def aggregate_last_minute():
        """
        Aggregate logs from the last completed minute.
        
        This is called by the Celery beat task every minute.
        
        Returns:
            dict: Summary of aggregation results
        """
        # Get the last completed minute
        now = timezone.now()
        end_time = now.replace(second=0, microsecond=0)
        start_time = end_time - timedelta(minutes=1)
        
        try:
            metrics_created = MetricsAggregationService.aggregate_for_time_window(
                start_time, end_time
            )
            
            return {
                'status': 'success',
                'start_time': start_time.isoformat(),
                'end_time': end_time.isoformat(),
                'metrics_created': metrics_created,
            }
        
        except Exception as e:
            logger.error(f"Error during aggregation: {e}", exc_info=True)
            return {
                'status': 'error',
                'error': str(e),
                'start_time': start_time.isoformat(),
                'end_time': end_time.isoformat(),
            }
    
    @staticmethod
    def _detect_anomaly(data):
        """
        Detect if aggregated data represents an anomaly.
        
        Anomaly criteria:
        - Error rate > 10%
        - P95 response time > 2000ms
        
        Args:
            data (dict): Aggregated data dictionary
        
        Returns:
            bool: True if anomaly detected
        """
        error_rate = data.get('error_rate', 0)
        p95_response_time = data.get('p95_response_time', 0)
        
        # Check error rate threshold
        if error_rate > MetricsAggregationService.ERROR_RATE_THRESHOLD:
            return True
        
        # Check P95 response time threshold
        if p95_response_time and p95_response_time > MetricsAggregationService.P95_THRESHOLD_MS:
            return True
        
        return False
    
    @staticmethod
    def get_metrics_for_endpoint(endpoint, start_time=None, end_time=None, limit=100):
        """
        Retrieve metrics for a specific endpoint.
        
        Args:
            endpoint (str): API endpoint path
            start_time (datetime, optional): Start of time range
            end_time (datetime, optional): End of time range
            limit (int): Maximum number of metrics to return
        
        Returns:
            QuerySet: Filtered EndpointMetrics queryset
        """
        queryset = EndpointMetrics.objects.filter(endpoint=endpoint)
        
        if start_time:
            queryset = queryset.filter(minute_bucket__gte=start_time)
        
        if end_time:
            queryset = queryset.filter(minute_bucket__lte=end_time)
        
        return queryset.order_by('-minute_bucket')[:limit]
    
    @staticmethod
    def get_anomalies(start_time=None, end_time=None, limit=100):
        """
        Retrieve anomalous metrics.
        
        Args:
            start_time (datetime, optional): Start of time range
            end_time (datetime, optional): End of time range
            limit (int): Maximum number of anomalies to return
        
        Returns:
            QuerySet: Filtered EndpointMetrics queryset
        """
        queryset = EndpointMetrics.objects.filter(is_anomaly=True)
        
        if start_time:
            queryset = queryset.filter(minute_bucket__gte=start_time)
        
        if end_time:
            queryset = queryset.filter(minute_bucket__lte=end_time)
        
        return queryset.order_by('-minute_bucket')[:limit]
