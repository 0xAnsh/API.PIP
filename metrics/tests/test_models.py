"""
Tests for EndpointMetrics model.

Tests:
- Model creation and validation
- Indexes and constraints
- Helper methods
- Unique constraints
"""

from django.test import TestCase
from django.utils import timezone
from django.db import IntegrityError
from metrics.models import EndpointMetrics
from datetime import timedelta


class EndpointMetricsModelTest(TestCase):
    """Test cases for EndpointMetrics model."""
    
    def setUp(self):
        """Set up test data."""
        self.minute_bucket = timezone.now().replace(second=0, microsecond=0)
        
        self.valid_metric_data = {
            'service_name': 'test-service',
            'endpoint': '/api/users',
            'minute_bucket': self.minute_bucket,
            'request_count': 100,
            'avg_response_time': 145.5,
            'p95_response_time': 250.0,
            'error_rate': 2.5,
            'is_anomaly': False,
        }
    
    def test_create_metric_with_all_fields(self):
        """Test creating a metric with all fields."""
        metric = EndpointMetrics.objects.create(**self.valid_metric_data)
        
        self.assertEqual(metric.service_name, 'test-service')
        self.assertEqual(metric.endpoint, '/api/users')
        self.assertEqual(metric.request_count, 100)
        self.assertEqual(metric.avg_response_time, 145.5)
        self.assertEqual(metric.p95_response_time, 250.0)
        self.assertEqual(metric.error_rate, 2.5)
        self.assertFalse(metric.is_anomaly)
        self.assertIsNotNone(metric.created_at)
    
    def test_unique_constraint_endpoint_minute(self):
        """Test that duplicate endpoint + minute_bucket is rejected."""
        # Create first metric
        EndpointMetrics.objects.create(**self.valid_metric_data)
        
        # Attempt to create duplicate
        with self.assertRaises(IntegrityError):
            EndpointMetrics.objects.create(**self.valid_metric_data)
    
    def test_different_minutes_allowed(self):
        """Test that same endpoint with different minutes is allowed."""
        # Create first metric
        EndpointMetrics.objects.create(**self.valid_metric_data)
        
        # Create metric for different minute
        different_minute = self.minute_bucket + timedelta(minutes=1)
        EndpointMetrics.objects.create(
            **{**self.valid_metric_data, 'minute_bucket': different_minute}
        )
        
        self.assertEqual(EndpointMetrics.objects.count(), 2)
    
    def test_different_endpoints_same_minute_allowed(self):
        """Test that different endpoints in same minute is allowed."""
        # Create first metric
        EndpointMetrics.objects.create(**self.valid_metric_data)
        
        # Create metric for different endpoint
        EndpointMetrics.objects.create(
            **{**self.valid_metric_data, 'endpoint': '/api/products'}
        )
        
        self.assertEqual(EndpointMetrics.objects.count(), 2)
    
    def test_has_errors_property(self):
        """Test has_errors property."""
        # Metric with errors
        metric_with_errors = EndpointMetrics.objects.create(
            **{**self.valid_metric_data, 'error_rate': 5.0}
        )
        self.assertTrue(metric_with_errors.has_errors)
        
        # Metric without errors
        metric_no_errors = EndpointMetrics.objects.create(
            **{
                **self.valid_metric_data,
                'endpoint': '/api/products',
                'error_rate': 0.0
            }
        )
        self.assertFalse(metric_no_errors.has_errors)
    
    def test_is_high_traffic_property(self):
        """Test is_high_traffic property."""
        # High traffic
        high_traffic = EndpointMetrics.objects.create(
            **{**self.valid_metric_data, 'request_count': 200}
        )
        self.assertTrue(high_traffic.is_high_traffic())
        
        # Low traffic
        low_traffic = EndpointMetrics.objects.create(
            **{
                **self.valid_metric_data,
                'endpoint': '/api/products',
                'request_count': 50
            }
        )
        self.assertFalse(low_traffic.is_high_traffic())
    
    def test_is_slow_property(self):
        """Test is_slow property."""
        # Slow endpoint
        slow_metric = EndpointMetrics.objects.create(
            **{**self.valid_metric_data, 'avg_response_time': 2000}
        )
        self.assertTrue(slow_metric.is_slow())
        
        # Fast endpoint
        fast_metric = EndpointMetrics.objects.create(
            **{
                **self.valid_metric_data,
                'endpoint': '/api/products',
                'avg_response_time': 100
            }
        )
        self.assertFalse(fast_metric.is_slow())
    
    def test_str_representation(self):
        """Test string representation of metric."""
        metric = EndpointMetrics.objects.create(**self.valid_metric_data)
        expected = f"/api/users - {self.minute_bucket.strftime('%Y-%m-%d %H:%M')}"
        self.assertEqual(str(metric), expected)
    
    def test_ordering(self):
        """Test that metrics are ordered by minute_bucket descending."""
        now = self.minute_bucket
        
        # Create metrics with different timestamps
        metric1 = EndpointMetrics.objects.create(
            **{**self.valid_metric_data, 'minute_bucket': now - timedelta(minutes=2)}
        )
        metric2 = EndpointMetrics.objects.create(
            **{**self.valid_metric_data, 'minute_bucket': now - timedelta(minutes=1)}
        )
        metric3 = EndpointMetrics.objects.create(
            **{**self.valid_metric_data, 'minute_bucket': now}
        )
        
        # Fetch all metrics
        metrics = list(EndpointMetrics.objects.all())
        
        # Should be ordered newest first
        self.assertEqual(metrics[0].id, metric3.id)
        self.assertEqual(metrics[1].id, metric2.id)
        self.assertEqual(metrics[2].id, metric1.id)
    
    def test_null_response_times_allowed(self):
        """Test that null response times are allowed."""
        metric = EndpointMetrics.objects.create(
            service_name='test-service',
            endpoint='/api/test',
            minute_bucket=self.minute_bucket,
            request_count=0,
            avg_response_time=None,
            p95_response_time=None,
            error_rate=0.0,
        )
        
        self.assertIsNone(metric.avg_response_time)
        self.assertIsNone(metric.p95_response_time)
