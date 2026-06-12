from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Centralized configuration. Reads GEMINI_API_KEY from the environment or
    a .env file; everything else has a fixed default from the assignment spec."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Provider credentials. Optional at import time so tests and tooling run
    # without a key; the query/ingestion paths require it at call time.
    gemini_api_key: str = ""

    # Models. The latest Gemini Flash model lives in this one setting so it can
    # be updated without touching query logic. Embedding model is fixed by spec.
    # NOTE: "gemini-2.5-flash" is a placeholder for "latest Flash"; verify the
    # exact current model id against the live Gemini API console before relying
    # on it. One-line change since the name lives only here.
    llm_model: str = "gemini-2.5-flash"
    embedding_model: str = "text-embedding-004"

    # Chunking (fixed by spec).
    chunk_size: int = 800
    chunk_overlap: int = 100

    # Retrieval.
    top_k: int = 3

    # Primary "I don't know" gate. Placeholder default; tuned in Task 12 against
    # logged similarity scores. Read from this single setting in app/query.py.
    score_threshold: float = 0.5

    # Storage and logging.
    chroma_collection_name: str = "documents"
    upload_dir: str = "uploads"
    log_file: str = "app.log"


settings = Settings()
