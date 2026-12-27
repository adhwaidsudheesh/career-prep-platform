from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes import analysis, auth, health, interview, jobs, oa, profile, progress, roadmaps, shortlist
from app.core.config import get_settings
from app.db.database import SessionLocal, init_db
from app.services.code_runner import seed_oa_problems

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)
settings = get_settings()


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings.validate_production_secrets()
    init_db()
    db = SessionLocal()
    try:
        seed_oa_problems(db, settings.oa_problems_path)
    finally:
        db.close()
    yield


app = FastAPI(title=settings.app_name, version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

prefix = settings.api_prefix
app.include_router(health.router, prefix=prefix)
app.include_router(auth.router, prefix=prefix)
app.include_router(profile.router, prefix=prefix)
app.include_router(analysis.router, prefix=prefix)
app.include_router(jobs.router, prefix=prefix)
app.include_router(shortlist.router, prefix=prefix)
app.include_router(interview.router, prefix=prefix)
app.include_router(oa.router, prefix=prefix)
app.include_router(roadmaps.router, prefix=prefix)
app.include_router(progress.router, prefix=prefix)


@app.exception_handler(Exception)
async def unhandled_exception_handler(_: Request, exc: Exception):
    logger.exception("Unhandled error: %s", exc)
    return JSONResponse(status_code=500, content={"detail": "Unexpected server error. Please retry."})
