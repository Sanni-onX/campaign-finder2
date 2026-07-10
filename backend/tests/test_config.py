"""Config normalization tests (Railway/PaaS-style env vars)."""
from app.config import Settings


def test_heroku_style_postgres_url_normalized():
    s = Settings(database_url="postgres://user:pw@host:5432/db")
    assert s.database_url == "postgresql+asyncpg://user:pw@host:5432/db"


def test_plain_postgresql_url_gets_asyncpg_driver():
    s = Settings(database_url="postgresql://user:pw@host:5432/db")
    assert s.database_url.startswith("postgresql+asyncpg://")


def test_sslmode_stripped_for_asyncpg():
    s = Settings(database_url="postgres://u:p@host/db?sslmode=require&connect_timeout=5")
    assert "sslmode" not in s.database_url
    assert "connect_timeout=5" in s.database_url


def test_sync_url_derived_when_unset():
    s = Settings(database_url="postgres://user:pw@host:5432/db", sync_database_url="")
    assert s.sync_database_url == "postgresql+psycopg://user:pw@host:5432/db"


def test_explicit_sync_url_preserved():
    s = Settings(sync_database_url="postgresql+psycopg://other:cred@elsewhere/db2")
    assert s.sync_database_url == "postgresql+psycopg://other:cred@elsewhere/db2"


def test_explicit_dialect_url_untouched():
    url = "postgresql+asyncpg://campaign:campaign@postgres:5432/campaigns"
    s = Settings(database_url=url)
    assert s.database_url == url


def test_celery_falls_back_to_redis():
    s = Settings(redis_url="redis://r:6379/0", celery_broker_url="", celery_result_backend="")
    assert s.broker_url == "redis://r:6379/0"
    assert s.result_backend_url == "redis://r:6379/0"


def test_explicit_amqp_broker_wins():
    s = Settings(celery_broker_url="amqp://c:c@rabbitmq:5672//")
    assert s.broker_url == "amqp://c:c@rabbitmq:5672//"
