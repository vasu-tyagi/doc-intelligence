# Implementation Task Breakdown

> For agentic workers: use `superpowers:subagent-driven-development` or `superpowers:executing-plans` to implement this plan task by task. Keep using test-first discipline. Update `LEARNINGS.md` whenever something breaks and is fixed.

## Goal

Build a local FastAPI demo app that uploads PDFs, indexes them with LlamaIndex, Gemini embeddings, and ChromaDB, then answers questions with page citations and a retrieval score gate for not-in-document questions.

## Planned File Structure

- `README.md`: local setup and run instructions.
- `DEMO_SCRIPT.md`: live demo checklist and explanation prompts.
- `LEARNINGS.md`: build failures, fixes, generated-code notes, and developer decisions.
- `requirements.txt`: Python dependencies.
- `.env.example`: required environment variables without secrets.
- `app/main.py`: FastAPI app, route registration, static file serving.
- `app/config.py`: environment settings, model names, chunking values, single configurable score threshold, retrieval top-k, Chroma collection name, upload directory, and log file path.
- `app/models.py`: request and response schemas.
- `app/extraction/base.py`: shared page-text data shape and extraction interface.
- `app/extraction/llama_pdf.py`: default LlamaIndex PDF extraction route.
- `app/extraction/opendataloader_pdf.py`: isolated OpenDataLoader route with PyMuPDF fallback.
- `app/ingestion.py`: chunking, metadata creation, Gemini embedding setup, ChromaDB storage.
- `app/query.py`: top-3 retrieval, score gate, Gemini Flash call, citation formatting.
- `app/logging_config.py`: file logging setup for query records.
- `static/index.html`: single-page upload and query UI.
- `tests/`: unit and integration tests for extraction, chunking, query behavior, logging, and API routes.

## Tasks

### Task 1: Project Skeleton And Tooling

- Create the Python package structure under `app/`.
- Add `requirements.txt` with FastAPI, Uvicorn, LlamaIndex packages, Gemini integration, ChromaDB, PyMuPDF, pytest, and HTTPX test support.
- Add `.env.example` with `GEMINI_API_KEY=`.
- Add a minimal FastAPI health endpoint.
- Add a test that verifies the health endpoint returns 200.
- Run the health test.

### Task 2: Configuration

- Add centralized settings for Gemini model names, chunk size, chunk overlap, top-k retrieval, score threshold, Chroma collection name, upload directory, and log file path.
- Add tests that assert chunk size is 800, chunk overlap is 100, retrieval top-k is 3, and embedding model is `gemini-embedding-001` (originally `text-embedding-004`, which is not available on this API key).
- Keep the latest Gemini Flash model name in one setting so it can be updated without touching query logic.

### Task 3: Extraction Interface

- Define a page-text record with page number, text, source filename, and route.
- Add the shared extraction interface.
- Add tests for the expected returned data shape.
- Do not connect the extraction layer to upload yet.

### Task 4: Default LlamaIndex Extraction Route

- Implement the default PDF reader route using LlamaIndex.
- Add a fixture PDF with simple text if needed for tests.
- Test that page text is extracted and page numbers are preserved.
- Test that empty extracted text raises a clear application error.

### Task 5: Complex Extraction Route With Fallback

- Implement the isolated OpenDataLoader module.
- Catch import, Java setup, dependency, and runtime failures in that module only.
- Add PyMuPDF fallback that returns the same page-text data shape.
- Test OpenDataLoader success using a mock.
- Test OpenDataLoader failure falls back to PyMuPDF using a mock.

### Task 6: Ingestion And Chunking

- Convert extracted page records into LlamaIndex nodes or documents without losing page metadata.
- Chunk with SentenceSplitter using `chunk_size=800` and `chunk_overlap=100`.
- If a chunk crosses a page boundary, assign `page_number` from the page where the chunk starts.
- Generate unique chunk ids.
- Add tests for chunking parameters, page metadata preservation, page-boundary start-page tagging, source preservation, and unique chunk ids.

### Task 7: Gemini Embeddings And ChromaDB Storage

- Configure Gemini embeddings with `gemini-embedding-001` (originally `text-embedding-004`, which is not available on this API key).
- Store chunks in ChromaDB with inline metadata.
- Keep storage session-local.
- Add tests that use fakes or mocks for embedding calls.
- Test that ChromaDB receives text plus metadata for page number, source, chunk id, and extraction route.

### Task 8: Upload API

- Add a PDF upload endpoint with extraction-route selection.
- Reject non-PDF files with a 400 response.
- Run extraction, chunking, embedding, and storage from the endpoint.
- Return ingestion status and chunk count.
- Add API tests for successful upload, non-PDF rejection, and empty-text failure.

### Task 9: Query Service

- Add top-3 retrieval from ChromaDB.
- Add score threshold gating before LLM calls.
- Read the score threshold from the single setting in `app/config.py`.
- Return `I couldn't find this in the document.` when the top score is below threshold.
- Add a Gemini Flash answer call with a context-only system prompt when the score passes.
- Return answer text, page citations, source chunk ids, and unknown-answer flag.
- Test that off-document questions do not call the LLM.
- Test that in-document questions call the LLM and include citation metadata.

### Task 10: Query Logging

- Configure Python file logging.
- Log exactly these fields for every query: user query, retrieved chunk IDs, unknown-answer flag, latency from query to answer, and top retrieval similarity score.
- Add tests that inspect log output or use a logging handler fixture.
- Confirm unknown-answer queries are logged even when the LLM is not called.

### Task 11: Static Frontend

- Build one static `static/index.html`.
- Include PDF upload control, extraction-route toggle, upload status, question input, answer area, and citation display.
- Make the default route the LlamaIndex route.
- Prevent or clearly handle questions before ingestion.
- Add a basic browser-free test if practical by checking that the HTML contains required controls.
- Make sure to keep ui ux design methodology in mind and build a good ui for user.

### Task 12: End-To-End Demo Path

- Wire FastAPI to serve the static page.
- Run the app locally with Uvicorn.
- Test upload and query through API-level tests.
- Manually verify the browser flow with one sample PDF.
- Tune the score threshold with a concrete procedure: run a set of known-answerable questions and a set of known-unanswerable questions against a sample PDF, collect the logged top retrieval similarity scores for each set, and set the threshold in `app/config.py` in the gap between the answerable cluster with higher scores and the unanswerable cluster with lower scores.
- Record the chosen threshold, answerable score range, and unanswerable score range in `LEARNINGS.md`.

### Task 13: Documentation

- Write `README.md` with setup, `.env`, run command, and local test command.
- Write `DEMO_SCRIPT.md` with the exact demo flow and talking points.
- Start `LEARNINGS.md` and update it with any failures and fixes encountered so far.
- Add a section that clearly separates agent-generated code from developer-understood decisions.

### Task 14: Review And Final Verification

- Review generated code for consistency with `AGENTS.md`.
- Run the full test suite.
- Run the app locally and verify the main demo path.
- Check that `.env` is ignored and not committed.
- Check that required docs exist in the repo root.
- Record final known limitations in `README.md` or `LEARNINGS.md`.
