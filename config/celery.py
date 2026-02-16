"""
Celery configuration for API Performance Intelligence Platform.

This module configures Celery for background task processing.
"""

import os
from celery import Celery
from celery.schedules import crontab

# Set default Django settings module
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings.development')

# Create Celery app
app = Celery('api_monitor')

# Load configuration from Django settings with CELERY_ prefix
app.config_from_object('django.conf:settings', namespace='CELERY')

# Auto-discover tasks from all installed apps
app.autodiscover_tasks()

# Celery Beat schedule for periodic tasks
app.conf.beat_schedule = {
    # Aggregate metrics every minute
    'aggregate-metrics-every-minute': {
        'task': 'metrics.tasks.aggregate_metrics',
        'schedule': 60.0,  # Every 60 seconds
        'options': {
            'expires': 50.0,  # Expire if not executed within 50 seconds
        }
    },
    # Cleanup old logs daily at 2 AM
    'cleanup-old-logs-daily': {
        'task': 'logs.tasks.cleanup_old_logs',
        'schedule': crontab(hour=2, minute=0),  # 2:00 AM every day
        'options': {
            'expires': 3600,  # Expire after 1 hour
        }
    },
}

# Celery configuration
app.conf.update(
    # Task settings
    task_serializer='json',
    accept_content=['json'],
    result_serializer='json',
    timezone='UTC',
    enable_utc=True,
    
    # Task execution settings
    task_track_started=True,
    task_time_limit=300,  # 5 minutes hard limit
    task_soft_time_limit=240,  # 4 minutes soft limit
    
    # Result backend settings
    result_expires=3600,  # Results expire after 1 hour
    result_backend_transport_options={
        'master_name': 'mymaster',
    },
    
    # Worker settings
    worker_prefetch_multiplier=4,
    worker_max_tasks_per_child=1000,  # Restart worker after 1000 tasks
    
    # Broker settings
    broker_connection_retry_on_startup=True,
)


@app.task(bind=True, ignore_result=True)
def debug_task(self):
    """Debug task for testing Celery setup."""
    print(f'Request: {self.request!r}')
