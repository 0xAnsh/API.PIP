"""
Views for metrics analytics API.

Provides REST API endpoints for querying metrics and anomalies with caching.
"""

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.pagination import PageNumberPagination
from django.core.cache import cache
from django.db.models import Sum, Avg, Max, Min, Count
from django.utils import timezone
from datetime import timedelta
import hashlib
import json
import logging

from .models import EndpointMetrics
from .serializers import (
    EndpointMetricsSerializer,
    AnomalySerializer,
    MetricsSummarySerializer
)

logger = logging.getLogger(__name__)


class MetricsPagination(PageNumberPagination):
    """Custom pagination for metrics."""
    page_size = 100
    page_size_query_param = 'page_size'
    max_page_size = 1000


class MetricsListView(APIView):
    """
    API endpoint for querying aggregated metrics.
    
    GET /api/metrics/
    
    Query parameters:
    - endpoint: Filter by endpoint path
    - service_name: Filter by service name
    - start_date: Start of time range (ISO 8601)
    - end_date: End of time range (ISO 8601)
    - is_anomaly: Filter by anomaly status (true/false)
    - page: Page number
    - page_size: Results per page (max 1000)
    
    Caching:
    - Cache key based on query parameters (SHA256 hash)
    - Cache TTL: 60 seconds
    - Cache invalidation on new metrics creation
    """
    
    def get(self, request):
        """
        Retrieve metrics with filtering and pagination.
        """
        # Extract query parameters
        endpoint = request.query_params.get('endpoint')
        service_name = request.query_params.get('service_name')
        start_date = request.query_params.get('start_date')
        end_date = request.query_params.get('end_date')
        is_anomaly = request.query_params.get('is_anomaly')
        
        # Generate cache key from parameters
        cache_key = self._generate_cache_key(request.query_params)
        
        # Try to get from cache
        cached_data = cache.get(cache_key)
        if cached_data:
            logger.info(f"Cache hit for metrics query: {cache_key[:16]}...")
            return Response(cached_data)
        
        # Build queryset
        queryset = EndpointMetrics.objects.all()
        
        # Apply filters
        if endpoint:
            queryset = queryset.filter(endpoint=endpoint)
        
        if service_name:
            queryset = queryset.filter(service_name=service_name)
        
        if start_date:
            try:
                start_dt = timezone.datetime.fromisoformat(start_date.replace('Z', '+00:00'))
                queryset = queryset.filter(minute_bucket__gte=start_dt)
            except ValueError:
                return Response(
                    {'error': 'Invalid start_date format. Use ISO 8601.'},
                    status=status.HTTP_400_BAD_REQUEST
                )
        
        if end_date:
            try:
                end_dt = timezone.datetime.fromisoformat(end_date.replace('Z', '+00:00'))
                queryset = queryset.filter(minute_bucket__lte=end_dt)
            except ValueError:
                return Response(
                    {'error': 'Invalid end_date format. Use ISO 8601.'},
                    status=status.HTTP_400_BAD_REQUEST
                )
        
        if is_anomaly is not None:
            is_anomaly_bool = is_anomaly.lower() in ('true', '1', 'yes')
            queryset = queryset.filter(is_anomaly=is_anomaly_bool)
        
        # Order by most recent
        queryset = queryset.order_by('-minute_bucket')
        
        # Paginate
        paginator = MetricsPagination()
        paginated_queryset = paginator.paginate_queryset(queryset, request)
        
        # Serialize
        serializer = EndpointMetricsSerializer(paginated_queryset, many=True)
        
        # Get paginated response
        response_data = paginator.get_paginated_response(serializer.data).data
        
        # Cache the response
        cache.set(cache_key, response_data, timeout=60)  # 60 seconds
        
        logger.info(
            f"Metrics query executed: {queryset.count()} results, "
            f"cached with key {cache_key[:16]}..."
        )
        
        return Response(response_data)
    
    def _generate_cache_key(self, params):
        """
        Generate cache key from query parameters.
        
        Uses SHA256 hash of sorted parameters for consistent keys.
        """
        # Sort parameters for consistent hashing
        sorted_params = sorted(params.items())
        params_str = json.dumps(sorted_params, sort_keys=True)
        
        # Generate SHA256 hash
        hash_obj = hashlib.sha256(params_str.encode())
        cache_key = f"metrics_list:{hash_obj.hexdigest()}"
        
        return cache_key


