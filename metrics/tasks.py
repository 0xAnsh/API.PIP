"""
Celery tasks for metrics aggregation.

Tasks:
- aggregate_metrics: Runs every minute to aggregate logs
"""

from celery import shared_task
from django.utils import timezone
import logging
from .services import MetricsAggregationService

logger = logging.getLogger(__name__)


@shared_task(
    name='metrics.tasks.aggregate_metrics',
    bind=True,
    max_retries=3,
    default_retry_delay=30,
)
def aggregate_metrics(self):
    """
    Aggregate API logs into metrics for the last completed minute.
    
    This task runs every minute via Celery Beat.
    
    Returns:
        dict: Summary of aggregation results
    """
    try:
        logger.info("Starting metrics aggregation task")
        
        result = MetricsAggregationService.aggregate_last_minute()
        
        if result['status'] == 'success':
            logger.info(
                f"Metrics aggregation successful: {result['metrics_created']} metrics created"
            )
        else:
            logger.error(f"Metrics aggregation failed: {result.get('error')}")
        
        return result
    
    except Exception as exc:
        logger.error(f"Error in aggregate_metrics task: {exc}", exc_info=True)
        
        # Retry the task
        raise self.retry(exc=exc)
