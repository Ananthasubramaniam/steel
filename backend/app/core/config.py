from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application configuration loaded from environment variables."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "Steel API"
    app_env: str = "development"
    api_v1_prefix: str = "/api/v1"
    database_url: str = "sqlite:///./steel.db"
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"
    upload_dir: str = "./uploads"
    public_base_url: str = "http://localhost:3000"

    # Document storage
    # - local: store files under upload_dir (dev/default)
    # - s3: store files in S3-compatible object storage (production/persistent)
    storage_backend: str = "local"
    s3_bucket: str | None = None
    s3_region: str | None = None
    s3_endpoint_url: str | None = None
    s3_access_key_id: str | None = None
    s3_secret_access_key: str | None = None
    s3_prefix: str = ""

    # Auth (prototype defaults; override in .env for real deployments)
    secret_key: str = "change-me-in-env-steel-prototype-secret"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60 * 12

    # Demo seed credentials (used only when seeding / first-run bootstrap)
    seed_admin_email: str = "admin@tbi.com"
    seed_admin_password: str = "Admin@123"
    seed_customer_email: str = "buyer@acme.com"
    seed_customer_password: str = "Customer@123"

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


settings = Settings()
