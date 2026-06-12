# AI Document Intelligence - RAG over PDFs

## What this is
A demo app: upload a PDF, ask questions, get answers with page citations, and a reliable "not in the document" response when the answer isn't there. This is an assignment graded on a live demo call where I explain my own code. Understanding the build matters as much as the build.

## Stack (FIXED)
- Python 3.11+, FastAPI backend, single static HTML page frontend.
- LlamaIndex as the backbone for ingestion, chunking, embedding, vector store, query.
- Gemini (free tier) for BOTH the LLM and embeddings. One provider, one API key.
  - LLM: latest Gemini Flash model.
  - Embeddings: Gemini gemini-embedding-001. (Changed from the originally specified text-embedding-004, which returns 404 on the live API for this key; gemini-embedding-001 is verified working on the free tier. Similarity scores depend on this model, so the Task 12 threshold must be tuned against it.)
  - Key in .env as GEMINI_API_KEY, never committed.
- ChromaDB for vector storage, metadata stored inline (no separate metadata DB).

## Pipeline (FIXED)
1. Upload PDF via UI.
2. Extract text. TWO routes, toggled in the UI:
   - Route 1 (default): LlamaIndex's built-in PDF reader.
   - Route 2 (complex PDFs): OpenDataLoader (simple local mode). OpenDataLoader is an ISOLATED, REMOVABLE module. If its Java/dependency setup fails, fall back to PyMuPDF without changing the rest of the system.
3. Chunk with LlamaIndex SentenceSplitter, chunk_size=800, chunk_overlap=100, preserving page number in each chunk's metadata.
4. Embed chunks with Gemini gemini-embedding-001 (see note above; replaced text-embedding-004).
5. Store in ChromaDB with metadata (page number, source, chunk id).
6. Query: retrieve top 3 chunks by similarity.
7. "I don't know" logic (PRIMARY = retrieval score gate):
   - If the top retrieved chunk's similarity is below a tuned threshold, DO NOT call the LLM. Return a canned "I couldn't find this in the document" response.
   - Second layer: the system prompt instructs the LLM to answer only from the provided context and say it cannot find the answer otherwise.
   - Do NOT rely on string-matching the LLM output. The score gate is primary.
8. Answer shown with source: page number and the chunk it came from.

## Logging (FIXED, their requirement)
Log per query: the user query, the retrieved chunk IDs, whether it was an "I don't know" result, and the latency from query to answer. Python logging to a file.

## Out of scope
- OCR / scanned PDFs in the core (OpenDataLoader hybrid could add it later).
- Auth, multi-user, persistence beyond the session.
- A custom hierarchical chunk splitter (SentenceSplitter is enough; the hierarchical page>paragraph>sentence design is a documented future refinement).

## Required project files (their list)
README.md (run locally), ARCHITECTURE.md, REQUIREMENTS.md, TEST_CASES.md, DEMO_SCRIPT.md, LEARNINGS.md. LEARNINGS.md is updated DURING the build, every time something breaks and is fixed, because "what failed and how" is graded.

## Discipline (their requirement)
Plan first, then build against the plan. Write tests before/with each feature. Review generated code. Track honestly what the agent generated vs what I understood and decided, because items 7 and 8 of the assignment ask for exactly that.

## Writing rules for all docs
Plain, direct, no em dashes, no marketing language. Honest about limitations.
