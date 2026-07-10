"""Celery application: queues, routing, beat schedule.

Queues:
    discovery - seed/RSS/recrawl scheduling (light, frequent)
    crawl     - page fetching (network bound, high concurrency)
    process   - clean -> rules -> regex -> detect (CPU bound)
    llm       - LLM extraction (rate/budget limited)
    notify    - notification dispatch
"""
from celery import Celery
from celery.schedules import crontab

from app.config import get_settings
from app.core.logging import setup_logging

setup_logging()
settings = get_settings()

celery_app = Celery(
    "campaign_intel",
    broker=settings.broker_url,      # RabbitMQ locally; falls back to Redis on PaaS
    backend=settings.result_backend_url,
    include=[
        "app.workers.tasks.discovery",
        "app.workers.tasks.crawl",
        "app.workers.tasks.process",
        "app.workers.tasks.notify",
    ],
)

celery_app.conf.update(
    task_acks_late=True,                    # checkpointing: re-deliver on worker crash
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,           # fair scheduling for long tasks
    task_time_limit=300,
    task_soft_time_limit=240,
    result_expires=3600,
    broker_connection_retry_on_startup=True,
    task_routes={
        "app.workers.tasks.discovery.*": {"queue": "discovery"},
        "app.workers.tasks.crawl.*": {"queue": "crawl"},
        "app.workers.tasks.process.process_page": {"queue": "process"},
        "app.workers.tasks.process.llm_extract_page": {"queue": "llm"},
        "app.workers.tasks.notify.*": {"queue": "notify"},
    },
    task_annotations={
        # global politeness valve on LLM calls, independent of the budget
        "app.workers.tasks.process.llm_extract_page": {"rate_limit": "30/m"},
    },
    beat_schedule={
        "seed-discovery-hourly": {
            "task": "app.workers.tasks.discovery.run_discovery",
            "schedule": crontab(minute=5),
        },
        "schedule-recrawls": {
            "task": "app.workers.tasks.discovery.schedule_recrawls_task",
            "schedule": crontab(minute="*/30"),
        },
        "drain-frontier": {
            "task": "app.workers.tasks.crawl.drain_frontier",
            "schedule": 60.0,  # every minute, pops a batch and fans out crawl tasks
        },
        "dispatch-notifications": {
            "task": "app.workers.tasks.notify.dispatch_notifications",
            "schedule": 30.0,
        },
        "expire-campaigns-daily": {
            "task": "app.workers.tasks.notify.expire_and_alert_ending",
            "schedule": crontab(hour=6, minute=0),
        },
    },
)
