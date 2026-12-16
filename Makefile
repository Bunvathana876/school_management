.PHONY: dev test-backend test-integration test-frontend test-e2e graph

dev:
	./scripts/dev.sh

test-backend:
	frontend/scripts/test_backend.sh

test-integration:
	cd frontend && .venv/bin/python -B -m pytest -q -p no:cacheprovider integration/tests

test-frontend:
	cd frontend/web && npm run typecheck && npm run lint && npm run build

test-e2e:
	cd frontend/web && npm run test:e2e

graph:
	graphify update .
