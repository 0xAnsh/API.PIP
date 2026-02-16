"""
Serializers for metrics API.

Provides serialization for EndpointMetrics model with filtering support.
"""

from rest_framework import serializers
from .models import EndpointMetrics
from django.utils import timezone


class EndpointMetricsSerializer(serializers.ModelSerializer):
    """
    Serializer for EndpointMetrics model.
    
    Provides read-only access to aggregated metrics.
    """
    
    # Format datetime fields
    minute_bucket = serializers.DateTimeField(
        format='%Y-%m-%dT%H:%M:%SZ',
        read_only=True
    )
    
    created_at = serializers.DateTimeField(
        format='%Y-%m-%dT%H:%M:%SZ',
        read_only=True
    )
    
    class Meta:
        model = EndpointMetrics
        fields = [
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
        read_only_fields = fields  # All fields are read-only
    
    def to_representation(self, instance):
        """
        Customize representation to format floats.
        """
        data = super().to_representation(instance)
        
        # Format float fields to 2 decimal places
        if data.get('avg_response_time') is not None:
            data['avg_response_time'] = round(data['avg_response_time'], 2)
        
        if data.get('p95_response_time') is not None:
            data['p95_response_time'] = round(data['p95_response_time'], 2)
        
        if data.get('error_rate') is not None:
            data['error_rate'] = round(data['error_rate'], 2)
        
        return data


class MetricsSummarySerializer(serializers.Serializer):
    """
    Serializer for metrics summary statistics.
    
    Provides aggregated statistics across multiple metrics.
    """
    
    total_requests = serializers.IntegerField()
    avg_response_time = serializers.FloatField()
    max_response_time = serializers.FloatField()
    min_response_time = serializers.FloatField()
    avg_error_rate = serializers.FloatField()
    anomaly_count = serializers.IntegerField()
    time_range = serializers.DictField()
    
    def to_representation(self, instance):
        """Format float fields."""
        data = super().to_representation(instance)
        
        # Format floats to 2 decimal places
        for field in ['avg_response_time', 'max_response_time', 'min_response_time', 'avg_error_rate']:
            if data.get(field) is not None:
                data[field] = round(data[field], 2)
        
        return data


class AnomalySerializer(EndpointMetricsSerializer):
    """
    Serializer for anomalous metrics.
    
    Extends EndpointMetricsSerializer with anomaly-specific fields.
    """
    
    anomaly_reason = serializers.SerializerMethodField()
    
    class Meta(EndpointMetricsSerializer.Meta):
        fields = EndpointMetricsSerializer.Meta.fields + ['anomaly_reason']
    
    def get_anomaly_reason(self, obj):
        """
        Determine why this metric was flagged as an anomaly.
        """
        reasons = []
        
        # Check error rate
        if obj.error_rate > 10.0:
            reasons.append(f"High error rate: {obj.error_rate:.2f}%")
        
        # Check P95 response time
        if obj.p95_response_time and obj.p95_response_time > 2000.0:
            reasons.append(f"Slow P95 response time: {obj.p95_response_time:.2f}ms")
        
        return reasons if reasons else ["Unknown"]
