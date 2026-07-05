from pydantic import BaseModel


class RejectRequest(BaseModel):
    comment: str


class EditRejectRequest(BaseModel):
    content_html: str
    comment: str


class EditPublishRequest(BaseModel):
    content_html: str | None = None
