# Demo Script

A walkthrough for the live demo. The goal is to show the full path (upload, ask,
answer with citation, and the "I don't know" gate) and to be ready to explain the
code behind each step.

## Before you start

- Have the app running: `venv/bin/uvicorn app.main:app --reload`
- Open http://127.0.0.1:8000/ in a browser.
- Have a sample PDF ready. This script uses a Terms and Conditions document
  (`uploads/test.pdf` from earlier runs works), but any text PDF is fine. If you
  use a different PDF, pick questions it clearly answers and questions it clearly
  does not.

The demo is run in the browser at localhost.

## Step 1: Show the page

The page loads with the upload controls enabled and the question box disabled.
Point out that questions are blocked until a document is ingested, so you cannot
ask against an empty index.

Talking point: the frontend is a single static HTML page (vanilla JS, no
framework) talking to two FastAPI endpoints, `/upload` and `/query`.

## Step 2: Upload a PDF

1. Choose the PDF file.
2. Leave the route on "Standard - LlamaIndex reader" (the default).
3. Click "Upload & index". The button shows "Indexing...", then the status line
   confirms something like "Indexed test.pdf: 9 pages, 7 chunks (route: llama)".

Talking points (the ingestion pipeline):

- Text is extracted per page. Each page keeps its page number.
- Pages are concatenated and chunked once with LlamaIndex `SentenceSplitter`
  (chunk size 800, overlap 100), so a chunk can span a page break. Each chunk is
  tagged with the page it STARTS on, recovered from the node's character offset.
- Chunks are embedded with Gemini `gemini-embedding-001` and stored in ChromaDB
  with inline metadata: page number, source, extraction route, and chunk id.
- The complex route (OpenDataLoader) is isolated. If Java or the package is
  missing, it falls back to PyMuPDF without changing the rest of the system.

## Step 3: Ask an answerable question

Type a question the document clearly answers. For the Terms and Conditions PDF, a
good one is:

> How many days notice is given before material changes to the Terms take effect?

The answer area shows the answer grounded in the document, with page citation tags
(for example p. 9) and the top similarity score.

Talking points (the query path):

- The app retrieves the top 3 chunks by similarity.
- The top score is above the threshold, so the LLM is called with ONLY the
  retrieved context and a system prompt that forbids outside knowledge.
- Citations come straight from the retrieved chunks' metadata (page number and
  chunk id), not from the model. So the citation is trustworthy.

## Step 4: Ask an unanswerable question (the gate)

Type a question the document does not answer. For the Terms and Conditions PDF:

> Who won the FIFA World Cup in 2018?

The answer area shows "I couldn't find this in the document." in a distinct style,
with no citations, and the top similarity score is shown.

Talking points (the primary "I don't know" mechanism):

- This is the most important design decision. The score gate is the PRIMARY
  control. The top retrieved similarity is below the tuned threshold, so the LLM
  is NOT called at all. There is no chance for the model to make something up.
- The threshold was tuned against real scores on this document: answerable
  questions clustered around 0.49 to 0.54 and unanswerable around 0.39 to 0.42,
  a clean gap. The threshold sits at 0.45, the center of that gap.
- The threshold is corpus-dependent because cosine scores are not calibrated, so
  it would be re-tuned for a different document set.

## Step 5 (optional): Show the log

Open `app.log`. Every query is one JSON line with the user query, retrieved chunk
ids, the unknown flag, latency, and the top similarity score. Point out that the
gated "I don't know" query in Step 4 is still logged, with its retrieved chunk ids
and score, even though the LLM was never called. Those are the records we most
want for tuning.

## Questions you may be asked, and short answers

- "How do you stop hallucination?" The score gate. If retrieval is not confident
  enough, the model is never called. The system prompt is a backstop, not the
  primary control, and we do not string-match the model output.
- "Why not text-embedding-004 as specified?" It returns 404 on this API key. The
  live model list offered `gemini-embedding-001`, which is verified working on the
  free tier, so the app uses it. Scores depend on the embedding model, so the
  threshold was tuned against it.
- "What if a chunk spans two pages?" It is tagged with the page it starts on,
  using the node's start character offset against the page offset map.
- "What about complex PDFs or no Java?" The OpenDataLoader route is isolated and
  removable. Any failure falls back to PyMuPDF with the same data shape.
