"""Session state for the running server.

Single-document, in-memory session: an upload replaces whatever was ingested
before. The query endpoint (Task 9) reads `index` from here. Not thread-safe and
not persisted, which matches the demo's session-local scope.
"""

from dataclasses import dataclass
from typing import Optional

from llama_index.core import VectorStoreIndex


@dataclass
class SessionState:
    index: Optional[VectorStoreIndex] = None
    filename: Optional[str] = None
    route: Optional[str] = None
    pages: int = 0
    chunk_count: int = 0

    def has_document(self) -> bool:
        return self.index is not None


session = SessionState()
