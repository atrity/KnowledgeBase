from datetime import datetime, timezone
from sqlmodel import SQLModel, Field
from sqlalchemy import Column, JSON


class Page(SQLModel, table=True):
    __tablename__ = "pages"
    id: int | None = Field(default=None, primary_key=True)
    slug: str = Field(unique=True, index=True)
    title: str
    parent_id: int | None = Field(default=None, foreign_key="pages.id")
    tags: list[str] = Field(default_factory=list, sa_column=Column(JSON))
    created_by: int = Field(foreign_key="users.id")
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    meta_title: str | None = Field(default=None)
    meta_description: str | None = Field(default=None)
    view_count: int = Field(default=0)


class PageVersion(SQLModel, table=True):
    __tablename__ = "page_versions"
    id: int | None = Field(default=None, primary_key=True)
    page_id: int = Field(foreign_key="pages.id", index=True)
    content_html: str
    status: str = Field(index=True)  # draft | pending_review | published | rejected | superseded
    author_id: int = Field(foreign_key="users.id")
    reviewer_id: int | None = Field(default=None, foreign_key="users.id")
    reviewer_comment: str | None = Field(default=None)
    version_number: int
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    reviewed_at: datetime | None = Field(default=None)
    submitted_at: datetime | None = Field(default=None)
