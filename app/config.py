from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Centralized configuration. Reads GEMINI_API_KEY from the environment or
    a .env file; everything else has a fixed default from the assignment spec."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Provider credentials. Optional at import time so tests and tooling run
    # without a key; the query/ingestion paths require it at call time.
    gemini_api_key: str = ""

    # Models. The latest Gemini Flash model lives in this one setting so it can
    # be updated without touching query logic.
    # "gemini-3.5-flash" verified against the live Gemini model list and Google's
    # free-tier docs as the current Flash model, free on the free tier. One-line
    # change since the name lives only here.
    llm_model: str = "gemini-3.5-flash"
    # Embedding model. The spec pinned "text-embedding-004", but that returns 404
    # on the live API for this key; "gemini-embedding-001" is the verified-working
    # free-tier replacement (real embedContent call succeeded). Similarity scores
    # depend on this model, so the Task 12 score threshold must be tuned against
    # gemini-embedding-001's actual output.
    embedding_model: str = "gemini-embedding-001"

    # Chunking (fixed by spec).
    chunk_size: int = 800
    chunk_overlap: int = 100

    # Retrieval.
    top_k: int = 3

    # Primary "I don't know" gate. Read from this single setting in app/query.py.
    # Tuned against real gemini-embedding-001 scores on the sample document:
    # answerable questions clustered 0.4948-0.5413, unanswerable 0.3931-0.4153,
    # a clean gap with no overlap. 0.45 is the center of that gap, giving margin
    # against both false rejects and false accepts for untested questions.
    # Corpus-dependent: cosine scores are not calibrated, so re-tune for a
    # different document set.
    score_threshold: float = 0.45

    # Storage and logging.
    chroma_collection_name: str = "documents"
    upload_dir: str = "uploads"
    log_file: str = "app.log"


settings = Settings()
