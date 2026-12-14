"""Data shapes for hybrid retrieval (AI2).

Pure data definitions: no database, no LLM, no network.
"""
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel


class RetrievalMode(str, Enum):
    """Which searches to run. Matches the AI Team Guide."""

    HYBRID = "hybrid"
    DENSE = "dense"
    KEYWORD = "keyword"


class Chunk(BaseModel):
    """One stored piece of course material (what AI1's ingestion produces).

    Mirrors the document_chunks table. document_name comes from
    documents.filename (a join in the real database).
    """

    id: str
    org_id: str
    course_id: str
    document_id: str
    document_name: str
    chunk_index: int
    page_number: Optional[int] = None  # TXT/MD files may have no page
    content: str
    token_count: int = 0
    embedding: Optional[List[float]] = None  # 1536 numbers in the real system


class RetrievedChunk(BaseModel):
    """One search result returned by retrieve()."""

    chunk_id: str
    document_id: str
    document_name: str
    page_number: Optional[int] = None
    content: str
    score: float  # final score (fused score in hybrid mode)
    keyword_rank: Optional[int] = None  # 1 = best; None if not in keyword results
    semantic_rank: Optional[int] = None  # 1 = best; None if not in semantic results

    def to_citation(self) -> Dict[str, Any]:
        """Citation in the format stored in tutor_messages.citations."""
        return {
            "chunk_id": self.chunk_id,
            "document": self.document_name,
            "page": self.page_number,
        }