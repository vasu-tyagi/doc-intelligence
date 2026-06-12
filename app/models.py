"""Request and response schemas for the API."""

from pydantic import BaseModel


class UploadResponse(BaseModel):
    status: str
    filename: str
    route: str
    pages: int
    chunk_count: int


class QueryRequest(BaseModel):
    question: str


class Citation(BaseModel):
    page_number: int
    chunk_id: str


class QueryAnswer(BaseModel):
    answer: str
    is_unknown: bool
    top_score: float | None
    citations: list[Citation]
    chunk_ids: list[str]
