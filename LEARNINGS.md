# Learnings

Build failures, fixes, generated-code notes, and developer decisions. Updated as
work happens. The last two sections separate what the agent generated from what I
(the developer) decided and own, because the assignment grades that separation.

## Task 1: Project Skeleton And Tooling

### venv was on Python 3.14, rebuilt on 3.11
The scaffolded `venv` used Python 3.14.5 (the system default). CLAUDE.md sets the
baseline at Python 3.11+, and 3.14 is new enough that heavy dependencies like
ChromaDB and LlamaIndex may not have prebuilt wheels yet, which would block later
tasks (ingestion, vector store). The venv was empty (only pip), so rebuilding cost
nothing. Recreated it with `/usr/bin/python3.11` to give the whole build a stable
base. This is an environment choice, not a stack change.

### Health test: red before green
Wrote `tests/test_health.py` first. It failed at collection with
`ModuleNotFoundError: No module named 'app.main'` because the app did not exist
yet. That is the expected TDD red phase, not a bug. Added the minimal FastAPI app
with a `/health` endpoint returning `{"status": "ok"}` and the test passed.

### Starlette TestClient deprecation warning broke pristine test output
Running the health test produced a `StarletteDeprecationWarning` from
`starlette.testclient` ("Using `httpx` with `starlette.testclient` is deprecated").
This comes from the third-party library, not our code. Added a targeted
`filterwarnings` entry in `pytest.ini` to ignore exactly that message.

First attempt used `ignore:...:DeprecationWarning` with the literal message
including backticks; it did not match (category/escaping mismatch). Fixed by
dropping the category and using a message-only regex with `.` standing in for the
backtick characters: `ignore:Using .httpx. with .starlette.testclient. is deprecated`.
Test output is now clean (1 passed, no warnings).

### Deferred the heavy install, then installed everything up front
For Task 1 I initially installed only the web and test dependencies (fastapi,
uvicorn, python-multipart, pytest, httpx), planning to add LlamaIndex/ChromaDB with
the tasks that use them. The developer overrode this and directed a full
`requirements.txt` install before Task 2, so any wheel or dependency wall would
surface while nothing was built on top. That was the better call (see next
section). Recorded here as a decision that was reconsidered.

## Dependencies And Environment

### Full dependency install verified on Python 3.11 before building further
Installed all of `requirements.txt` up front. Everything installed from prebuilt
wheels on 3.11 (no source builds, no failures): chromadb 1.5.9,
llama-index-core 0.14.22, pymupdf 1.27.2.3, and the Gemini integrations. Then
imported every critical module to confirm it loads on 3.11.15.

### Swapped EOL google-generativeai integrations for google-genai
The first Gemini integrations I picked, `llama-index-llms-gemini` and
`llama-index-embeddings-gemini`, both pull in the `google-generativeai` SDK, which
now emits a hard `FutureWarning`: "All support for the google.generativeai package
has ended... switch to the google.genai package." It still imports, but it is EOL
and the newest Gemini Flash models (2.5+) are served through the new `google-genai`
SDK, while CLAUDE.md fixes the LLM as the "latest Gemini Flash model."

I surfaced this to the developer, who decided to switch. Replaced them with the
maintained integrations `llama-index-llms-google-genai` (0.9.5) and
`llama-index-embeddings-google-genai` (0.5.1), which use `google-genai` (2.8.0) and
still support `text-embedding-004`. Uninstalled the old packages and the orphaned
`google-generativeai` / `google-ai-generativelanguage`. Re-verified: all critical
modules import on Python 3.11.15 with no EOL warning. Only a benign third-party
`DeprecationWarning` from chromadb's use of `importlib.metadata` remains; it is not
from our code. The stack is unchanged (LlamaIndex + Gemini + ChromaDB +
text-embedding-004), only the integration package is the maintained one.

### Import-verification script tripped over the zsh glob
My first import-check was a `python -c '...'` one-liner. The shell (zsh) tried to
glob the `(warns)` substring inside the script and failed with "no matches found".
This was a shell-quoting issue in my own command, not a code or dependency problem.
Resolved by writing the check to a temp file (`/tmp/verify_imports.py`) and running
that instead. Noted for completeness.

## Task 2: Configuration

### Config test: red before green
Wrote `tests/test_config.py` first. It failed with
`ModuleNotFoundError: No module named 'app.config'` (expected TDD red phase). Added
`app/config.py` and all 7 config tests passed, full suite 8 passed clean.

