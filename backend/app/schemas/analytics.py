from pydantic import BaseModel


class RatingRequest(BaseModel):
    score: int
    session_id: str
