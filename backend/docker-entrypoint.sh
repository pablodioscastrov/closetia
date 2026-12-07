#!/bin/sh
set -e
echo "Aplicando migraciones..."
alembic upgrade head
echo "Cargando datos semilla..."
python -m app.seed
exec "$@"
