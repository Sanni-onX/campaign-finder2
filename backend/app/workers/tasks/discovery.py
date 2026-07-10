"""Discovery tasks: seeding, RSS, recrawl scheduling."""
from app.core.db import worker_session
from app.core.logging import get_logger
from app.services.discovery import service
from app.workers.celery_app import celery_app

log = get_logger(__name__)


@celery_app.task(bind=True, max_retries=2, default_retry_delay=120)
def run_discovery(self):
    with worker_session() as session:
        seeded = service.run_seed_discovery(session)
        rss = service.run_rss_discovery(session)
    log.info("discovery_cycle_done", seeded=seeded, rss=rss)
    return {"seeded": seeded, "rss": rss}


@celery_app.task(bind=True, max_retries=2, default_retry_delay=60)
def schedule_recrawls_task(self):
    with worker_session() as session:
        requeued = service.schedule_recrawls(session)
    log.info("recrawls_scheduled", requeued=requeued)
    return requeued
