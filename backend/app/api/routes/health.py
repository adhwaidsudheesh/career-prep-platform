from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.db.database import get_db
from app.models.db_models import Job
from app.models.schemas import HealthResponse
from app.services.skill_extractor import SkillExtractor

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
def health(db: Session = Depends(get_db), settings: Settings = Depends(get_settings)) -> HealthResponse:
    active_jobs = db.query(Job).filter(Job.active.is_(True)).count()
    skills_count = len(SkillExtractor(settings.skill_kb_path).skills)
    return HealthResponse(
        status="ok",
        app_env=settings.app_env,
        active_jobs=active_jobs,
        skills_kb_count=skills_count,
        enable_code_runner=settings.enable_code_runner,
        services={
            "database": "ok",
            "embedding_provider": settings.embedding_provider,
            "llm_provider": settings.llm_provider,
            "vector_store": settings.vector_store_provider,
        },
    )
