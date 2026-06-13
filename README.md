# AI Document Intelligence

Upload a PDF, ask questions about it, and get answers with page citations. When
the answer is not in the document, the app returns a clear "I couldn't find this
in the document" response instead of guessing.

The unknown-answer decision is driven by a retrieval score gate, not by string
matching on the model output: if the top retrieved chunk's similarity is below a
tuned threshold, the language model is never called and a canned response is
returned. The system prompt is a second layer that tells the model to answer only
from the provided context.

Built with FastAPI, LlamaIndex, Gemini (both the LLM and embeddings), and ChromaDB.

# AI Document Intelligence

![AI Document Intelligence Screenshot](images/app-demo.png)

## What it does

1. You upload a PDF and pick an extraction route (Standard LlamaIndex reader by
   default, or OpenDataLoader for complex PDFs).
2. The text is extracted per page, chunked with LlamaIndex `SentenceSplitter`
   (chunk size 800, overlap 100), and each chunk keeps the page it starts on.
3. Chunks are embedded with Gemini and stored in ChromaDB with inline metadata
   (page number, source, extraction route, chunk id).
4. You ask a question. The app retrieves the top 3 chunks, checks the top
   similarity score against the threshold, and either answers from context with
   Gemini Flash (showing page citations) or returns the canned "not found"
   response.
5. Every query is logged to a file with its retrieved chunk ids, unknown flag,
   latency, and top similarity score.

## Requirements

- Python 3.11+
- A Gemini API key (the free tier works)
- Java is optional. It is only needed for the OpenDataLoader extraction route. If
  Java or OpenDataLoader is unavailable, that route falls back to PyMuPDF
  automatically, so the app still runs.

## Local setup

Create a virtual environment and install dependencies:

```
python3.11 -m venv venv
venv/bin/pip install -r requirements.txt
```

Create your `.env` from the example and add your key:

```
cp .env.example .env
```

Edit `.env`:

```
GEMINI_API_KEY=your_key_here
```

The key is read from `.env` only and is never committed.

## Run

```
venv/bin/uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000/ in a browser.

## How to use

The UI is a dark-themed single-page frontend served at the root.

1. Under "Upload a document", choose a PDF file.
2. Pick the extraction route. Standard (LlamaIndex) is the default and is right for
   most PDFs. Use Complex (OpenDataLoader) for PDFs with heavy tables or unusual
   layout.
3. Click "Upload & index". The status line confirms the page and chunk counts.
4. Under "Ask a question", type a question and press Ask or Enter.
5. An answerable question returns an answer with page citations and the top
   similarity score. An off-document question returns the clear "I couldn't find
   this in the document" response in a distinct style, with no citations.

## Run the tests

```
venv/bin/python -m pytest
```

## Notes and limitations

- Storage is session-local and in memory. A new upload replaces the previous
  document, and nothing is persisted beyond the running process.
- The LLM is Gemini Flash (`gemini-3.5-flash`) and the embedding model is
  `gemini-embedding-001`. The originally specified `text-embedding-004` is not
  available on the current API key (it returns 404), so the app uses the
  verified-working `gemini-embedding-001`. Both model names live in
  `app/config.py`.
- The retrieval score threshold (`score_threshold` in `app/config.py`) is
  corpus-dependent. Cosine similarity scores are not calibrated, so the threshold
  must be re-tuned for a different document set or embedding model.
- Scanned or image-only PDFs are out of scope. They produce no extractable text
  and are rejected with a clear error.
- Per-query records are written to `app.log`.

## Project layout

- `app/main.py` - FastAPI app, routes, static page serving
- `app/config.py` - all configuration (models, chunking, threshold, paths)
- `app/extraction/` - extraction interface and routes (LlamaIndex, OpenDataLoader + PyMuPDF fallback)
- `app/ingestion.py` - chunking, page tagging, embeddings, ChromaDB storage
- `app/query.py` - retrieval, the score gate, the context-only LLM answer
- `app/logging_config.py` - per-query file logging
- `static/index.html` - the single-page frontend
- `tests/` - the test suite

See `ARCHITECTURE.md` for the system design, `DEMO_SCRIPT.md` for a demo
walkthrough, and `LEARNINGS.md` for what broke during the build and how it was
fixed.
