"""
Tests for metrics API views.

Tests:
- Metrics list endpoint
- Anomalies endpoint
- Summary endpoint
- Filtering and pagination
- Caching behavior
"""

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework import status
from datetime import timedelta
from metrics.models import EndpointMetrics
from django.core.cache import cache


class MetricsListViewTest(TestCase):
    """Test cases for metrics list API."""
    
    def setUp(self):
        """Set up test client and data."""
        self.client = APIClient()
        self.url = reverse('metrics:list')
        
        # Clear cache before each test
        cache.clear()
        
        # Create test metrics
        self.now = timezone.now().replace(second=0, microsecond=0)
        
        for i in range(5):
            EndpointMetrics.objects.create(
                service_name='test-service',
                endpoint='/api/users',
                minute_bucket=self.now - timedelta(minutes=i),
                request_count=100 + i * 10,
                avg_response_time=150.0 + i * 10,
                p95_response_time=250.0 + i * 20,
                error_rate=2.0 + i,
                is_anomaly=False,
            )
    
    def test_list_all_metrics(self):
        """Test listing all metrics."""
        response = self.client.get(self.url)
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('results', response.data)
        self.assertEqual(len(response.data['results']), 5)
    
    def test_filter_by_endpoint(self):
        """Test filtering by endpoint."""
        # Create metric for different endpoint
        EndpointMetrics.objects.create(
            service_name='test-service',
            endpoint='/api/products',
            minute_bucket=self.now,
            request_count=50,
            avg_response_time=100.0,
            p95_response_time=200.0,
            error_rate=1.0,
        )
        
        response = self.client.get(self.url, {'endpoint': '/api/users'})
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['results']), 5)
        
        # All results should be for /api/users
        for result in response.data['results']:
            self.assertEqual(result['endpoint'], '/api/users')
    
    def test_filter_by_service_name(self):
        """Test filtering by service name."""
        # Create metric for different service
        EndpointMetrics.objects.create(
            service_name='other-service',
            endpoint='/api/users',
            minute_bucket=self.now,
            request_count=50,
            avg_response_time=100.0,
            p95_response_time=200.0,
            error_rate=1.0,
        )
        
        response = self.client.get(self.url, {'service_name': 'test-service'})
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['results']), 5)
    
    def test_filter_by_date_range(self):
        """Test filtering by date range."""
        start_date = (self.now - timedelta(minutes=2)).isoformat()
        end_date = self.now.isoformat()
        
        response = self.client.get(
            self.url,
            {'start_date': start_date, 'end_date': end_date}
        )
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        # Should return metrics within range (0, 1, 2 minutes ago)
        self.assertEqual(len(response.data['results']), 3)
    
    def test_filter_by_anomaly_status(self):
        """Test filtering by anomaly status."""
        # Create anomaly
        EndpointMetrics.objects.create(
            service_name='test-service',
            endpoint='/api/users',
            minute_bucket=self.now + timedelta(minutes=1),
            request_count=100,
            avg_response_time=150.0,
            p95_response_time=250.0,
            error_rate=15.0,  # High error rate
            is_anomaly=True,
        )
        
        response = self.client.get(self.url, {'is_anomaly': 'true'})
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['results']), 1)
        self.assertTrue(response.data['results'][0]['is_anomaly'])
    
    def test_pagination(self):
        """Test pagination."""
        # Create more metrics
        for i in range(100):
            EndpointMetrics.objects.create(
                service_name='test-service',
                endpoint=f'/api/endpoint{i}',
                minute_bucket=self.now - timedelta(minutes=i),
                request_count=100,
                avg_response_time=150.0,
                p95_response_time=250.0,
                error_rate=2.0,
            )
        
        # First page
        response = self.client.get(self.url, {'page_size': 10})
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['results']), 10)
        self.assertIsNotNone(response.data.get('next'))
        
        # Second page
        response = self.client.get(self.url, {'page': 2, 'page_size': 10})
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['results']), 10)
    
    def test_caching(self):
        """Test that responses are cached."""
        # First request (cache miss)
        response1 = self.client.get(self.url)
        self.assertEqual(response1.status_code, status.HTTP_200_OK)
        
        # Second request (cache hit)
        response2 = self.client.get(self.url)
        self.assertEqual(response2.status_code, status.HTTP_200_OK)
        
        # Responses should be identical
        self.assertEqual(response1.data, response2.data)
    
    def test_invalid_date_format(self):
        """Test error handling for invalid date format."""
        response = self.client.get(self.url, {'start_date': 'invalid-date'})
        
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('error', response.data)


