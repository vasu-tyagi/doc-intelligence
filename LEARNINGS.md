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
