"""One-shot: trigger a full discovery + frontier-drain cycle. `make crawl-once`"""
from app.workers.tasks.crawl import drain_frontier
from app.workers.tasks.discovery import run_discovery


def main() -> None:
    run_discovery.delay()
    drain_frontier.delay()
    print("Discovery and frontier-drain tasks queued")


if __name__ == "__main__":
    main()
