"""Small transparent retrieval layer over a versioned synthetic knowledge base."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

TOKEN_RE = re.compile(r"[\w-]+", re.UNICODE)
HEADING_RE = re.compile(r"^##\s+\[(?P<source_id>[^]]+)]\s+(?P<title>.+)$")


@dataclass(frozen=True, slots=True)
class KnowledgeChunk:
    source_id: str
    title: str
    text: str

    def to_dict(self, *, score: float) -> dict[str, object]:
        return {
            "source_id": self.source_id,
            "title": self.title,
            "text": self.text,
            "score": round(score, 4),
        }


def _tokens(value: str) -> set[str]:
    return {token.casefold().replace("ё", "е") for token in TOKEN_RE.findall(value)}


class KnowledgeBase:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.chunks = tuple(self._load(path))
        if not self.chunks:
            raise ValueError(f"knowledge base has no [SOURCE-ID] sections: {path}")

    @staticmethod
    def _load(path: Path) -> list[KnowledgeChunk]:
        chunks: list[KnowledgeChunk] = []
        source_id: str | None = None
        title = ""
        body: list[str] = []

        def flush() -> None:
            nonlocal source_id, title, body
            if source_id is not None:
                text = "\n".join(line for line in body if line.strip()).strip()
                chunks.append(KnowledgeChunk(source_id=source_id, title=title, text=text))
            source_id = None
            title = ""
            body = []

        for line in path.read_text(encoding="utf-8").splitlines():
            match = HEADING_RE.match(line)
            if match:
                flush()
                source_id = match.group("source_id")
                title = match.group("title").strip()
            elif source_id is not None:
                body.append(line)
        flush()
        return chunks

    def search(self, query: str, *, limit: int = 3) -> list[dict[str, object]]:
        query_tokens = _tokens(query)
        scored: list[tuple[float, KnowledgeChunk]] = []
        for chunk in self.chunks:
            source_tokens = _tokens(chunk.source_id)
            title_tokens = _tokens(chunk.title)
            body_tokens = _tokens(chunk.text)
            source_overlap = len(query_tokens & source_tokens)
            title_overlap = len(query_tokens & title_tokens)
            body_overlap = len(query_tokens & body_tokens)
            score = source_overlap * 4.0 + title_overlap * 2.0 + body_overlap
            if score > 0:
                scored.append((score, chunk))
        scored.sort(key=lambda item: (-item[0], item[1].source_id))
        return [chunk.to_dict(score=score) for score, chunk in scored[:limit]]

    def get(self, source_id: str) -> KnowledgeChunk:
        for chunk in self.chunks:
            if chunk.source_id == source_id:
                return chunk
        raise KeyError(source_id)
