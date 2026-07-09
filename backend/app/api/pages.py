from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_, text
from sqlmodel import Session, select
from app.db import get_session
from app.core.deps import get_current_user, require_roles, get_user_roles
from app.models.user import User
from app.models.page import Page, PageVersion
from app.models.analytics import PageViewEvent, FailedSearchQuery, Rating
from app.schemas.page import CreatePageRequest, UpdateDraftRequest, UpdatePageDetailsRequest
from app.schemas.analytics import RatingRequest
from app.api.settings import get_trusted_iframe_hosts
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
        content_html=sanitize_html(payload.content_html, extra_iframe_hosts=get_trusted_iframe_hosts(session)),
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
    roles = get_user_roles(session, user.id)
    if not draft or (draft.author_id != user.id and not ({"admin", "reviewer"} & roles)):
        raise HTTPException(status_code=404, detail="No editable draft found for this page")
    if draft.status not in ("draft", "rejected"):
        raise HTTPException(status_code=409, detail="Draft is not editable in its current status")
    draft.content_html = sanitize_html(payload.content_html, extra_iframe_hosts=get_trusted_iframe_hosts(session))
    draft.status = "draft"
    session.add(draft)
    session.commit()
    session.refresh(draft)
    return {"version": draft}


@router.put("/{page_id}")
def update_page_details(
    page_id: int,
    payload: UpdatePageDetailsRequest,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
    _: None = Depends(require_roles("editor", "reviewer", "admin")),
):
    page = session.get(Page, page_id)
    roles = get_user_roles(session, user.id)
    if not page or (page.created_by != user.id and not ({"admin", "reviewer"} & roles)):
        raise HTTPException(status_code=404, detail="Page not found")
    if payload.slug != page.slug:
        existing = session.exec(select(Page).where(Page.slug == payload.slug)).first()
        if existing and existing.id != page.id:
            raise HTTPException(status_code=409, detail="Slug already exists")
    if payload.parent_id is not None:
        ancestor_id = payload.parent_id
        seen: set[int] = set()
        while ancestor_id is not None:
            if ancestor_id == page.id:
                raise HTTPException(status_code=400, detail="A page cannot be its own ancestor")
            if ancestor_id in seen:
                break
            seen.add(ancestor_id)
            ancestor = session.get(Page, ancestor_id)
            ancestor_id = ancestor.parent_id if ancestor else None
    page.title = payload.title
    page.slug = payload.slug
    page.parent_id = payload.parent_id
    page.meta_title = payload.meta_title
    page.meta_description = payload.meta_description
    session.add(page)
    session.commit()
    session.refresh(page)
    return {"page": page}


@router.post("/{page_id}/submit")
def submit_for_review(
    page_id: int,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
    _: None = Depends(require_roles("editor", "reviewer", "admin")),
):
    draft = _active_draft(session, page_id)
    roles = get_user_roles(session, user.id)
    if not draft or (draft.author_id != user.id and not ({"admin", "reviewer"} & roles)) or draft.status not in ("draft", "rejected"):
        raise HTTPException(status_code=409, detail="No submittable draft found")
    draft.status = "pending_review"
    draft.submitted_at = datetime.now(timezone.utc)
    session.add(draft)
    session.commit()
    session.refresh(draft)
    return {"version": draft}


def _published_version(session: Session, page_id: int) -> PageVersion | None:
    return session.exec(
        select(PageVersion).where(PageVersion.page_id == page_id).where(PageVersion.status == "published")
    ).first()


@router.get("")
def list_published_pages(tag: str | None = Query(default=None), session: Session = Depends(get_session)):
    query = select(Page)
    pages = session.exec(query).all()
    result = []
    for page in pages:
        if tag and tag not in page.tags:
            continue
        if _published_version(session, page.id) is not None:
            result.append(page)
    return {"pages": result}


@router.get("/all")
def list_all_pages(
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
    _: None = Depends(require_roles("editor", "reviewer", "admin")),
):
    pages = session.exec(select(Page)).all()
    result = []
    for page in pages:
        published = _published_version(session, page.id)
        if published is not None:
            status = "published"
        else:
            active = _active_draft(session, page.id)
            status = active.status if active is not None else "no_content"
        result.append(
            {
                "id": page.id,
                "slug": page.slug,
                "title": page.title,
                "parent_id": page.parent_id,
                "status": status,
                "meta_title": page.meta_title,
                "meta_description": page.meta_description,
            },
        )
    return {"pages": result}


@router.get("/mine")
def list_my_pages(
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
    _: None = Depends(require_roles("editor", "reviewer", "admin")),
):
    pages = session.exec(select(Page).where(Page.created_by == user.id)).all()
    result = []
    for page in pages:
        published = _published_version(session, page.id)
        if published is not None:
            status = "published"
        else:
            active = _active_draft(session, page.id)
            status = active.status if active is not None else "no_content"
        result.append(
            {
                "id": page.id,
                "slug": page.slug,
                "title": page.title,
                "parent_id": page.parent_id,
                "status": status,
                "meta_title": page.meta_title,
                "meta_description": page.meta_description,
            },
        )
    return {"pages": result}


