# Architecture

## Overview

This app is a local demo RAG system over uploaded PDFs. It uses FastAPI for backend routes, one static HTML page for the UI, LlamaIndex for document loading, chunking, embeddings, vector indexing, and querying, Gemini for both LLM and embeddings, and ChromaDB for vector storage with inline metadata.

## Components

- Static HTML frontend: uploads a PDF, selects the extraction route, submits questions, and displays answers with citations.
- FastAPI backend: serves the frontend, accepts uploads, runs ingestion, accepts queries, and returns JSON responses.
- Extraction layer: exposes one stable interface for PDF-to-page-text extraction.
- LlamaIndex ingestion pipeline: converts page text to nodes, chunks with SentenceSplitter, and passes chunks to embedding and vector storage.
- Gemini provider layer: configures Gemini Flash (`gemini-3.5-flash`) for answers and Gemini `gemini-embedding-001` for embeddings using `GEMINI_API_KEY`. (Embeddings changed from the originally specified `text-embedding-004`, which returns 404 on the live API for this key; `gemini-embedding-001` is verified working on the free tier.)
- ChromaDB vector store: stores embeddings and inline metadata such as page number, source, chunk id, and extraction route.
- Query service: retrieves top 3 chunks, applies the score gate, calls the LLM only when retrieval confidence is high enough, and formats citations.
- Query logger: writes user query, retrieved chunk IDs, unknown-answer flag, latency from query to answer, and top retrieval similarity score to a log file.

## Data Flow

```text
Browser
  |
  | upload PDF + extraction route
  v
FastAPI upload endpoint
  |
  v
Extraction layer
  |-- default route: LlamaIndex PDF reader
  |-- complex route: OpenDataLoader isolated module
  |-- complex fallback: PyMuPDF
  v
Page text records with page metadata
  |
  v
LlamaIndex SentenceSplitter
  | chunk_size=800
  | chunk_overlap=100
  v
Chunks with inline metadata
  |
  v
Gemini gemini-embedding-001
  |
  v
ChromaDB collection
  |
  | user question
  v
Retrieve top 3 chunks
  |
  v
Score gate
  |-- below threshold: return canned not-found answer, do not call LLM
  |-- above threshold: call Gemini Flash with retrieved context
  v
Answer with page citation and source chunk
```

## Extraction Routes

The extraction layer must hide implementation details from the rest of the app. It should return the same data shape no matter which route is used: page number, text, source filename, and extraction route.

The default route uses LlamaIndex's built-in PDF reader because it keeps the main path simple and aligned with the assignment.

The complex route uses OpenDataLoader in an isolated module because OpenDataLoader can require Java and extra dependencies. Isolation keeps it removable. If OpenDataLoader setup fails at import time or runtime, the same module falls back to PyMuPDF and returns the same page-text shape.

## Chunking

Chunking uses LlamaIndex SentenceSplitter with:

- `chunk_size=800`
- `chunk_overlap=100`

Each chunk must keep page metadata. A chunk may span a page break. When a chunk's text crosses a page boundary, tag the chunk with the page number where the chunk starts. For example, a chunk that starts on page 2 and continues onto page 3 has `page_number=2`. The reason is that the start page is where a reader begins looking, and this avoids forcing a split in the middle of useful page context.

Each chunk receives a stable chunk id. A practical format is:

```text
<document_id>:page-<page_number>:chunk-<index>
```

## Storage

ChromaDB stores vectors and metadata inline. Metadata must include:

- `page_number`
- `source`
- `chunk_id`
- `extraction_route`

No separate metadata database is used. Persistence beyond the active local session is out of scope.

## Query And Unknown-Answer Logic

The query service retrieves the top 3 chunks by similarity. Before calling Gemini Flash, it checks the top retrieved score against a single configurable threshold from `app/config.py`. This value must not be hardcoded inside query logic.

Similarity scores are not calibrated. The threshold is corpus-dependent and should be recalibrated for each document set by observing logged score distributions for answerable and unanswerable questions.

The threshold is currently set to `0.45`. It was tuned against real `gemini-embedding-001` scores on the sample document (a 9-page Terms and Conditions template): five answerable questions clustered at 0.4948-0.5413 and five unanswerable questions at 0.3931-0.4153, a clean gap with no overlap. `0.45` is the center of that gap, chosen to give margin against both false rejects of real questions and false accepts of off-document questions. Because cosine scores are not calibrated, this value is specific to this embedding model and document set and must be re-tuned for a different corpus.

If the top score is below threshold:

- Do not call the LLM.
- Return the canned response: `I couldn't find this in the document.`
- Include retrieved chunk IDs and top retrieval similarity score for logging and debugging.
- Mark the query as an unknown-answer result in the log.

If the top score meets the threshold:

- Call Gemini Flash with only the retrieved context.
- Use a system prompt that tells the model to answer only from the provided context and to say it cannot find the answer if the context does not contain it.
- Return the answer with page number and source chunk.

The app must not use string matching on the LLM output as the primary unknown-answer decision. The score gate is the primary control.

Every query log entry must contain exactly these fields:

- user query
- retrieved chunk IDs
- unknown-answer flag
- latency from query to answer
- top retrieval similarity score

## Design Decisions

- Use one provider for LLM and embeddings because the assignment requires Gemini for both and one API key keeps setup simple.
- Use LlamaIndex across ingestion, chunking, embedding, vector store integration, and querying because the assignment requires it as the backbone.
- Use ChromaDB metadata inline because the app does not need a second database for a single-session demo.
- Keep OpenDataLoader isolated because it is the riskiest dependency and should be removable without touching upload, chunking, embedding, storage, or query code.
- Gate on retrieval score before LLM calls because it is cheaper, more predictable, and directly satisfies the reliable not-in-document requirement.
- Store the score threshold in `app/config.py` because threshold tuning is operational configuration, not query algorithm code.
- Keep the frontend as one static HTML page because the assignment fixes the frontend scope and the demo should be easy to explain.

## Limitations

- Scanned PDFs without text are out of scope.
- The score threshold must be tuned with sample documents before the demo and recalibrated when the document set changes.
- The app is single-user and session-oriented.
- The future hierarchical splitter is documentation-only, not part of the core build.
