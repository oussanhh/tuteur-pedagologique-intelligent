"""
T3 — Recherche sémantique RAG.
BGE-M3 → pgvector (top 20) → bge-reranker-v2-m3 (top 4).
"""
from __future__ import annotations

from typing import Optional

import structlog

log = structlog.get_logger()

_embedder = None
_reranker = None


def _get_embedder():
    global _embedder
    if _embedder is None:
        try:
            from FlagEmbedding import BGEM3FlagModel
            import torch
            _embedder = BGEM3FlagModel("BAAI/bge-m3", use_fp16=torch.cuda.is_available())
            log.info("RAG BGE-M3 embedder initialized")
        except Exception as exc:
            log.warning("RAG BGE-M3 not available", error=str(exc))
            _embedder = "unavailable"
    return _embedder if _embedder != "unavailable" else None


def _get_reranker():
    global _reranker
    if _reranker is None:
        try:
            from FlagEmbedding import FlagReranker
            import torch
            _reranker = FlagReranker(
                "BAAI/bge-reranker-v2-m3", use_fp16=torch.cuda.is_available()
            )
            log.info("RAG reranker initialized")
        except Exception as exc:
            log.warning("RAG reranker not available", error=str(exc))
            _reranker = "unavailable"
    return _reranker if _reranker != "unavailable" else None


async def retrieve_context(
    query: str,
    class_id: Optional[str],
    topic: Optional[str] = None,
    top_k: int = 4,
) -> list[dict]:
    """
    T3 : Recherche les passages pertinents pour un élève.

    Flux :
    Question → embedding BGE-M3 → pgvector (top 20) → reranker (top 4)
    """
    if not class_id:
        return []

    try:
        from sqlalchemy import text
        from app.core.database import AsyncSessionLocal

        async with AsyncSessionLocal() as session:
            # Filtrage par classe (isolation entre classes BNF5)
            query_embedding = await _embed_query(query)
            if query_embedding is not None:
                sql = text("""
                SELECT
                    dc.id::text,
                    dc.content,
                    dc.heading,
                    dc.topic,
                    dc.level,
                    cd.filename AS source_filename,
                    1 - (dc.embedding <=> :embedding::vector) AS similarity
                FROM document_chunks dc
                LEFT JOIN course_documents cd ON cd.id = dc.document_id
                WHERE dc.class_id = :class_id
                {topic_filter}
                ORDER BY dc.embedding <=> :embedding::vector
                LIMIT 20
            """.format(
                topic_filter="AND dc.topic = :topic" if topic else ""
            ))
                params = {"embedding": str(query_embedding), "class_id": class_id}
            else:
                # Useful CPU-only fallback when the BGE model is not installed.
                # The pgvector path remains preferred whenever embeddings exist.
                sql = text("""
                    SELECT
                        dc.id::text,
                        dc.content,
                        dc.heading,
                        dc.topic,
                        dc.level,
                        cd.filename AS source_filename,
                        ts_rank_cd(
                            to_tsvector('french', coalesce(dc.content, '')),
                            websearch_to_tsquery('french', :query)
                        ) AS similarity
                    FROM document_chunks dc
                    LEFT JOIN course_documents cd ON cd.id = dc.document_id
                    WHERE dc.class_id = :class_id
                      AND to_tsvector('french', coalesce(dc.content, ''))
                          @@ websearch_to_tsquery('french', :query)
                    {topic_filter}
                    ORDER BY similarity DESC
                    LIMIT 20
                """.format(
                    topic_filter="AND dc.topic = :topic" if topic else ""
                ))
                params = {"query": query, "class_id": class_id}

            if topic:
                params["topic"] = topic

            result = await session.execute(sql, params)
            rows = result.fetchall()

        if not rows:
            return []

        passages = [
            {
                "id": row.id,
                "content": row.content,
                "heading": row.heading,
                "topic": row.topic,
                "level": row.level,
                "source_filename": row.source_filename,
                "similarity": float(row.similarity),
            }
            for row in rows
        ]

        # Reranking si disponible
        reranked = await _rerank(query, passages, top_k=top_k)
        log.info("T3 RAG retrieved", query_len=len(query), passages_returned=len(reranked))
        return reranked

    except Exception as exc:
        log.warning("T3 RAG retrieval failed", error=str(exc))
        return []


async def _embed_query(query: str) -> Optional[list[float]]:
    """Génère l'embedding de la requête avec BGE-M3."""
    embedder = _get_embedder()
    if embedder is None:
        # Fallback : embedding aléatoire pour les tests (si modèle non chargé)
        log.debug("Using random embeddings (BGE-M3 not available)")
        return None

    try:
        import asyncio
        loop = asyncio.get_event_loop()
        output = await loop.run_in_executor(
            None,
            lambda: embedder.encode([query], batch_size=1, max_length=512)["dense_vecs"][0],
        )
        return output.tolist()
    except Exception as exc:
        log.warning("Embedding generation failed", error=str(exc))
        return None


async def _rerank(query: str, passages: list[dict], top_k: int = 4) -> list[dict]:
    """
    Reranking avec bge-reranker-v2-m3.
    Garde les top_k passages les plus pertinents.
    """
    reranker = _get_reranker()
    if reranker is None or len(passages) <= top_k:
        return passages[:top_k]

    try:
        import asyncio

        pairs = [[query, p["content"]] for p in passages]
        loop = asyncio.get_event_loop()
        scores = await loop.run_in_executor(None, lambda: reranker.compute_score(pairs))

        for i, score in enumerate(scores):
            passages[i]["rerank_score"] = float(score)

        reranked = sorted(passages, key=lambda p: p.get("rerank_score", 0), reverse=True)
        return reranked[:top_k]

    except Exception as exc:
        log.warning("Reranking failed, using similarity order", error=str(exc))
        return sorted(passages, key=lambda p: p.get("similarity", 0), reverse=True)[:top_k]
