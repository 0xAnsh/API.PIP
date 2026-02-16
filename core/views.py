"""
Health check view for monitoring and load balancers.
"""

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.db import connection
from django.core.cache import cache
from django.utils import timezone
import logging

logger = logging.getLogger(__name__)


class HealthCheckView(APIView):
    """
    Health check endpoint for monitoring and load balancers.
    
    Checks:
    - Database connectivity
    - Redis connectivity
    - Recent aggregation task execution (if metrics app is available)
    
    Returns:
    - 200 OK: Healthy or degraded (non-critical issues)
    - 503 Service Unavailable: Unhealthy (critical service down)
    """
    
    # Public endpoint - no authentication required
    authentication_classes = []
    permission_classes = []
    
    def get(self, request):
        """
        Perform health checks and return status.
        """
        health_status = {
            'status': 'healthy',
            'timestamp': timezone.now().isoformat(),
            'checks': {}
        }
        
        # Check database with active connection test
        try:
            connection.ensure_connection()
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
                result = cursor.fetchone()
                if result and result[0] == 1:
                    health_status['checks']['database'] = 'ok'
                else:
                    raise Exception("Unexpected query result")
        except Exception as e:
            health_status['status'] = 'unhealthy'
            health_status['checks']['database'] = f'error: {str(e)}'
            logger.error(f"Database health check failed: {e}")
        
        # Check Redis with ping
        try:
            # Set and get test value
            cache.set('health_check', 'ok', 10)
            result = cache.get('health_check')
            if result == 'ok':
                # Additional ping test if using django-redis
                try:
                    from django_redis import get_redis_connection
                    redis_conn = get_redis_connection("default")
                    redis_conn.ping()
                except ImportError:
                    # django-redis not installed, basic cache test is sufficient
                    pass
                health_status['checks']['redis'] = 'ok'
            else:
                raise Exception("Cache value mismatch")
        except Exception as e:
            health_status['status'] = 'unhealthy'
            health_status['checks']['redis'] = f'error: {str(e)}'
            logger.error(f"Redis health check failed: {e}")
        
        # Check last aggregation (if metrics app is available)
        try:
            from metrics.models import EndpointMetrics
            from datetime import timedelta
            
            recent_metric = EndpointMetrics.objects.order_by('-created_at').first()
            if recent_metric:
                time_since_last = timezone.now() - recent_metric.created_at
                if time_since_last < timedelta(minutes=5):
                    health_status['checks']['aggregation'] = 'ok'
                    health_status['checks']['last_aggregation'] = recent_metric.created_at.isoformat()
                else:
                    # Degraded but not critical
                    health_status['status'] = 'degraded'
                    health_status['checks']['aggregation'] = 'stale'
                    health_status['checks']['last_aggregation'] = recent_metric.created_at.isoformat()
            else:
                health_status['checks']['aggregation'] = 'no_data'
        except ImportError:
            # Metrics app not yet available (Phase 1)
            health_status['checks']['aggregation'] = 'not_configured'
        except Exception as e:
            health_status['checks']['aggregation'] = f'error: {str(e)}'
            logger.error(f"Aggregation health check failed: {e}")
        
        # Determine HTTP status code based on critical services
        if health_status['status'] == 'healthy':
            return Response(health_status, status=status.HTTP_200_OK)
        elif health_status['status'] == 'degraded':
            # Degraded but still operational
            return Response(health_status, status=status.HTTP_200_OK)
        else:
            # Critical service down (database or Redis)
            return Response(health_status, status=status.HTTP_503_SERVICE_UNAVAILABLE)
