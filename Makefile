.PHONY: up down build logs test lint fmt seed crawl-once psql clean

up:            ## Start the full stack
	docker compose up -d --build

down:          ## Stop the stack
	docker compose down

build:         ## Rebuild images
	docker compose build

logs:          ## Tail logs
	docker compose logs -f --tail=100

test:          ## Run backend tests
	cd backend && python -m pytest tests -v

lint:          ## Lint backend
	cd backend && python -m ruff check app tests

fmt:           ## Format backend
	cd backend && python -m ruff format app tests

seed:          ## Seed discovery sources into the running stack
	docker compose exec api python -m app.scripts.seed

crawl-once:    ## Trigger one discovery + crawl cycle immediately
	docker compose exec api python -m app.scripts.trigger_crawl

psql:          ## Open a psql shell
	docker compose exec postgres psql -U campaign -d campaigns

clean:         ## Remove containers and volumes (DESTROYS DATA)
	docker compose down -v
