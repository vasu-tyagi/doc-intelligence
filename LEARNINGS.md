# Learnings

What broke during the build and how it was fixed. Updated as work happens.

## Task 1: Project Skeleton And Tooling

### venv was on Python 3.14, rebuilt on 3.11
The scaffolded `venv` used Python 3.14.5 (the system default). CLAUDE.md sets the
baseline at Python 3.11+, and 3.14 is new enough that heavy dependencies like
ChromaDB and LlamaIndex may not have prebuilt wheels yet, which would block later
tasks (ingestion, vector store). The venv was empty (only pip), so rebuilding cost
nothing. Recreated it with `/usr/bin/python3.11` to give the whole build a stable
base. This is an environment choice, not a stack change.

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

### Full dependency install verified on Python 3.11 before building further
Installed all of `requirements.txt` up front to surface wheel/dependency problems
while nothing was built on top. Everything installed from prebuilt wheels on 3.11
(no source builds, no failures): chromadb 1.5.9, llama-index-core 0.14.22,
pymupdf 1.27.2.3, and the Gemini integrations.

### Swapped EOL google-generativeai integrations for google-genai
The first Gemini integrations I picked, `llama-index-llms-gemini` and
`llama-index-embeddings-gemini`, both pull in the `google-generativeai` SDK, which
now emits a hard `FutureWarning`: "All support for the google.generativeai package
has ended... switch to the google.genai package." It still imports, but it is EOL
and the newest Gemini Flash models (2.5+) are served through the new `google-genai`
SDK, while CLAUDE.md fixes the LLM as the "latest Gemini Flash model."

Replaced them with the maintained integrations `llama-index-llms-google-genai`
(0.9.5) and `llama-index-embeddings-google-genai` (0.5.1), which use `google-genai`
(2.8.0) and still support `text-embedding-004`. Uninstalled the old packages and
the orphaned `google-generativeai` / `google-ai-generativelanguage`. Re-verified:
all critical modules import on Python 3.11.15 with no EOL warning. Only a benign
third-party `DeprecationWarning` from chromadb's use of `importlib.metadata`
remains; it is not from our code. The stack is unchanged (LlamaIndex + Gemini +
ChromaDB + text-embedding-004), only the integration package is the maintained one.
