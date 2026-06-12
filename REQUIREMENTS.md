# Requirements

## Required Features

1. The app must run on Python 3.11 or newer with a FastAPI backend and one static HTML frontend page.
2. The frontend must let a user upload a PDF document.
3. The frontend must let a user choose the extraction route before upload or ingestion.
4. The default extraction route must use LlamaIndex's built-in PDF reader.
5. The complex-PDF extraction route must call OpenDataLoader from an isolated local module. If OpenDataLoader or its Java dependencies fail, that route must fall back to PyMuPDF without changing the rest of the pipeline.
6. The ingestion pipeline must use LlamaIndex SentenceSplitter with `chunk_size=800` and `chunk_overlap=100`.
7. Every chunk must preserve metadata inline, including page number, source, and chunk id. If a chunk crosses a page boundary, its `page_number` must be the page where the chunk starts.
8. Embeddings must use Gemini `gemini-embedding-001` through the same `GEMINI_API_KEY` used for the LLM. (Originally specified as `text-embedding-004`, which returns 404 on the live API for this key; `gemini-embedding-001` is verified working on the free tier.)
9. Vector storage must use ChromaDB with metadata stored inline and no separate metadata database.
10. Querying must retrieve the top 3 chunks, apply a retrieval score gate before calling the LLM, return a canned "I couldn't find this in the document" answer when the top score is below the tuned threshold, and otherwise answer with page citation and source chunk. The score threshold must be a single configurable value in `app/config.py`.

## Required Deliverables

1. `README.md` must explain how to run the app locally, including Python version, environment setup, `GEMINI_API_KEY`, and start command.
2. `ARCHITECTURE.md` must describe components, data flow, extraction routes, chunking, retrieval, score gate behavior, and design decisions.
3. `REQUIREMENTS.md` must list concrete, checkable requirements for features and deliverables.
4. `TEST_CASES.md` must define tests before implementation, including happy paths and failure cases.
5. `DEMO_SCRIPT.md` must give a short live-demo walkthrough for upload, query, citation, and off-document behavior.
6. `LEARNINGS.md` must be updated during the build whenever something breaks and is fixed, with what failed, why, and how it was fixed.
7. The project must track what the agent generated, either in `LEARNINGS.md`, `DEMO_SCRIPT.md`, or a clearly labeled section of another required document.
8. The project must track what the developer understood and decided, so the live demo can explain the code and tradeoffs honestly.

## Fixed Constraints

- Do not change the stack: FastAPI, static HTML, LlamaIndex, Gemini, and ChromaDB.
- Do not commit `.env` or the Gemini API key.
- Do not add OCR or scanned-PDF support to the core implementation.
- Do not add auth, multi-user behavior, or persistence beyond the session.
- Do not build a custom hierarchical chunk splitter for the core implementation.
- Do not rely on string matching the LLM answer to decide whether the answer is unknown. The retrieval score gate is the primary control.
- Do not hardcode the retrieval score threshold inside query logic.

## Acceptance Criteria

- A text-based PDF can be uploaded and queried from the browser.
- A correct in-document question returns an answer with at least one page citation and source chunk reference.
- An off-document question returns the canned not-found answer without making an LLM call.
- Query logs include exactly these fields: user query, retrieved chunk IDs, unknown-answer flag, latency from query to answer, and top retrieval similarity score.
- Tests cover successful Q&A, unknown-answer behavior, chunking parameters, page metadata, extraction-route selection, and fallback behavior.
