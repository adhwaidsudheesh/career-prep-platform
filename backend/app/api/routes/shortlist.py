from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.db.database import get_db
from app.models.db_models import Job, Shortlist, User
from app.models.schemas import JobItem, ShortlistCreateRequest, ShortlistItem, ShortlistUpdateRequest
from app.services.job_matcher import job_to_dict

router = APIRouter(prefix="/shortlist", tags=["shortlist"])


def _to_item(row: Shortlist) -> ShortlistItem:
    sl_map = {row.job_id: (row.id, row.status)}
    return ShortlistItem(
        id=row.id,
        job_id=row.job_id,
        status=row.status,
        created_at=row.created_at,
        job=JobItem(**job_to_dict(row.job, sl_map)),
    )


@router.get("", response_model=list[ShortlistItem])
def list_shortlist(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ShortlistItem]:
    rows = (
        db.query(Shortlist)
        .filter(Shortlist.user_id == current_user.id)
        .order_by(Shortlist.created_at.desc())
        .all()
    )
    return [_to_item(row) for row in rows if row.job is not None]


@router.post("", response_model=ShortlistItem, status_code=status.HTTP_201_CREATED)
def add_to_shortlist(
    payload: ShortlistCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ShortlistItem:
    job = db.query(Job).filter(Job.id == payload.job_id).first()
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found.")
    existing = (
        db.query(Shortlist)
        .filter(Shortlist.user_id == current_user.id, Shortlist.job_id == payload.job_id)
        .first()
    )
    if existing:
        existing.status = payload.status
        db.commit()
        db.refresh(existing)
        return _to_item(existing)
    row = Shortlist(user_id=current_user.id, job_id=payload.job_id, status=payload.status)
    db.add(row)
    db.commit()
    db.refresh(row)
    return _to_item(row)


@router.patch("/{shortlist_id}", response_model=ShortlistItem)
def update_shortlist_status(
    shortlist_id: int,
    payload: ShortlistUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ShortlistItem:
    row = (
        db.query(Shortlist)
        .filter(Shortlist.id == shortlist_id, Shortlist.user_id == current_user.id)
        .first()
    )
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Shortlist entry not found.")
    row.status = payload.status
    db.commit()
    db.refresh(row)
    return _to_item(row)


@router.delete("/{shortlist_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_shortlist(
    shortlist_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    row = (
        db.query(Shortlist)
        .filter(Shortlist.id == shortlist_id, Shortlist.user_id == current_user.id)
        .first()
    )
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Shortlist entry not found.")
    db.delete(row)
    db.commit()
