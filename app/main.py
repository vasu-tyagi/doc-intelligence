from pathlib import Path

from fastapi import Depends, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from google.genai.errors import ServerError
from llama_index.core.base.embeddings.base import BaseEmbedding

from app.config import settings
from app.extraction.base import Extractor, ExtractionError
from app.extraction.llama_pdf import LlamaPDFExtractor
from app.extraction.opendataloader_pdf import OpenDataLoaderExtractor
from app.ingestion import build_embed_model, chunk_pages, index_nodes
from app.logging_config import configure_query_logging
from app.models import QueryAnswer, QueryRequest, UploadResponse
from app.query import answer_query, build_llm
from app.state import session

app = FastAPI(title="AI Document Intelligence")

# Send per-query records to the configured log file for the running server.
configure_query_logging()

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")

# Extraction routes selectable from the UI. Default is the LlamaIndex reader.
_EXTRACTORS: dict[str, type[Extractor]] = {
    "llama": LlamaPDFExtractor,
    "opendataloader": OpenDataLoaderExtractor,
}


def get_embed_model() -> BaseEmbedding:
    """Embedding model dependency. Overridden in tests with a fake so uploads do
    not call Gemini."""
    return build_embed_model()


def get_llm():
    """Gemini Flash LLM dependency. Overridden in tests with a fake so queries do
    not call Gemini."""
    return build_llm()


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


@app.post("/query", response_model=QueryAnswer)
def query(req: QueryRequest, llm=Depends(get_llm)) -> QueryAnswer:
    if not session.has_document():
        raise HTTPException(status_code=400, detail="Upload a document first.")

    try:
        result = answer_query(req.question, index=session.index, llm=llm)
    except ServerError as exc:
        # Gemini transient overload after the SDK exhausted its own retries.
        # Translate the 503 into a clean HTTP 503 so the frontend shows its
        # friendly "model is busy" notice instead of an unhandled 500. Other
        # server errors are left to propagate unchanged.
        if getattr(exc, "code", None) == 503:
            raise HTTPException(
                status_code=503,
                detail="The model is busy right now, please try again in a moment.",
            )
        raise

    return QueryAnswer(
        answer=result.answer,
        is_unknown=result.is_unknown,
        top_score=result.top_score,
        citations=[
            {"page_number": c.page_number, "chunk_id": c.chunk_id} for c in result.citations
        ],
        chunk_ids=result.chunk_ids,
    )
