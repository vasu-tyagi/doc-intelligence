"""Request and response schemas for the API."""

from pydantic import BaseModel


class UploadResponse(BaseModel):
    status: str
    filename: str
    route: str
    pages: int
    chunk_count: int