### Configuration choices the agent made
The plan said "centralized settings" without naming a mechanism. Used
`pydantic-settings` `BaseSettings` so the values live in one object and
`GEMINI_API_KEY` loads from the environment or `.env`. Specific choices:

- `llm_model = "gemini-2.5-flash"`. CLAUDE.md fixes the LLM as the "latest Gemini
  Flash model" without naming a version. Picked a Flash id and isolated it in one
  setting so updating it is a one-line change, as the plan requires. (Later
  corrected to `gemini-3.5-flash`, the current free-tier Flash; that is the value
  in use everywhere now.)
- `score_threshold = 0.5`. A deliberate placeholder. The plan tunes this in Task 12
  from logged similarity scores; it is read from this single setting in Task 9.
- `gemini_api_key` defaults to `""` so config import does not fail without a key,
  letting tests and tooling run keyless. The ingestion and query paths still need a
  real key at call time.

Nothing broke in Task 2.

## Task 5: Complex Extraction Route With Fallback

### OpenDataLoader installed and ran successfully on this Fedora machine
The setup was time-boxed because OpenDataLoader needs Java and might not run on
Fedora. What actually happened:

- Java check: OpenJDK 25 JRE is present (`java -version` works), `JAVA_HOME` unset,
  no `javac` (JRE only, which is enough since the tool ships a prebuilt jar).
- `pip install opendataloader-pdf` succeeded (version 2.4.7, a 22.6 MB wheel that
  bundles the jar). No source build, no Java compiler needed.
- A minimal real extraction worked. The package's current API is
  `convert(input_path, output_dir=..., format="text", text_page_separator=...)`.
  Using a separator of `\n<<<ODL-PAGE %page-number%>>>\n`, it wrote a `.txt` with
  per-page markers and correct page numbers, which the route parses back into
  `PageText` records.

So OpenDataLoader is the real complex route here, no fallback needed on this
machine. One API gotcha: `to_stdout=True` writes to the real stdout file
descriptor of the Java subprocess, so Python's `contextlib.redirect_stdout` does
not capture it. Switched to `output_dir` plus reading the produced `.txt` file,
which is reliable.

### PyMuPDF fallback covers the case where OpenDataLoader cannot run
Per the isolation requirement, `OpenDataLoaderExtractor.extract` catches any
failure from the OpenDataLoader path (missing package, missing Java,
`CalledProcessError`, or empty output) and falls back to `_extract_with_pymupdf`,
which returns the same `PageText` shape with `route="pymupdf"`. The OpenDataLoader
call is imported lazily inside `_convert`, so the module stays importable and the
app keeps running even if the package is removed. Tests cover success (mocked Java
boundary), failure-to-fallback (mocked), the fallback empty-text error, and a
guarded real run that actually executes Java and is skipped where it is
unavailable. Added `opendataloader-pdf` to `requirements.txt` with a note that it
is optional and falls back to PyMuPDF.

## Task 6: Ingestion And Chunking

### Page numbers survive chunking via node start offsets, not substring matching
To let chunks span page boundaries (so short pages merge into richer chunks),
pages are concatenated into one combined text stream and split once with
`SentenceSplitter`. The risk was losing the page number. Probed the splitter and
found each resulting node carries an exact `start_char_idx` into the source text.
So the route records where each page begins in the combined stream and maps every
node's `start_char_idx` back to a page (`_page_for_offset`, last page whose start
is at or before the offset). This is exact and avoids fragile substring matching
against whitespace-normalized chunk text.

### A failing test clarified the start-page rule (short trailing pages get absorbed)
First version of the "later page" test assumed a short page-2 sentence would start
its own chunk and be tagged page 2. It failed: the chunk holding the page-2 marker
had `start_char_idx=17500` while page 2 began at offset 20001. The splitter had
absorbed the short trailing page-2 sentence into the FINAL page-1 chunk, which
starts on page 1. Under our rule ("tag with the page where the chunk STARTS") that
chunk is correctly page 1, so the implementation was right and the test assumption
was wrong. Rewrote the test to make page 2 long enough to begin its own chunk and
to assert that any chunk whose start offset lands within page 2 is tagged page 2.

Takeaway worth saying on the demo call: the start-page rule means a short page can
end up represented only inside a chunk tagged with the previous page. That is the
intended trade-off of allowing cross-page chunks; it is not a bug.

