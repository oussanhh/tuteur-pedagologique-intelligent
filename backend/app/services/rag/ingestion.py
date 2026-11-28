"""
Ingestion documentaire — Import des cours enseignant.
Extraction → Découpage (300 mots) → Embeddings BGE-M3 → pgvector.
"""
from __future__ import annotations

import os
import uuid
from pathlib import Path
from typing import Optional

import structlog

from app.core.config import settings

log = structlog.get_logger()


async def ingest_document(
    document_id: str,
    file_path: str,
    file_type: str,
    class_id: str,
    topic: str,
    level: str,
) -> dict:
    """
    Pipeline complet d'ingestion d'un document.
    1. Extraction du texte
    2. Conservation de la structure (titres)
    3. Découpage en passages ~300 mots
    4. Embeddings BGE-M3
    5. Stockage pgvector
    """
    from app.core.database import AsyncSessionLocal
    from app.models.course import DocumentChunk, CourseDocument
    from sqlalchemy import update

    result = {"success": False, "chunk_count": 0, "error": None}

    try:
        # 1. Extraction du texte
        log.info("Ingestion started", document_id=document_id, file_type=file_type)
        sections = await extract_text(file_path, file_type)

        if not sections:
            result["error"] = "Aucun texte extrait du document"
            return result

        # 2 & 3. Découpage en passages ~300 mots
        chunks = split_into_chunks(sections, target_words=300)
        log.info(f"Document split into {len(chunks)} chunks")

        # 4. Génération des embeddings
        from app.services.rag.retrieval import _get_embedder
        embedder = _get_embedder()

        async with AsyncSessionLocal() as session:
            # Marquer le document comme en cours d'indexation
            await session.execute(
                update(CourseDocument)
                .where(CourseDocument.id == uuid.UUID(document_id))
                .values(status="indexing")
            )
            await session.commit()

            # 5. Stockage dans pgvector
            chunk_count = 0
            for i, chunk in enumerate(chunks):
                embedding = None

                if embedder is not None:
                    try:
                        import asyncio
                        loop = asyncio.get_event_loop()
                        emb_output = await loop.run_in_executor(
                            None,
                            lambda c=chunk["content"]: embedder.encode(
                                [c], batch_size=1, max_length=512
                            )["dense_vecs"][0],
                        )
                        embedding = emb_output.tolist()
                    except Exception as emb_exc:
                        log.warning("Embedding failed for chunk", chunk_index=i, error=str(emb_exc))

                db_chunk = DocumentChunk(
                    document_id=uuid.UUID(document_id),
                    class_id=uuid.UUID(class_id),
                    topic=topic,
                    level=level,
                    chunk_index=i,
                    heading=chunk.get("heading"),
                    content=chunk["content"],
                    embedding=embedding,
                )
                session.add(db_chunk)
                chunk_count += 1

            # Marquer comme indexé
            await session.execute(
                update(CourseDocument)
                .where(CourseDocument.id == uuid.UUID(document_id))
                .values(status="indexed", chunk_count=chunk_count)
            )
            await session.commit()

        result["success"] = True
        result["chunk_count"] = chunk_count
        log.info("Ingestion complete", document_id=document_id, chunks=chunk_count)

    except Exception as exc:
        log.error("Ingestion failed", document_id=document_id, error=str(exc))
        result["error"] = str(exc)

        # Marquer comme erreur
        try:
            async with AsyncSessionLocal() as session:
                from sqlalchemy import update
                await session.execute(
                    update(CourseDocument)
                    .where(CourseDocument.id == uuid.UUID(document_id))
                    .values(status="error")
                )
                await session.commit()
        except Exception:
            pass

    return result


async def extract_text(file_path: str, file_type: str) -> list[dict]:
    """
    Extrait le texte avec conservation de la structure.
    Retourne une liste de sections {heading, content}.
    """
    file_type = file_type.lower()

    if file_type == "pdf":
        return await _extract_pdf(file_path)
    elif file_type in ("docx", "doc"):
        return await _extract_docx(file_path)
    else:
        raise ValueError(f"Type de fichier non supporté : {file_type}")


async def _extract_pdf(file_path: str) -> list[dict]:
    """Extraction PDF avec PyMuPDF."""
    import asyncio
    import fitz

    def _sync_extract():
        sections = []
        current_heading = None
        current_content = []

        doc = fitz.open(file_path)
        for page in doc:
            blocks = page.get_text("dict")["blocks"]
            for block in blocks:
                if block.get("type") != 0:  # Type 0 = texte
                    continue
                for line in block.get("lines", []):
                    for span in line.get("spans", []):
                        text = span.get("text", "").strip()
                        size = span.get("size", 10)
                        if not text:
                            continue

                        # Heuristique : texte de grande taille = titre
                        if size >= 14:
                            if current_content:
                                sections.append({
                                    "heading": current_heading,
                                    "content": " ".join(current_content),
                                })
                            current_heading = text
                            current_content = []
                        else:
                            current_content.append(text)

        if current_content:
            sections.append({
                "heading": current_heading,
                "content": " ".join(current_content),
            })

        doc.close()
        return sections

    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(None, _sync_extract)


async def _extract_docx(file_path: str) -> list[dict]:
    """Extraction DOCX avec python-docx."""
    import asyncio
    from docx import Document

    def _sync_extract():
        sections = []
        current_heading = None
        current_content = []

        doc = Document(file_path)
        for para in doc.paragraphs:
            text = para.text.strip()
            if not text:
                continue

            # Styles de titre Word
            if para.style.name.startswith("Heading"):
                if current_content:
                    sections.append({
                        "heading": current_heading,
                        "content": " ".join(current_content),
                    })
                current_heading = text
                current_content = []
            else:
                current_content.append(text)

        if current_content:
            sections.append({
                "heading": current_heading,
                "content": " ".join(current_content),
            })

        return sections

    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(None, _sync_extract)


def split_into_chunks(sections: list[dict], target_words: int = 300) -> list[dict]:
    """
    Découpe les sections en passages d'environ target_words mots.
    Préserve les titres pour le filtrage.
    """
    chunks = []

    for section in sections:
        heading = section.get("heading")
        content = section.get("content", "")
        words = content.split()

        if not words:
            continue

        # Découper en sous-passages si trop long
        for i in range(0, len(words), target_words):
            chunk_words = words[i : i + target_words]
            chunk_content = " ".join(chunk_words)

            # Conserver le titre de la section pour chaque sous-passage
            if heading and i == 0:
                chunk_content_with_heading = f"{heading}\n{chunk_content}"
            else:
                chunk_content_with_heading = chunk_content

            chunks.append({
                "heading": heading,
                "content": chunk_content_with_heading,
            })

    return chunks
