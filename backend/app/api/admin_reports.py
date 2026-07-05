from fastapi import APIRouter, Depends
from sqlmodel import Session, select, func
from app.db import get_session
from app.core.deps import require_roles
from app.models.page import Page
from app.models.analytics import Rating, FailedSearchQuery

router = APIRouter(prefix="/admin/reports", tags=["admin-reports"])


@router.get("/pages")
def page_metrics_report(
    session: Session = Depends(get_session),
    _: None = Depends(require_roles("admin")),
):
    pages = session.exec(select(Page)).all()
    rows = []
    for page in pages:
        ratings = session.exec(select(Rating).where(Rating.page_id == page.id)).all()
        average = sum(r.score for r in ratings) / len(ratings) if ratings else None
        rows.append(
            {
                "slug": page.slug,
                "title": page.title,
                "view_count": page.view_count,
                "rating_count": len(ratings),
                "average_rating": average,
            }
        )
    return {"pages": rows}


@router.get("/failed-searches")
def failed_searches_report(
    session: Session = Depends(get_session),
    _: None = Depends(require_roles("admin")),
):
    rows = session.exec(
        select(
            FailedSearchQuery.query_text,
            func.count(FailedSearchQuery.id).label("frequency"),
            func.max(FailedSearchQuery.searched_at).label("last_searched_at"),
        )
        .group_by(FailedSearchQuery.query_text)
        .order_by(func.count(FailedSearchQuery.id).desc())
    ).all()
    return {
        "failed_searches": [
            {"query_text": row[0], "frequency": row[1], "last_searched_at": row[2]} for row in rows
        ]
    }
