"""
Tests for metrics aggregation service.

Tests:
- Aggregation logic
- Anomaly detection
- Database-level operations
"""

from django.test import TestCase
from django.utils import timezone
from datetime import timedelta
from logs.models import APILog
from metrics.models import EndpointMetrics
from metrics.services import MetricsAggregationService


class MetricsAggregationServiceTest(TestCase):
    """Test cases for metrics aggregation service."""
    
    def setUp(self):
        """Set up test data."""
        self.now = timezone.now().replace(second=0, microsecond=0)
        self.start_time = self.now - timedelta(minutes=1)
        self.end_time = self.now
    
    def test_aggregate_single_endpoint(self):
        """Test aggregating logs for a single endpoint."""
        # Create test logs
        for i in range(10):
            APILog.objects.create(
                service_name='test-service',
                endpoint='/api/users',
                method='GET',
                status_code=200,
                response_time=100 + i * 10,
                timestamp=self.start_time + timedelta(seconds=i),
            )
        
        # Aggregate
        metrics_created = MetricsAggregationService.aggregate_for_time_window(
            self.start_time, self.end_time
        )
        
        # Verify
        self.assertEqual(metrics_created, 1)
        
        metric = EndpointMetrics.objects.first()
        self.assertEqual(metric.endpoint, '/api/users')
        self.assertEqual(metric.request_count, 10)
        self.assertIsNotNone(metric.avg_response_time)
        self.assertIsNotNone(metric.p95_response_time)
        self.assertEqual(metric.error_rate, 0.0)
    
    def test_aggregate_multiple_endpoints(self):
        """Test aggregating logs for multiple endpoints."""
        # Create logs for different endpoints
        for endpoint in ['/api/users', '/api/products', '/api/orders']:
            for i in range(5):
                APILog.objects.create(
                    service_name='test-service',
                    endpoint=endpoint,
                    method='GET',
                    status_code=200,
                    response_time=100,
                    timestamp=self.start_time + timedelta(seconds=i),
                )
        
        # Aggregate
        metrics_created = MetricsAggregationService.aggregate_for_time_window(
            self.start_time, self.end_time
        )
        
        # Verify
        self.assertEqual(metrics_created, 3)
        self.assertEqual(EndpointMetrics.objects.count(), 3)
    
    def test_error_rate_calculation(self):
        """Test that error rate is calculated correctly."""
        # Create 8 successful and 2 error logs
        for i in range(8):
            APILog.objects.create(
                service_name='test-service',
                endpoint='/api/users',
                method='GET',
                status_code=200,
                response_time=100,
                timestamp=self.start_time + timedelta(seconds=i),
            )
        
        for i in range(2):
            APILog.objects.create(
                service_name='test-service',
                endpoint='/api/users',
                method='GET',
                status_code=500,
                response_time=100,
                timestamp=self.start_time + timedelta(seconds=8 + i),
            )
        
        # Aggregate
        MetricsAggregationService.aggregate_for_time_window(
            self.start_time, self.end_time
        )
        
        # Verify
        metric = EndpointMetrics.objects.first()
        self.assertEqual(metric.request_count, 10)
        self.assertEqual(metric.error_rate, 20.0)  # 2/10 = 20%
    
    def test_anomaly_detection_high_error_rate(self):
        """Test anomaly detection for high error rate."""
        # Create logs with 50% error rate (above 10% threshold)
        for i in range(5):
            APILog.objects.create(
                service_name='test-service',
                endpoint='/api/users',
                method='GET',
                status_code=200,
                response_time=100,
                timestamp=self.start_time + timedelta(seconds=i),
            )
        
        for i in range(5):
            APILog.objects.create(
                service_name='test-service',
                endpoint='/api/users',
                method='GET',
                status_code=500,
                response_time=100,
                timestamp=self.start_time + timedelta(seconds=5 + i),
            )
        
        # Aggregate
        MetricsAggregationService.aggregate_for_time_window(
            self.start_time, self.end_time
        )
        
        # Verify anomaly detected
        metric = EndpointMetrics.objects.first()
        self.assertTrue(metric.is_anomaly)
        self.assertEqual(metric.error_rate, 50.0)
    
    def test_anomaly_detection_slow_response(self):
        """Test anomaly detection for slow response time."""
        # Create logs with P95 > 2000ms
        for i in range(10):
            response_time = 2500 if i >= 9 else 100  # P95 will be 2500
            APILog.objects.create(
                service_name='test-service',
                endpoint='/api/users',
                method='GET',
                status_code=200,
                response_time=response_time,
                timestamp=self.start_time + timedelta(seconds=i),
            )
        
        # Aggregate
        MetricsAggregationService.aggregate_for_time_window(
            self.start_time, self.end_time
        )
        
        # Verify anomaly detected
        metric = EndpointMetrics.objects.first()
        self.assertTrue(metric.is_anomaly)
        self.assertGreater(metric.p95_response_time, 2000)
    
    def test_no_anomaly_normal_metrics(self):
        """Test that normal metrics are not flagged as anomalies."""
        # Create normal logs
        for i in range(10):
            APILog.objects.create(
                service_name='test-service',
                endpoint='/api/users',
                method='GET',
                status_code=200,
                response_time=100,
                timestamp=self.start_time + timedelta(seconds=i),
            )
        
        # Aggregate
        MetricsAggregationService.aggregate_for_time_window(
            self.start_time, self.end_time
        )
        
        # Verify no anomaly
        metric = EndpointMetrics.objects.first()
        self.assertFalse(metric.is_anomaly)
    
    def test_aggregate_empty_window(self):
        """Test aggregating when no logs exist."""
        # Aggregate empty window
        metrics_created = MetricsAggregationService.aggregate_for_time_window(
            self.start_time, self.end_time
        )
        
        # Verify
        self.assertEqual(metrics_created, 0)
        self.assertEqual(EndpointMetrics.objects.count(), 0)
    
    def test_update_existing_metric(self):
        """Test that existing metrics are updated, not duplicated."""
        # Create initial logs
        for i in range(5):
            APILog.objects.create(
                service_name='test-service',
                endpoint='/api/users',
                method='GET',
                status_code=200,
                response_time=100,
                timestamp=self.start_time + timedelta(seconds=i),
            )
        
        # First aggregation
        MetricsAggregationService.aggregate_for_time_window(
            self.start_time, self.end_time
        )
        
        self.assertEqual(EndpointMetrics.objects.count(), 1)
        first_metric = EndpointMetrics.objects.first()
        self.assertEqual(first_metric.request_count, 5)
        
        # Add more logs in same window
        for i in range(5):
            APILog.objects.create(
                service_name='test-service',
                endpoint='/api/users',
                method='GET',
                status_code=200,
                response_time=100,
                timestamp=self.start_time + timedelta(seconds=10 + i),
            )
        
        # Second aggregation (should update, not create new)
        MetricsAggregationService.aggregate_for_time_window(
            self.start_time, self.end_time
        )
        
        self.assertEqual(EndpointMetrics.objects.count(), 1)
        updated_metric = EndpointMetrics.objects.first()
        self.assertEqual(updated_metric.request_count, 10)
