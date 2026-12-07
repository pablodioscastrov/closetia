.PHONY: up down logs demo test test-backend test-ia lint apk carga observabilidad

up:            ## Levanta todo el sistema
	docker compose up --build -d
	@echo "API: http://localhost:8000/docs"

down:
	docker compose down

logs:
	docker compose logs -f api ia

demo:          ## Crea el usuario demo@closetia.co con prendas, usos y un viaje
	python scripts/cargar_demo.py

test: test-backend test-ia

test-backend:
	cd backend && pytest --cov=app --cov-report=term-missing

test-ia:
	cd ai-service && pytest

lint:
	cd backend && ruff check . && cd ../ai-service && ruff check .

apk:           ## Genera el APK de release (requiere Flutter)
	cd mobile && flutter pub get && flutter build apk --release --dart-define=API_URL=$${API_URL:-http://10.0.2.2:8000}

carga:         ## Prueba de carga con k6 (requiere make up y make demo)
	docker run --rm -i --network host -v "$$PWD/tests/carga:/carga" grafana/k6 run /carga/closetia.k6.js

observabilidad: ## Levanta Prometheus (9090) y Grafana (3000) junto al sistema
	docker compose --profile observabilidad up -d