class AnomaliesListView(APIView):
    """
    API endpoint for querying anomalous metrics.
    
    GET /api/metrics/anomalies/
    
    Query parameters:
    - endpoint: Filter by endpoint path
    - service_name: Filter by service name
    - start_date: Start of time range (ISO 8601)
    - end_date: End of time range (ISO 8601)
    - page: Page number
    - page_size: Results per page (max 1000)
    
    Caching:
    - Cache key based on query parameters
    - Cache TTL: 60 seconds
    """
    
    def get(self, request):
        """
        Retrieve anomalous metrics with filtering and pagination.
        """
        # Extract query parameters
        endpoint = request.query_params.get('endpoint')
        service_name = request.query_params.get('service_name')
        start_date = request.query_params.get('start_date')
        end_date = request.query_params.get('end_date')
        
        # Generate cache key
        cache_key = self._generate_cache_key(request.query_params)
        
        # Try to get from cache
        cached_data = cache.get(cache_key)
        if cached_data:
            logger.info(f"Cache hit for anomalies query: {cache_key[:16]}...")
            return Response(cached_data)
        
        # Build queryset (only anomalies)
        queryset = EndpointMetrics.objects.filter(is_anomaly=True)
        
        # Apply filters
        if endpoint:
            queryset = queryset.filter(endpoint=endpoint)
        
        if service_name:
            queryset = queryset.filter(service_name=service_name)
        
        if start_date:
            try:
                start_dt = timezone.datetime.fromisoformat(start_date.replace('Z', '+00:00'))
                queryset = queryset.filter(minute_bucket__gte=start_dt)
            except ValueError:
                return Response(
                    {'error': 'Invalid start_date format. Use ISO 8601.'},
                    status=status.HTTP_400_BAD_REQUEST
                )
        
        if end_date:
            try:
                end_dt = timezone.datetime.fromisoformat(end_date.replace('Z', '+00:00'))
                queryset = queryset.filter(minute_bucket__lte=end_dt)
            except ValueError:
                return Response(
                    {'error': 'Invalid end_date format. Use ISO 8601.'},
                    status=status.HTTP_400_BAD_REQUEST
                )
        
        # Order by most recent
        queryset = queryset.order_by('-minute_bucket')
        
        # Paginate
        paginator = MetricsPagination()
        paginated_queryset = paginator.paginate_queryset(queryset, request)
        
        # Serialize with anomaly details
        serializer = AnomalySerializer(paginated_queryset, many=True)
        
        # Get paginated response
        response_data = paginator.get_paginated_response(serializer.data).data
        
        # Cache the response
        cache.set(cache_key, response_data, timeout=60)
        
        logger.info(
            f"Anomalies query executed: {queryset.count()} results, "
            f"cached with key {cache_key[:16]}..."
        )
        
        return Response(response_data)
    
    def _generate_cache_key(self, params):
        """Generate cache key from query parameters."""
        sorted_params = sorted(params.items())
        params_str = json.dumps(sorted_params, sort_keys=True)
        hash_obj = hashlib.sha256(params_str.encode())
        cache_key = f"anomalies_list:{hash_obj.hexdigest()}"
        return cache_key


