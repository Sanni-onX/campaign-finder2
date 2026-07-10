"""One-shot: seed platforms/sources and fill the frontier. `make seed`"""
from app.core.db import worker_session
from app.core.logging import setup_logging
from app.services.discovery.service import run_seed_discovery


def main() -> None:
    setup_logging()
    with worker_session() as session:
        pushed = run_seed_discovery(session)
    print(f"Seeded frontier with {pushed} URLs")


if __name__ == "__main__":
    main()
