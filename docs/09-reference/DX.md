# Developer Experience (DX)

## 1. Hot-Reload Configurations
- **Backend API**: Runs locally using uvicorn with reload enabled:
  `uvicorn backend.main:app --reload --port 8000`
- **Frontend SPA**: Runs using Vite hot-reloading:
  `npm run dev`

## 2. Development Automation (Makefile)
The repository contains a `Makefile` in the root folder with standard shortcuts:

```make
dev:
	docker compose up -d postgres redis qdrant temporal
	cd backend && uvicorn backend.main:app --reload

test:
	cd backend && python -m pytest tests/

lint:
	black .
	ruff check . --fix
```
