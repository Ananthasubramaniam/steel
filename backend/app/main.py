from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import api_router
from app.core.config import settings


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Schema authority:
    # - Local/dev SQLite: auto-create tables for convenience.
    # - PostgreSQL (production/staging): Alembic migrations are the schema authority.
    from app import models  # noqa: F401
    from app.core.db import Base, DATABASE_URL, SessionLocal, engine
    from app.services import auth as auth_service

    if DATABASE_URL.startswith("sqlite"):
        Base.metadata.create_all(bind=engine)

    # Idempotent demo account seed; never alters existing business records.
    with SessionLocal() as db:
        auth_service.seed_demo_users(db)
    yield


def create_app() -> FastAPI:
    app = FastAPI(title=settings.app_name, lifespan=lifespan)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(api_router, prefix=settings.api_v1_prefix)
    return app


app = create_app()