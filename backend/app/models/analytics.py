from datetime import datetime, timezone
from sqlmodel import SQLModel, Field


class PageViewEvent(SQLModel, table=True):
    __tablename__ = "page_view_events"
    id: int | None = Field(default=None, primary_key=True)
    page_id: int = Field(foreign_key="pages.id", index=True)
    viewed_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class Rating(SQLModel, table=True):
    __tablename__ = "ratings"
    id: int | None = Field(default=None, primary_key=True)
    page_id: int = Field(foreign_key="pages.id", index=True)
    session_id: str = Field(index=True)
    score: int
    rated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class FailedSearchQuery(SQLModel, table=True):
    __tablename__ = "failed_search_queries"
    id: int | None = Field(default=None, primary_key=True)
    query_text: str = Field(index=True)
    result_count: int
    searched_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