class MetricsSummaryView(APIView):
    """
    API endpoint for metrics summary statistics.
    
    GET /api/metrics/summary/
    
    Query parameters:
    - endpoint: Filter by endpoint path (optional)
    - service_name: Filter by service name (optional)
    - start_date: Start of time range (ISO 8601, optional)
    - end_date: End of time range (ISO 8601, optional)
    
    Returns:
    - total_requests: Sum of all requests
    - avg_response_time: Average response time
    - max_response_time: Maximum response time
    - min_response_time: Minimum response time
    - avg_error_rate: Average error rate
    - anomaly_count: Number of anomalies
    - time_range: Start and end of queried range
    
    Caching:
    - Cache TTL: 60 seconds
    """
    
    def get(self, request):
        """
        Retrieve summary statistics for metrics.
        """
        # Extract query parameters
        endpoint = request.query_params.get('endpoint')
        service_name = request.query_params.get('service_name')
        start_date = request.query_params.get('start_date')
        end_date = request.query_params.get('end_date')
        
        # Generate cache key
        cache_key = self._generate_cache_key(request.query_params)
        
        # Try to get from cache
        cached_data = cache.get(cache_key)
        if cached_data:
            logger.info(f"Cache hit for summary query: {cache_key[:16]}...")
            return Response(cached_data)
        
        # Build queryset
        queryset = EndpointMetrics.objects.all()
        
        # Apply filters
        if endpoint:
            queryset = queryset.filter(endpoint=endpoint)
        
        if service_name:
            queryset = queryset.filter(service_name=service_name)
        
        if start_date:
            try:
                start_dt = timezone.datetime.fromisoformat(start_date.replace('Z', '+00:00'))
                queryset = queryset.filter(minute_bucket__gte=start_dt)
            except ValueError:
                return Response(
                    {'error': 'Invalid start_date format. Use ISO 8601.'},
                    status=status.HTTP_400_BAD_REQUEST
                )
        else:
            # Default to last 24 hours
            start_dt = timezone.now() - timedelta(hours=24)
            queryset = queryset.filter(minute_bucket__gte=start_dt)
        
        if end_date:
            try:
                end_dt = timezone.datetime.fromisoformat(end_date.replace('Z', '+00:00'))
                queryset = queryset.filter(minute_bucket__lte=end_dt)
            except ValueError:
                return Response(
                    {'error': 'Invalid end_date format. Use ISO 8601.'},
                    status=status.HTTP_400_BAD_REQUEST
                )
        else:
            end_dt = timezone.now()
        
        # Aggregate statistics
        stats = queryset.aggregate(
            total_requests=Sum('request_count'),
            avg_response_time=Avg('avg_response_time'),
            max_response_time=Max('p95_response_time'),
            min_response_time=Min('avg_response_time'),
            avg_error_rate=Avg('error_rate'),
            anomaly_count=Count('id', filter=queryset.filter(is_anomaly=True).query)
        )
        
        # Handle no data case
        if stats['total_requests'] is None:
            stats = {
                'total_requests': 0,
                'avg_response_time': 0.0,
                'max_response_time': 0.0,
                'min_response_time': 0.0,
                'avg_error_rate': 0.0,
                'anomaly_count': 0,
            }
        
        # Add time range
        stats['time_range'] = {
            'start': start_dt.isoformat(),
            'end': end_dt.isoformat(),
        }
        
        # Serialize
        serializer = MetricsSummarySerializer(data=stats)
        serializer.is_valid(raise_exception=True)
        
        response_data = serializer.data
        
        # Cache the response
        cache.set(cache_key, response_data, timeout=60)
        
        logger.info(f"Summary query executed, cached with key {cache_key[:16]}...")
        
        return Response(response_data)
    
    def _generate_cache_key(self, params):
        """Generate cache key from query parameters."""
        sorted_params = sorted(params.items())
        params_str = json.dumps(sorted_params, sort_keys=True)
        hash_obj = hashlib.sha256(params_str.encode())
        cache_key = f"metrics_summary:{hash_obj.hexdigest()}"
        return cache_key
