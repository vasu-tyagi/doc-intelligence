from app.config import settings


def test_chunk_size_is_800():
    assert settings.chunk_size == 800


def test_chunk_overlap_is_100():
    assert settings.chunk_overlap == 100


def test_retrieval_top_k_is_3():
    assert settings.top_k == 3


def test_embedding_model_is_gemini_embedding_001():
    # Spec pinned text-embedding-004, but it returns 404 on the live API for this
    # key; gemini-embedding-001 is the verified-working free-tier replacement.
    assert settings.embedding_model == "gemini-embedding-001"


def test_llm_model_is_a_single_nonempty_setting():
    # The latest Gemini Flash model lives in one setting so it can be
    # updated without touching query logic.
    assert isinstance(settings.llm_model, str)
    assert settings.llm_model != ""


def test_score_threshold_is_a_configurable_float():
    # Primary "I don't know" gate. Tuned in Task 12, read from this one place.
    assert isinstance(settings.score_threshold, float)


def test_storage_and_logging_settings_exist():
    assert settings.chroma_collection_name
    assert settings.upload_dir
    assert settings.log_file
