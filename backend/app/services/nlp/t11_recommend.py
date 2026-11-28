"""T11 : Recommandations pédagogiques personnalisées par IA."""
from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession


RECOMMENDATION_PROMPT = """Tu es un tuteur pédagogique expert. Analyse les données de progression réelles d'un élève et génère des recommandations personnalisées.

DONNÉES RÉELLES DE L'ÉLÈVE :
{student_data}

Génère entre 2 et 5 recommandations pédagogiques concrètes et actionnables.
Chaque recommandation doit :
- S'appuyer UNIQUEMENT sur les données fournies (pas d'invention)
- Identifier une force ou une difficulté précise
- Proposer une action concrète
- Être formulée de façon encourageante et positive

Format de réponse : une recommandation par ligne, sans numérotation, sans tirets.
Langue : français.
Longueur par recommandation : 1 à 2 phrases maximum."""


# Cache mémoire simple avec expiration de 5 minutes par élève
_RECS_CACHE: dict[str, tuple[float, list[str]]] = {}

async def generate_recommendations(
    student_id,
    db: "AsyncSession",
    progresses: list = None,
    corrections: list = None,
) -> list[str]:
    """
    Génère des recommandations pédagogiques personnalisées basées sur les vraies données.
    Ne jamais inventer de données : tout s'appuie sur progresses et corrections réels.
    Utilise un cache en mémoire de 5 minutes pour accélérer les temps de réponse.
    """
    import time
    from app.services.llm_gateway import LLMGateway

    cache_key = str(student_id)
    now = time.time()
    if cache_key in _RECS_CACHE:
        cached_time, cached_recs = _RECS_CACHE[cache_key]
        if now - cached_time < 300:  # 5 minutes
            return cached_recs

    if not progresses:
        res = ["Continue à pratiquer régulièrement pour progresser !"]
        _RECS_CACHE[cache_key] = (now, res)
        return res

    # Si pas encore assez de données, calcul instantané sans appel LLM
    total_exercises_done = sum(p.total_exercises for p in progresses)
    if total_exercises_done < 2:
        res = _fallback_recommendations(progresses)
        _RECS_CACHE[cache_key] = (now, res)
        return res

    # Construire le résumé des données réelles
    lines = []
    for p in progresses:
        success_rate = round(p.total_successes / p.total_exercises * 100, 1) if p.total_exercises > 0 else 0
        lines.append(
            f"- Notion : {p.topic_name} | Niveau atteint : {p.current_level}/4 | "
            f"Exercices : {p.total_exercises} | Réussites : {p.total_successes} ({success_rate}%) | "
            f"Acquise : {'Oui' if p.is_acquired else 'Non'} | "
            f"Erreurs récentes : {', '.join(p.recent_errors[-5:]) if p.recent_errors else 'aucune'}"
        )

    student_data = "\n".join(lines) if lines else "Aucune donnée disponible."

    prompt = RECOMMENDATION_PROMPT.format(student_data=student_data)

    gw = LLMGateway()
    try:
        response = await gw.complete_fast(prompt, max_tokens=300)
        recs = [r.strip() for r in response.strip().split("\n") if r.strip()]
        result = recs[:4] if recs else _fallback_recommendations(progresses)
        _RECS_CACHE[cache_key] = (now, result)
        return result
    except Exception:
        # Fallback : recommandations basées sur les données sans IA
        result = _fallback_recommendations(progresses)
        _RECS_CACHE[cache_key] = (now, result)
        return result


def _fallback_recommendations(progresses: list) -> list[str]:
    """Recommandations de secours sans IA, basées sur les données réelles."""
    recs = []
    weak = [p for p in progresses if p.total_exercises > 0 and
            (p.total_successes / p.total_exercises) < 0.5]
    strong = [p for p in progresses if p.is_acquired]
    inactive = [p for p in progresses if not p.last_activity_at]

    if weak:
        worst = min(weak, key=lambda p: p.total_successes / max(p.total_exercises, 1))
        recs.append(
            f"Tu rencontres des difficultés sur « {worst.topic_name} » "
            f"(taux de réussite : {round(worst.total_successes / worst.total_exercises * 100)}%). "
            "Il est conseillé de revoir cette notion depuis le niveau 1."
        )
    if strong:
        recs.append(
            f"Bravo ! Tu as maîtrisé {len(strong)} notion(s) : "
            f"{', '.join([p.topic_name for p in strong[:3]])}. Continue ainsi !"
        )
    if len(progresses) > 1:
        recs.append(
            "La régularité est clé : essaie de faire au moins 2 exercices par notion chaque semaine."
        )
    if not recs:
        recs.append("Continue à pratiquer régulièrement pour progresser !")
    return recs
