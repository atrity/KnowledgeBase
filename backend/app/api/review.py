from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, select
from app.db import get_session
from app.core.deps import get_current_user, require_roles
from app.models.user import User
from app.models.page import Page, PageVersion
from app.schemas.review import RejectRequest, EditRejectRequest, EditPublishRequest
from app.api.settings import get_trusted_iframe_hosts
from app.services.sanitize import sanitize_html

router = APIRouter(prefix="/review", tags=["review"])


def _enrich(session: Session, version: PageVersion) -> dict:
    page = session.get(Page, version.page_id)
    author = session.get(User, version.author_id)
    return {
        "id": version.id,
        "page_id": version.page_id,
        "page_title": page.title if page else None,
        "page_slug": page.slug if page else None,
        "content_html": version.content_html,
        "author_email": author.email if author else None,
        "submitted_at": version.submitted_at,
        "status": version.status,
    }


@router.get("/queue")
def review_queue(
    session: Session = Depends(get_session),
    reviewer: User = Depends(get_current_user),
    _: None = Depends(require_roles("reviewer", "admin")),
):
    versions = session.exec(
        select(PageVersion)
        .where(PageVersion.status == "pending_review")
        .where(PageVersion.author_id != reviewer.id)
    ).all()
    return {"queue": [_enrich(session, v) for v in versions]}


def _get_reviewable_version(session: Session, version_id: int, reviewer: User) -> PageVersion:
    version = session.get(PageVersion, version_id)
    if not version or version.status != "pending_review":
        raise HTTPException(status_code=404, detail="No pending version found")
    if version.author_id == reviewer.id:
        raise HTTPException(status_code=403, detail="Cannot review your own submission")
    return version


@router.get("/{version_id}")
def get_review_detail(
    version_id: int,
    session: Session = Depends(get_session),
    reviewer: User = Depends(get_current_user),
    _: None = Depends(require_roles("reviewer", "admin")),
):
    version = _get_reviewable_version(session, version_id, reviewer)
    return {"version": _enrich(session, version)}


@router.post("/{version_id}/reject")
def reject(
    version_id: int,
    payload: RejectRequest,
    session: Session = Depends(get_session),
    reviewer: User = Depends(get_current_user),
    _: None = Depends(require_roles("reviewer", "admin")),
):
    version = _get_reviewable_version(session, version_id, reviewer)
    version.status = "rejected"
    version.reviewer_id = reviewer.id
    version.reviewer_comment = payload.comment
    version.reviewed_at = datetime.now(timezone.utc)
    session.add(version)
    session.commit()
    session.refresh(version)
    return {"version": version}


@router.post("/{version_id}/edit-reject")
def edit_reject(
    version_id: int,
    payload: EditRejectRequest,
    session: Session = Depends(get_session),
    reviewer: User = Depends(get_current_user),
    _: None = Depends(require_roles("reviewer", "admin")),
):
    version = _get_reviewable_version(session, version_id, reviewer)
    version.content_html = sanitize_html(payload.content_html, extra_iframe_hosts=get_trusted_iframe_hosts(session))
    version.status = "rejected"
    version.reviewer_id = reviewer.id
    version.reviewer_comment = payload.comment
    version.reviewed_at = datetime.now(timezone.utc)
    session.add(version)
    session.commit()
    session.refresh(version)
    return {"version": version}


def _promote_to_published(session: Session, version: PageVersion) -> None:
    prior_published = session.exec(
        select(PageVersion)
        .where(PageVersion.page_id == version.page_id)
        .where(PageVersion.status == "published")
    ).first()
    if prior_published:
        prior_published.status = "superseded"
        session.add(prior_published)
    version.status = "published"


@router.post("/{version_id}/edit-publish")
def edit_publish(
    version_id: int,
    payload: EditPublishRequest,
    session: Session = Depends(get_session),
    reviewer: User = Depends(get_current_user),
    _: None = Depends(require_roles("reviewer", "admin")),
):
    version = _get_reviewable_version(session, version_id, reviewer)
    if payload.content_html is not None:
        version.content_html = sanitize_html(payload.content_html, extra_iframe_hosts=get_trusted_iframe_hosts(session))
    version.reviewer_id = reviewer.id
    version.reviewed_at = datetime.now(timezone.utc)
    _promote_to_published(session, version)
    session.add(version)
    session.commit()
    session.refresh(version)
    return {"version": version}
