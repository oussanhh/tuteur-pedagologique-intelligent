"""
T4 — Génération d'explications et reformulation.
Format obligatoire : définition, exemple, erreur fréquente, question. BF1, BF2.
"""
from __future__ import annotations

import hashlib
import json
import time
from collections import OrderedDict
from typing import AsyncIterator, Optional

import structlog
from app.services.prompt_loader import load_prompt, load_prompt_map

from app.core.config import settings
from app.services.llm_gateway import llm_gateway
from app.services.rag.retrieval import retrieve_context

log = structlog.get_logger()

_EXPLANATION_CACHE_TTL_SECONDS = 6 * 60 * 60
_EXPLANATION_CACHE_MAX_ENTRIES = 256
_explanation_cache: OrderedDict[str, tuple[float, str]] = OrderedDict()


EXPLAIN_PROMPT = """Tu es un tuteur de mathématiques bienveillant et pédagogue pour un(e) élève de {level}.

Explique la notion suivante : **{topic}**

{context_section}

Tu dois OBLIGATOIREMENT répondre dans ce format structuré, en français :

## 1. Définition
[Définis la notion en termes simples, adaptés au niveau {level}]

## 2. Exemple résolu
[Montre un exemple complet, étape par étape]

## 3. Erreur fréquente à éviter
[Mentionne UNE erreur typique que les élèves font souvent]

## 4. Question de vérification
[Pose UNE courte question pour vérifier que l'élève a compris]

Utilise des formules mathématiques claires (notation standard).
Reste concis et pédagogique."""
EXPLAIN_PROMPT = load_prompt("t4_explain.txt", EXPLAIN_PROMPT)


REFORMULATE_PROMPT = """Tu es un tuteur de mathématiques bienveillant pour un(e) élève de {level}.

L'élève n'a pas compris ton explication précédente sur : **{topic}**

Explication précédente à reformuler (ne la répète pas mot pour mot) :
{previous_explanation}

Explique à nouveau la notion, mais cette fois :
- Utilise des mots encore plus simples
- Propose UNE analogie du quotidien (si possible)
- Décompose le raisonnement en étapes encore plus petites
- Choisis un AUTRE exemple que l'explication précédente

{context_section}

Format OBLIGATOIRE :

## 1. Définition simplifiée
[Version encore plus simple qu'avant]

## 2. Analogie
[Une comparaison avec quelque chose du quotidien]

## 3. Nouvel exemple résolu
[Un exemple différent, encore plus guidé]

## 4. Question de vérification
[Une question simple pour vérifier la compréhension]"""
REFORMULATE_PROMPT = load_prompt("t4_reformulate.txt", REFORMULATE_PROMPT)


async def generate_explanation(
    topic: str,
    level: str,
    class_id: Optional[str] = None,
    subject: str = "mathematiques",
) -> AsyncIterator[str]:
    """
    T4 : Génère une explication en streaming.
    Récupère d'abord le contexte RAG (T3).
    """
    # T3 : Recherche RAG des passages pertinents
    context = ""
    if class_id:
        passages = await retrieve_context(
            query=f"explication {topic}",
            class_id=class_id,
            top_k=4,
        )
        if passages:
            context = "\n\n".join([
                f"**{p['heading'] or 'Extrait du cours'}** :\n{p['content']}"
                for p in passages
            ])

    context_section = (
        f"Voici des extraits du cours validé à utiliser :\n{context}"
        if context
        else "Aucun cours spécifique disponible. Utilise tes connaissances générales."
    )

    prompt = EXPLAIN_PROMPT.format(
        level=level,
        topic=topic,
        context_section=context_section,
    )

    # Le contexte (y compris les extraits validés) et la classe font partie de la clé :
    # aucune explication liée au cours d'une classe n'est réutilisée dans une autre.
    cache_key = hashlib.sha256(json.dumps(
        {
            "version": 1,
            "topic": topic.strip().casefold(),
            "level": level.strip().casefold(),
            "class_id": class_id,
            "model": settings.active_llm_model,
            "prompt": prompt,
        },
        ensure_ascii=False,
        sort_keys=True,
    ).encode("utf-8")).hexdigest()
    cached = _get_cached_explanation(cache_key)
    if cached is not None:
        log.info("T4 explanation cache hit", topic=topic, class_id=class_id)
        yield cached
        return

    full_response: list[str] = []

    async for chunk in llm_gateway.stream_main(prompt=prompt, max_tokens=1000):
        full_response.append(chunk)
        yield chunk
    if context:
        sources = sorted({
            f"{p.get('source_filename') or 'Cours'} — {p.get('heading') or 'Extrait'}"
            for p in passages
        })
        if sources:
            source_footer = "\n\n**Sources du cours :** " + "; ".join(sources)
            full_response.append(source_footer)
            yield source_footer

    response_text = "".join(full_response).strip()
    if response_text and not _is_provider_error(response_text):
        _cache_explanation(cache_key, response_text)


async def generate_reformulation(
    topic: str,
    level: str,
    previous_explanation: str = "",
    class_id: Optional[str] = None,
) -> AsyncIterator[str]:
    """
    T4 : Génère une reformulation différente de l'explication précédente.
    Ne répète pas la même réponse (BF2).
    """
    context = ""
    if class_id:
        passages = await retrieve_context(
            query=f"définition simple {topic} exemple",
            class_id=class_id,
            top_k=4,
        )
        if passages:
            context = "\n\n".join([
                f"**{p['heading'] or 'Extrait du cours'}** :\n{p['content']}"
                for p in passages
            ])

    context_section = (
        f"Extraits du cours :\n{context}"
        if context
        else "Aucun cours spécifique disponible."
    )

    prompt = REFORMULATE_PROMPT.format(
        level=level,
        topic=topic,
        previous_explanation=previous_explanation[:1500] if previous_explanation else "Aucune explication précédente disponible.",
        context_section=context_section,
    )

    async for chunk in llm_gateway.stream_main(prompt=prompt, max_tokens=1000):
        yield chunk
    if context:
        sources = sorted({
            f"{p.get('source_filename') or 'Cours'} — {p.get('heading') or 'Extrait'}"
            for p in passages
        })
        if sources:
            yield "\n\n**Sources du cours :** " + "; ".join(sources)


def clear_explanation_cache() -> None:
    """Vide le cache local, notamment pour les tests et le rechargement de contenus."""
    _explanation_cache.clear()


def _get_cached_explanation(cache_key: str) -> Optional[str]:
    item = _explanation_cache.get(cache_key)
    if item is None:
        return None
    expires_at, content = item
    if expires_at <= time.monotonic():
        _explanation_cache.pop(cache_key, None)
        return None
    _explanation_cache.move_to_end(cache_key)
    return content


def _cache_explanation(cache_key: str, content: str) -> None:
    _explanation_cache[cache_key] = (
        time.monotonic() + _EXPLANATION_CACHE_TTL_SECONDS,
        content,
    )
    _explanation_cache.move_to_end(cache_key)
    while len(_explanation_cache) > _EXPLANATION_CACHE_MAX_ENTRIES:
        _explanation_cache.popitem(last=False)


def _is_provider_error(content: str) -> bool:
    lowered = content.casefold()
    return any(marker in lowered for marker in (
        "aucun modèle ia n'est configuré",
        "service ia est temporairement indisponible",
        "quota api de ce fournisseur est épuisé",
        "quota ou la limite de débit ia est atteint",
    ))