class AnomaliesListViewTest(TestCase):
    """Test cases for anomalies list API."""
    
    def setUp(self):
        """Set up test client and data."""
        self.client = APIClient()
        self.url = reverse('metrics:anomalies')
        
        cache.clear()
        
        self.now = timezone.now().replace(second=0, microsecond=0)
        
        # Create normal metrics
        for i in range(3):
            EndpointMetrics.objects.create(
                service_name='test-service',
                endpoint='/api/users',
                minute_bucket=self.now - timedelta(minutes=i),
                request_count=100,
                avg_response_time=150.0,
                p95_response_time=250.0,
                error_rate=2.0,
                is_anomaly=False,
            )
        
        # Create anomalies
        for i in range(2):
            EndpointMetrics.objects.create(
                service_name='test-service',
                endpoint='/api/products',
                minute_bucket=self.now - timedelta(minutes=i),
                request_count=100,
                avg_response_time=150.0,
                p95_response_time=2500.0,  # Slow
                error_rate=15.0,  # High error rate
                is_anomaly=True,
            )
    
    def test_list_only_anomalies(self):
        """Test that only anomalies are returned."""
        response = self.client.get(self.url)
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['results']), 2)
        
        # All results should be anomalies
        for result in response.data['results']:
            self.assertTrue(result['is_anomaly'])
    
    def test_anomaly_reason_field(self):
        """Test that anomaly_reason field is included."""
        response = self.client.get(self.url)
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # Check anomaly_reason field exists
        for result in response.data['results']:
            self.assertIn('anomaly_reason', result)
            self.assertIsInstance(result['anomaly_reason'], list)
            self.assertGreater(len(result['anomaly_reason']), 0)
    
    def test_filter_anomalies_by_endpoint(self):
        """Test filtering anomalies by endpoint."""
        response = self.client.get(self.url, {'endpoint': '/api/products'})
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['results']), 2)


class MetricsSummaryViewTest(TestCase):
    """Test cases for metrics summary API."""
    
    def setUp(self):
        """Set up test client and data."""
        self.client = APIClient()
        self.url = reverse('metrics:summary')
        
        cache.clear()
        
        self.now = timezone.now().replace(second=0, microsecond=0)
        
        # Create test metrics
        for i in range(5):
            EndpointMetrics.objects.create(
                service_name='test-service',
                endpoint='/api/users',
                minute_bucket=self.now - timedelta(minutes=i),
                request_count=100,
                avg_response_time=150.0 + i * 10,
                p95_response_time=250.0 + i * 20,
                error_rate=2.0 + i,
                is_anomaly=(i >= 4),  # Last one is anomaly
            )
    
    def test_summary_statistics(self):
        """Test that summary statistics are calculated correctly."""
        response = self.client.get(self.url)
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # Check all required fields
        self.assertIn('total_requests', response.data)
        self.assertIn('avg_response_time', response.data)
        self.assertIn('max_response_time', response.data)
        self.assertIn('min_response_time', response.data)
        self.assertIn('avg_error_rate', response.data)
        self.assertIn('anomaly_count', response.data)
        self.assertIn('time_range', response.data)
        
        # Verify values
        self.assertEqual(response.data['total_requests'], 500)  # 5 * 100
        self.assertEqual(response.data['anomaly_count'], 1)
    
    def test_summary_with_filters(self):
        """Test summary with endpoint filter."""
        # Create metrics for different endpoint
        EndpointMetrics.objects.create(
            service_name='test-service',
            endpoint='/api/products',
            minute_bucket=self.now,
            request_count=200,
            avg_response_time=100.0,
            p95_response_time=200.0,
            error_rate=1.0,
        )
        
        response = self.client.get(self.url, {'endpoint': '/api/users'})
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['total_requests'], 500)  # Only /api/users
    
    def test_summary_empty_data(self):
        """Test summary when no metrics exist."""
        EndpointMetrics.objects.all().delete()
        
        response = self.client.get(self.url)
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['total_requests'], 0)
        self.assertEqual(response.data['anomaly_count'], 0)
    
    def test_summary_caching(self):
        """Test that summary is cached."""
        # First request
        response1 = self.client.get(self.url)
        self.assertEqual(response1.status_code, status.HTTP_200_OK)
        
        # Second request (should be cached)
        response2 = self.client.get(self.url)
        self.assertEqual(response2.status_code, status.HTTP_200_OK)
        
        # Responses should be identical
        self.assertEqual(response1.data, response2.data)