## Task 7: Gemini Embeddings And ChromaDB Storage

### text-embedding-004 returns 404 on the live API; switched to gemini-embedding-001
The unit tests mock embeddings, but the required real smoke check failed against
the live Gemini API:

```
google.genai.errors.ClientError: 404 NOT_FOUND.
models/text-embedding-004 is not found for API version v1beta, or is not
supported for embedContent.
```

`ListModels` on this key showed the available embedding models are
`gemini-embedding-001`, `gemini-embedding-2`, and `gemini-embedding-2-preview`;
`text-embedding-004` is not present at all. A real `embedContent` call with
`gemini-embedding-001` succeeded and returned a 3072-dimension vector. Per the
developer's decision, changed `embedding_model` from the originally specified
`text-embedding-004` (unusable here) to `gemini-embedding-001` (verified working,
free tier). Updated `app/config.py`, the config test, `CLAUDE.md`, and
`ARCHITECTURE.md` to record the change and the reason.

Important consequence: similarity scores are produced by this embedding model, so
the Task 12 score threshold (the primary "I don't know" gate) MUST be tuned
against `gemini-embedding-001`'s actual score distribution, not against any
text-embedding-004 assumption. Also note the dimensionality is 3072 here versus
text-embedding-004's 768; the score gate is what matters for behavior, not the raw
dimension.

### ChromaDB in-memory client is a process-wide singleton
While writing storage tests, two tests failed because data leaked across
`index_nodes` calls. Probing showed `chromadb.EphemeralClient()` returns a shared
`SharedSystemClient` keyed on the identifier "ephemeral"; every call with default
settings reuses the same in-memory system, and constructing one with different
settings even raises "An instance of Chroma already exists for ephemeral with
different settings." So `get_or_create_collection(name)` accumulates data across
ingestions. Fixed by making `index_nodes` clear the collection's contents before
adding, giving replace-on-ingest (single-document, session-local) semantics, and
rewrote the test to assert that re-indexing replaces the prior document. Tests
that need isolation pass distinct collection names. Added a `filterwarnings` entry
for the benign opentelemetry `SelectableGroups` deprecation that chromadb pulls in.

## Task 9: Query Service

### Verified retrieval score orientation before building the gate
The score gate's correctness depends on what the retrieval score means. Probed the
real embedding + ChromaDB path: scores are oriented higher = more similar (Eiffel
question 0.557 > unrelated 0.424 against an Eiffel chunk). So the gate
`top_score < threshold -> "I don't know"` is correctly oriented. The gate is
applied BEFORE any LLM call; the context-only system prompt is the documented
second layer, not the primary mechanism.

### Smoke check shows the default 0.5 threshold is miscalibrated for gemini-embedding-001
Real-embedding retrieval over a 3-topic document (LLM mocked), threshold 0.5:

```
top_score=0.5289  ANSWER   How tall is the Eiffel Tower?        (in-doc, correct)
top_score=0.4695  UNKNOWN  How long is the Great Wall of China? (in-doc, WRONG)
top_score=0.3880  UNKNOWN  boiling point of mercury in kelvin   (off-doc, correct)
```

The gate mechanism is correct (the mocked LLM was called exactly once, only for
the passing question), but 0.5 is too high: it rejected a genuine in-document
question scoring 0.4695. With gemini-embedding-001, in-document top scores here
cluster around 0.47-0.53 and off-document around 0.39, so the threshold should sit
near 0.42-0.46. Did NOT change the threshold now; Task 12 tunes it with the proper
procedure and records the chosen value and score ranges. This is direct evidence
for why the threshold must be tuned per embedding model.

## Task 12 (early): Score Threshold Tuned To 0.45

Tuned the primary "I don't know" gate against real `gemini-embedding-001` scores
on the uploaded sample document (a 9-page Terms and Conditions template, 7 chunks).
Ran five clearly-answerable and five clearly-unanswerable questions and recorded
each question's top retrieval similarity score:

- Answerable (in-document): 0.4948, 0.5183, 0.5413, 0.5030, 0.5239
  -> cluster 0.4948-0.5413
- Unanswerable (off-document): 0.4153, 0.3940, 0.3931, 0.4145, 0.4134
  -> cluster 0.3931-0.4153

The two clusters are cleanly separated with no overlap (gap 0.4153 to 0.4948). Set
`score_threshold = 0.45`, the center of that gap, so there is margin against both
error types: false rejects of real questions and false accepts of off-document
questions, allowing for score variation in untested questions and documents.

