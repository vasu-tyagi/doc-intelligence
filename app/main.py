from pathlib import Path

from fastapi import Depends, FastAPI, File, Form, HTTPException, UploadFile
from llama_index.core.base.embeddings.base import BaseEmbedding

from app.config import settings
from app.extraction.base import Extractor, ExtractionError
from app.extraction.llama_pdf import LlamaPDFExtractor
from app.extraction.opendataloader_pdf import OpenDataLoaderExtractor
from app.ingestion import build_embed_model, chunk_pages, index_nodes
from app.models import UploadResponse
from app.state import session

app = FastAPI(title="AI Document Intelligence")

# Extraction routes selectable from the UI. Default is the LlamaIndex reader.
_EXTRACTORS: dict[str, type[Extractor]] = {
    "llama": LlamaPDFExtractor,
    "opendataloader": OpenDataLoaderExtractor,
}


def get_embed_model() -> BaseEmbedding:
    """Embedding model dependency. Overridden in tests with a fake so uploads do
    not call Gemini."""
    return build_embed_model()


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/upload", response_model=UploadResponse)
def upload(
    file: UploadFile = File(...),
    route: str = Form("llama"),
    embed_model: BaseEmbedding = Depends(get_embed_model),
) -> UploadResponse:
    filename = Path(file.filename or "").name
    if not filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are supported.")

    extractor_cls = _EXTRACTORS.get(route)
    if extractor_cls is None:
        raise HTTPException(
            status_code=400,
            detail=f"Unknown route '{route}'. Choose one of: {sorted(_EXTRACTORS)}.",
        )

    upload_dir = Path(settings.upload_dir)
    upload_dir.mkdir(parents=True, exist_ok=True)
    saved_path = upload_dir / filename
    saved_path.write_bytes(file.file.read())

    try:
        pages = extractor_cls().extract(str(saved_path))
    except ExtractionError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    nodes = chunk_pages(pages)
    index, _collection = index_nodes(nodes, embed_model=embed_model)

    # Replace the session document with what was just ingested.
    session.index = index
    session.filename = filename
    session.route = route
    session.pages = len(pages)
    session.chunk_count = len(nodes)

    return UploadResponse(
        status="ok",
        filename=filename,
        route=route,
        pages=len(pages),
        chunk_count=len(nodes),
    )
