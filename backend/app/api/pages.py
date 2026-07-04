from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, select
from app.db import get_session
from app.core.deps import get_current_user, require_roles
from app.models.user import User
from app.models.page import Page, PageVersion
from app.schemas.page import CreatePageRequest, UpdateDraftRequest
from app.services.sanitize import sanitize_html

router = APIRouter(prefix="/pages", tags=["pages"])


def _active_draft(session: Session, page_id: int) -> PageVersion | None:
    return session.exec(
        select(PageVersion)
        .where(PageVersion.page_id == page_id)
        .where(PageVersion.status.in_(["draft", "pending_review", "rejected"]))
        .order_by(PageVersion.version_number.desc())
    ).first()


@router.post("", status_code=201)
def create_page(
    payload: CreatePageRequest,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
    _: None = Depends(require_roles("editor", "reviewer", "admin")),
):
    existing = session.exec(select(Page).where(Page.slug == payload.slug)).first()
    if existing:
        raise HTTPException(status_code=409, detail="Slug already exists")
    page = Page(
        slug=payload.slug,
        title=payload.title,
        parent_id=payload.parent_id,
        tags=payload.tags,
        created_by=user.id,
        meta_title=payload.meta_title,
        meta_description=payload.meta_description,
    )
    session.add(page)
    session.commit()
    session.refresh(page)

    version = PageVersion(
        page_id=page.id,
        content_html=sanitize_html(payload.content_html),
        status="draft",
        author_id=user.id,
        version_number=1,
    )
    session.add(version)
    session.commit()
    session.refresh(version)
    session.refresh(page)
    return {"page": page, "version": version}


@router.put("/{page_id}/draft")
def update_draft(
    page_id: int,
    payload: UpdateDraftRequest,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
    _: None = Depends(require_roles("editor", "reviewer", "admin")),
):
    draft = _active_draft(session, page_id)
    if not draft or draft.author_id != user.id:
        raise HTTPException(status_code=404, detail="No editable draft found for this page")
    if draft.status not in ("draft", "rejected"):
        raise HTTPException(status_code=409, detail="Draft is not editable in its current status")
    draft.content_html = sanitize_html(payload.content_html)
    draft.status = "draft"
    session.add(draft)
    session.commit()
    session.refresh(draft)
    return {"version": draft}


@router.post("/{page_id}/submit")
def submit_for_review(
    page_id: int,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
    _: None = Depends(require_roles("editor", "reviewer", "admin")),
):
    draft = _active_draft(session, page_id)
    if not draft or draft.author_id != user.id or draft.status not in ("draft", "rejected"):
        raise HTTPException(status_code=409, detail="No submittable draft found")
    draft.status = "pending_review"
    session.add(draft)
    session.commit()
    session.refresh(draft)
    return {"version": draft}