Important caveat: this is corpus-dependent. Cosine similarity scores from the
embedding model are not calibrated to an absolute scale, so the threshold would
need re-tuning for a different document set (and it is already specific to
`gemini-embedding-001`; a different embedding model would shift the scores again).
This also retired the earlier finding that the 0.5 default was too high: 0.5 would
have rejected the answerable "Affiliate" question (0.4948).

## Task 12: Serve The Page And End-To-End Confirmation

FastAPI serves `static/index.html` at `/` via a `FileResponse` (assets are inlined
so no `StaticFiles` mount is needed). Ran the first real end-to-end pass through
`TestClient` with no mocks, which is also the first time the Gemini Flash LLM
(`gemini-3.5-flash`) was actually called:

```
GET /        -> 200 (page served)
POST /upload -> 200 test.pdf: 9 pages, 7 chunks (real gemini-embedding-001)
ANSWERABLE   -> is_unknown=False top_score=0.5407
   answer: "...at least 30 days' notice will be provided before material changes..."
   citations: pages 9, 7, 3
UNANSWERABLE -> is_unknown=True  top_score=0.3938  (gated, canned answer, no LLM)
```

Confirms the whole demo path: page, upload + real embeddings + storage, retrieval,
the 0.45 score gate (answerable 0.5407 passed, unanswerable 0.3938 gated), the real
Gemini Flash answer grounded in context with page citations, and the canned
response for off-document questions. The developer will run the browser flow and
tune against more documents before finalizing.

## Frontend Error Handling And The Transient 503

The free tier returns transient 503s. During a live end-to-end run the Gemini Flash
call raised `ServerError: 503 UNAVAILABLE` ("This model is currently experiencing
high demand"), and the google-genai SDK retried it automatically (tenacity-based
retry) so the query still returned 200. So most transient 503s are absorbed below
the app and never reach the user.

The frontend maps any failed request to a friendly inline notice and never shows a
raw error or stack trace: 503 and 429 map to "The model is busy right now, please
try again in a moment."; 4xx responses show the backend's own friendly message
(for example "Only PDF files are supported."); network failures and invalid JSON
map to "Something went wrong, please try again." Notices clear on the next action.
The Ask button is disabled in flight to block double-submits, and the upload button
shows an "Indexing..." state.

Honest scope note: the backend does not yet translate an exhausted-retry Gemini 503
into an HTTP 503, so if retries are exhausted the endpoint returns 500 and the
frontend shows the generic message rather than the "model is busy" one. The "busy"
message is wired and ready; making it reliably reachable would need a small
try/except in `/query`. That was left out of the styling pass on purpose.

## Documentation Run: A Real Retrieval Miss Worth Being Honest About

While capturing real sample questions for the docs, one answerable question
exposed a genuine limitation. "What is the minimum age required to use the
Service?" scored 0.5186 (above the 0.45 gate, so the LLM was called), but the
answer came back as "I cannot find the minimum age... in the provided document."
The document does state "You represent that you are over the age of 18" on page 2,
but that exact sentence was not inside the three retrieved chunks. The context-only
system prompt then correctly made the model decline rather than answer from outside
knowledge.

Two takeaways: the second layer (the prompt guard) works even when the score gate
passes, and a fact can be present in the document yet miss the top-3 retrieval
window. This is an honest limitation of fixed top-k retrieval with this chunking,
not a bug. The hierarchical splitter noted as a future refinement, or a larger
top-k, would reduce these misses.

## What The Agent Generated

Code and autonomous choices produced by the agent, to be reviewed and understood
before the demo:

- All scaffolding and code so far: `app/__init__.py`, `app/main.py` (`/health`),
  `app/config.py`, the extraction package (`base.py`, `llama_pdf.py`,
  `opendataloader_pdf.py`), `app/ingestion.py` (chunking), the tests,
  `pytest.ini`, `requirements.txt`, `.env.example`.
- The chunking design: concatenate pages, split once with `SentenceSplitter`, and
  tag each chunk's start page from the node `start_char_idx`, plus unique
  per-ingestion chunk ids.
- The storage design in `app/ingestion.py`: `build_embed_model` (Gemini
  embeddings) and `index_nodes` (session-local in-memory ChromaDB with inline
  metadata and replace-on-ingest).
