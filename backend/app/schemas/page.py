from pydantic import BaseModel


class CreatePageRequest(BaseModel):
    slug: str
    title: str
    content_html: str
    parent_id: int | None = None
    tags: list[str] = []
    meta_title: str | None = None
    meta_description: str | None = None


class UpdateDraftRequest(BaseModel):
    content_html: str


class UpdatePageDetailsRequest(BaseModel):
    title: str
    slug: str
    parent_id: int | None = None
    meta_title: str | None = None
    meta_description: str | None = None
