from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_nombre: str = "ClosetIA API"
    entorno: str = "desarrollo"  # desarrollo | pruebas | produccion
    database_url: str = "postgresql+psycopg2://closetia:closetia@localhost:5432/closetia"

    jwt_secreto: str = "cambia-este-secreto-en-produccion"
    jwt_algoritmo: str = "HS256"
    access_minutos: int = 30
    refresh_dias: int = 30

    # Almacenamiento de imágenes: "local" (carpeta) o "s3" (MinIO / AWS S3)
    storage_backend: str = "local"
    storage_dir: str = "./media"
    s3_endpoint: str | None = None
    s3_access_key: str | None = None
    s3_secret_key: str | None = None
    s3_bucket: str = "closetia"
    s3_region: str = "us-east-1"

    ai_service_url: str = "http://localhost:8001"
    ai_timeout_s: float = 20.0
    redis_url: str | None = None

    cors_origenes: str = "*"
    max_imagen_mb: int = 10
    limite_login_por_minuto: int = 10

    clima_url: str = "https://api.open-meteo.com/v1/forecast"
    geocoding_url: str = "https://geocoding-api.open-meteo.com/v1/search"
    clima_activado: bool = True


@lru_cache
def get_settings() -> Settings:
    return Settings()
