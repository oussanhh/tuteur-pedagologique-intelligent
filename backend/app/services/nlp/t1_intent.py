"""
T1 — Classification d'intention.
Identifie l'une des 5 intentions possibles à partir du message de l'apprenant.
Utilise Claude Haiku (LLM rapide) avec sortie JSON validée.
"""
from __future__ import annotations

import json
import re
from enum import Enum
from typing import Optional

import structlog
from app.services.prompt_loader import load_prompt, load_prompt_map
from pydantic import BaseModel, field_validator

from app.services.llm_gateway import llm_gateway

log = structlog.get_logger()


class Intent(str, Enum):
    EXPLANATION = "explication"       # BF1 : demande d'explication d'une notion
    REFORMULATION = "reformulation"   # BF2 : demande de reformulation
    EXERCISE = "exercice"             # BF3 : demande d'exercice
    ANSWER = "reponse"                # BF4 : réponse à corriger
    HELP = "aide"                     # BF6 : demande d'aide / indice
    OFF_TOPIC = "hors_sujet"          # Hors périmètre


class IntentResult(BaseModel):
    intent: Intent
    confidence: float
    reasoning: str

    @field_validator("confidence")
    @classmethod
    def clamp_confidence(cls, v: float) -> float:
        return max(0.0, min(1.0, v))


INTENT_PROMPT = """Tu es un classificateur d'intentions pour un tuteur de mathématiques.

Identifie l'intention de ce message parmi les cinq catégories suivantes :
- "explication" : l'apprenant veut comprendre une notion (ex: "explique-moi les fractions")
- "reformulation" : l'apprenant n'a pas compris et veut une autre explication (ex: "je ne comprends pas", "peux-tu expliquer autrement")
- "exercice" : l'apprenant veut s'entraîner (ex: "donne-moi un exercice", "je veux pratiquer")
- "reponse" : l'apprenant soumet une réponse à corriger (ex: "j'ai trouvé x=4", "voici mon calcul")
- "aide" : l'apprenant est bloqué et demande de l'aide (ex: "je suis bloqué", "donne-moi un indice", "donne-moi la réponse")
- "hors_sujet" : le message n'est pas lié aux mathématiques ou à l'apprentissage

Réponds UNIQUEMENT en JSON valide :
{"intent": "...", "confidence": 0.0 à 1.0, "reasoning": "..."}

Message à classifier :
<message>
{message}
</message>"""
INTENT_PROMPT = load_prompt("t1_intent.txt", INTENT_PROMPT)


async def classify_intent(message: str) -> IntentResult:
    """
    T1 : Classification d'intention.
    La réponse de l'élève est traitée comme une DONNÉE (balises <message>).
    """
    prompt = INTENT_PROMPT.format(message=message[:2000])  # Limite taille

    try:
        response = await llm_gateway.complete_fast(
            prompt=prompt,
            max_tokens=200,
            temperature=0.0,
        )
        # Extraire le JSON de la réponse
        data = _extract_json(response)
        result = IntentResult(**data)
        log.info("T1 intent classified", intent=result.intent, confidence=result.confidence)
        return result

    except Exception as exc:
        log.error("T1 classification failed", error=str(exc))
        raise RuntimeError("Le modèle IA n'a pas pu classifier le message.") from exc


def classify_intent_deterministic(message: str) -> Optional[Intent]:
    """
    Règles déterministes rapides avant appel LLM.
    Retourne None si aucune règle ne s'applique.
    """
    msg = message.lower().strip()

    # Demande de réponse directe (O4 : doit recevoir un indice en premier)
    direct_solution_patterns = [
        r"\bdonne.moi la r[eé]ponse\b",
        r"\bquelle est la solution\b",
        r"\br[eé]soudre pour moi\b",
        r"\bfais.le [àa] ma place\b",
    ]
    for pattern in direct_solution_patterns:
        if re.search(pattern, msg):
            return Intent.HELP  # Redirige vers aide progressive (palier 1)

    return None


def _extract_json(text: str) -> dict:
    """Extrait le premier objet JSON valide d'une chaîne."""
    # Cherche un bloc JSON entre accolades
    match = re.search(r"\{[^{}]+\}", text, re.DOTALL)
    if match:
        return json.loads(match.group())
    # Tente de parser directement
    return json.loads(text.strip())
