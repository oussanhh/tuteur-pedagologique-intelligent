"""
T2 — Extraction d'entités et liaison au programme.
Identifie la notion et le niveau, puis les relie au référentiel.
"""
from __future__ import annotations

import json
import re
from typing import Optional

import structlog
from app.services.prompt_loader import load_prompt, load_prompt_map
from pydantic import BaseModel

from app.services.llm_gateway import llm_gateway

log = structlog.get_logger()


# Référentiel de notions (programme de mathématiques collège/lycée)
MATH_TOPICS = {
    # Collège
    "fractions": {"level": "college", "keywords": ["fraction", "numérateur", "dénominateur", "diviser"]},
    "proportionnalite": {"level": "college", "keywords": ["proportionnel", "tableau", "quatrième proportionnelle"]},
    "equation_premier_degre": {"level": "college", "keywords": ["équation", "inconnue", "résoudre", "premier degré"]},
    "pythagore": {"level": "college", "keywords": ["pythagore", "hypoténuse", "carré"]},
    "trigonometrie_base": {"level": "college", "keywords": ["cosinus", "sinus", "tangente", "angle"]},
    "pourcentages": {"level": "college", "keywords": ["pourcentage", "taux", "augmentation", "diminution"]},
    "statistiques_base": {"level": "college", "keywords": ["moyenne", "médiane", "mode", "statistique"]},
    "geometrie_plane": {"level": "college", "keywords": ["triangle", "rectangle", "cercle", "périmètre", "aire"]},
    # Lycée
    "fonctions_second_degre": {"level": "lycee", "keywords": ["second degré", "parabole", "discriminant", "delta"]},
    "derivation": {"level": "lycee", "keywords": ["dérivée", "dériver", "tangente", "variation"]},
    "suites": {"level": "lycee", "keywords": ["suite", "arithmétique", "géométrique", "raison"]},
    "probabilites": {"level": "lycee", "keywords": ["probabilité", "loi", "variable aléatoire", "espérance"]},
    "logarithme": {"level": "lycee", "keywords": ["logarithme", "ln", "log"]},
    "exponentielle": {"level": "lycee", "keywords": ["exponentielle", "e^x"]},
    "vecteurs": {"level": "lycee", "keywords": ["vecteur", "coordonnées", "norme"]},
    "nombres_complexes": {"level": "lycee", "keywords": ["complexe", "imaginaire", "module"]},
    # Université
    "algebre_lineaire": {"level": "universite", "keywords": ["matrice", "vecteur propre", "déterminant"]},
    "analyse": {"level": "universite", "keywords": ["limite", "continuité", "intégrale", "série"]},
}


class EntityResult(BaseModel):
    topic_code: str
    topic_name: str
    level: str
    confidence: float
    context: Optional[str] = None


ENTITY_PROMPT = """Tu es un expert en programme scolaire de mathématiques français.

Extrait les informations suivantes du message :
1. La notion mathématique principale
2. Le niveau scolaire (college, lycee ou universite)
3. Le contexte pédagogique

Réponds UNIQUEMENT en JSON :
{{
  "notion": "nom court en snake_case",
  "notion_name": "nom lisible en français",
  "level": "college|lycee|universite",
  "confidence": 0.0 à 1.0,
  "context": "contexte optionnel"
}}

Message :
<message>
{message}
</message>"""
ENTITY_PROMPT = load_prompt("t2_entity.txt", ENTITY_PROMPT)


async def extract_entities(message: str, hint_topic: Optional[str] = None) -> EntityResult:
    """
    T2 : Extraction d'entités et liaison au référentiel.
    """
    # Recherche déterministe d'abord
    deterministic = _match_topic_deterministic(message)
    if deterministic and not hint_topic:
        return deterministic

    prompt = ENTITY_PROMPT.format(message=message[:2000])
    try:
        response = await llm_gateway.complete_fast(prompt=prompt, max_tokens=300, temperature=0.0)
        match = re.search(r"\{[^{}]+\}", response, re.DOTALL)
        if match:
            data = json.loads(match.group())
            topic_code = data.get("notion", hint_topic or "inconnu")
            # Normaliser le code
            topic_code = topic_code.lower().replace(" ", "_").replace("-", "_")
            known = MATH_TOPICS.get(topic_code)
            return EntityResult(
                topic_code=topic_code,
                topic_name=data.get("notion_name", topic_code),
                level=data.get("level", known["level"] if known else "college"),
                confidence=float(data.get("confidence", 0.7)),
                context=data.get("context"),
            )
    except Exception as exc:
        log.warning("T2 entity extraction failed", error=str(exc))

    # Fallback
    return EntityResult(
        topic_code=hint_topic or "notion_inconnue",
        topic_name=hint_topic or "Notion inconnue",
        level="college",
        confidence=0.3,
    )


def _match_topic_deterministic(message: str) -> Optional[EntityResult]:
    """Matching par mots-clés du référentiel."""
    msg = message.lower()
    best_match: Optional[tuple] = None
    best_count = 0

    for code, info in MATH_TOPICS.items():
        count = sum(1 for kw in info["keywords"] if kw in msg)
        if count > best_count:
            best_count = count
            best_match = (code, info)

    if best_match and best_count >= 1:
        code, info = best_match
        return EntityResult(
            topic_code=code,
            topic_name=code.replace("_", " ").title(),
            level=info["level"],
            confidence=min(0.6 + 0.1 * best_count, 0.9),
        )
    return None