- The upload API (`app/main.py` `/upload`), `app/models.py` (`UploadResponse`),
  and `app/state.py` (session singleton). Uses a `get_embed_model` FastAPI
  dependency so tests inject a fake embedding while real extraction, chunking and
  Chroma storage run for real.
- The query service (`app/query.py`): `retrieve`, the score gate, the context-only
  Gemini Flash call, and `QueryResult` with citations. The `/query` endpoint uses
  a `get_llm` dependency so tests inject a fake LLM and assert it is not called
  when the gate fires. `retrieve_fn` is injectable so gate tests control scores.
- Per-query file logging (`app/logging_config.py`): a dedicated, non-propagating
  query logger and `log_query_record` that writes one JSON record per query (query,
  retrieved chunk IDs, unknown flag, latency_ms, top_score). `answer_query` logs
  once per query for both paths, so gated "I don't know" queries are recorded with
  their retrieved chunk IDs even though the LLM is not called.
- The static frontend (`static/index.html`): single page, vanilla JS/CSS, dark
  theme with a widescreen two-column layout (controls on the left, answer panel on
  the right). Question input and Ask button start disabled and are enabled only
  after a successful upload; the gated "I couldn't find this in the document"
  answer renders in a distinct amber style with no citation tags; answered queries
  show page + chunk-id citation tags and the top similarity score. Loading state
  shows animated dots and "Searching the document..." with the Ask button disabled
  to block double-submit; the upload button shows an "Indexing..." state. Any
  failed request maps to a friendly inline notice (503/429 -> "model is busy",
  4xx -> the backend's own message, everything else -> generic), never a raw
  error. One frontend test assertion was over-literal (expected
  `accept=".pdf"` exactly; the page uses the more robust
  `accept=".pdf,application/pdf"`) and was loosened to match the intent.
- Serving the page (`app/main.py` `GET /` via `FileResponse`) and the end-to-end
  wiring of the demo path.
- The project documentation drafts: `README.md`, `DEMO_SCRIPT.md`, the real-run
  sample questions and answers in `TEST_CASES.md`, and this `LEARNINGS.md`. The
  sample Q&A and all score numbers come from real runs against the sample document,
  not invented.
- The complex route's design: OpenDataLoader via the `convert(...)` text API with
  a page-number separator, the lazy-import isolation seam, and the PyMuPDF
  fallback returning the same shape.
- The decision to rebuild the venv on Python 3.11 (done proactively, then reported).
- The `pytest.ini` warning filter and its two-attempt fix.
- The recommendation to move off the EOL `google-generativeai` SDK (surfaced as a
  choice; the developer decided).
- The config mechanism (`pydantic-settings`) and the picked defaults: the Flash
  model id, the `0.5` placeholder threshold, the optional API key, and the Chroma
  collection / upload dir / log file names.

## What The Developer Decided

Decisions the developer made and owns:

- The fixed stack, pipeline, and fixed values, authored in CLAUDE.md and the plan:
  Python 3.11+, FastAPI, LlamaIndex, Gemini, ChromaDB; chunk_size 800,
  chunk_overlap 100, top_k 3, embedding model `text-embedding-004`; and the design
  that the retrieval score gate is the primary "I don't know" mechanism.
- Test-first discipline and the per-task "build, show, stop for review" cadence.
- Building directly on the `master` branch.
- Switching to the maintained `google-genai` integrations after the agent flagged
  the EOL warning.
- Setting `llm_model` to `gemini-3.5-flash` (verified current free-tier Flash).
- Switching the embedding model to `gemini-embedding-001` after the real call
  proved `text-embedding-004` is unavailable on this key, and accepting the
  consequent change to the fixed spec and docs.
- Installing the full `requirements.txt` up front and verifying every import,
  rather than deferring the heavy dependencies.
- Time-boxing the OpenDataLoader/Java setup: probe for Java, attempt install and a
  minimal real extraction, and if any of that failed, stop and rely on the PyMuPDF
  fallback rather than chase a Java install. (It ended up working, so OpenDataLoader
  is the active complex route.)
- Setting the score threshold to `0.45` after reviewing the real tuning data: the
  center of the gap between the answerable cluster (0.4948-0.5413) and the
  unanswerable cluster (0.3931-0.4153), chosen for margin against both false
  rejects and false accepts.
- Gathering a wider tuning pass (five answerable, five unanswerable) on the real
  document before fixing the threshold, and requiring the dark-mode UI and
  friendly error handling.