@router.get("/search")
def search_pages(q: str = Query(...), session: Session = Depends(get_session)):
    rows = session.exec(
        text(
            """
            SELECT p.id FROM pages p
            JOIN page_versions pv ON pv.page_id = p.id AND pv.status = 'published'
            WHERE to_tsvector('english', p.title || ' ' || pv.content_html)
                  @@ plainto_tsquery('english', :q)
            """
        ).bindparams(q=q)
    ).all()
    page_ids = [row[0] for row in rows]
    matched = [session.get(Page, pid) for pid in page_ids]
    if len(matched) == 0:
        session.add(FailedSearchQuery(query_text=q, result_count=0))
        session.commit()
    return {"results": matched}


def _promote_to_published(session: Session, version: PageVersion) -> None:
    prior_published = session.exec(
        select(PageVersion)
        .where(PageVersion.page_id == version.page_id)
        .where(PageVersion.status == "published")
    ).first()
    if prior_published and prior_published.id != version.id:
        prior_published.status = "superseded"
        session.add(prior_published)
    version.status = "published"
    session.add(version)


@router.post("/{page_id}/publish-direct")
def publish_direct(
    page_id: int,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
    _: None = Depends(require_roles("admin")),
):
    draft = _active_draft(session, page_id)
    if not draft:
        raise HTTPException(status_code=404, detail="No draft/pending version to publish")
    _promote_to_published(session, draft)
    session.commit()
    session.refresh(draft)
    return {"version": draft}


@router.post("/{page_id}/rollback/{version_id}")
def rollback(
    page_id: int,
    version_id: int,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
    _: None = Depends(require_roles("editor", "reviewer", "admin")),
):
    version = session.get(PageVersion, version_id)
    if not version or version.page_id != page_id or version.status != "superseded":
        raise HTTPException(status_code=404, detail="No superseded version found")
    page = session.get(Page, page_id)
    roles = get_user_roles(session, user.id)
    if not ({"admin", "reviewer"} & roles):
        raise HTTPException(status_code=403, detail="Only a reviewer or admin can roll back")
    _promote_to_published(session, version)
    session.commit()
    session.refresh(version)
    return {"version": version}


@router.get("/{page_id}/version-history")
def public_version_history(
    page_id: int,
    session: Session = Depends(get_session),
):
    page = session.get(Page, page_id)
    if not page:
        raise HTTPException(status_code=404, detail="Page not found")
    versions = session.exec(
        select(PageVersion)
        .where(PageVersion.page_id == page_id)
        .where(PageVersion.status.in_(["published", "superseded"]))
        .order_by(PageVersion.version_number.desc())
    ).all()
    result = []
    for version in versions:
        published_by = None
        if version.reviewer_id is not None:
            reviewer = session.get(User, version.reviewer_id)
            published_by = reviewer.email if reviewer else None
        result.append(
            {
                "id": version.id,
                "version_number": version.version_number,
                "status": version.status,
                "created_at": version.created_at,
                "published_by": published_by,
            },
        )
    return {"version_history": result}


@router.post("/{page_id}/new-draft", status_code=201)
def create_new_draft(
    page_id: int,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
    _: None = Depends(require_roles("editor", "reviewer", "admin")),
):
    page = session.get(Page, page_id)
    if not page:
        raise HTTPException(status_code=404, detail="Page not found")
    if _active_draft(session, page_id) is not None:
        raise HTTPException(status_code=409, detail="An active draft already exists for this page")
    published = _published_version(session, page_id)
    if published is None:
        raise HTTPException(status_code=404, detail="No published version to branch a new draft from")
    max_version = session.exec(
        select(func.max(PageVersion.version_number)).where(PageVersion.page_id == page_id)
    ).one()
    new_version = PageVersion(
        page_id=page_id,
        content_html=published.content_html,
        status="draft",
        author_id=user.id,
        version_number=(max_version or 0) + 1,
    )
    session.add(new_version)
    session.commit()
    session.refresh(new_version)
    return {"version": new_version}


@router.get("/{slug}")
def get_page_by_slug(slug: str, session: Session = Depends(get_session)):
    page = session.exec(select(Page).where(Page.slug == slug)).first()
    if not page:
        raise HTTPException(status_code=404, detail="Page not found")
    version = _published_version(session, page.id)
    if not version:
        raise HTTPException(status_code=404, detail="Page not found")
    page.view_count += 1
    session.add(page)
    session.add(PageViewEvent(page_id=page.id))
    session.commit()
    session.refresh(page)
    session.refresh(version)
    return {"page": page, "version": version}


@router.post("/{slug}/rating")
def rate_page(slug: str, payload: RatingRequest, session: Session = Depends(get_session)):
    page = session.exec(select(Page).where(Page.slug == slug)).first()
    if not page:
        raise HTTPException(status_code=404, detail="Page not found")
    existing = session.exec(
        select(Rating).where(Rating.page_id == page.id).where(Rating.session_id == payload.session_id)
    ).first()
    if existing:
        existing.score = payload.score
        session.add(existing)
    else:
        session.add(Rating(page_id=page.id, session_id=payload.session_id, score=payload.score))
    session.commit()
    return {"ok": True}


@router.get("/{page_id}/versions")
def list_versions(
    page_id: int,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
    _: None = Depends(require_roles("editor", "reviewer", "admin")),
):
    page = session.get(Page, page_id)
    if not page:
        raise HTTPException(status_code=404, detail="Page not found")
    roles = get_user_roles(session, user.id)
    if page.created_by != user.id and not ({"admin", "reviewer"} & roles):
        raise HTTPException(status_code=403, detail="Only the page owner or an admin can view version history")
    versions = session.exec(
        select(PageVersion).where(PageVersion.page_id == page_id).order_by(PageVersion.version_number.desc())
    ).all()
    return {"versions": versions}
