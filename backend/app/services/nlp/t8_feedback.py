"""
T8 — Génération de feedback contrôlé.
Génère le commentaire adapté au palier actuel.
Applique un filtre empêchant la révélation prématurée de la solution. BF5, BF6, O4.
"""
from __future__ import annotations

import re
from typing import AsyncIterator, Optional

import structlog
from app.services.prompt_loader import load_prompt, load_prompt_map
from pydantic import BaseModel

from app.services.llm_gateway import llm_gateway
from app.services.nlp.t7_evaluate import EvaluationResult

log = structlog.get_logger()


class FeedbackResult(BaseModel):
    palier: int
    feedback: str
    output_filtered: bool = False
    triggers_new_explanation: bool = False  # RÈGLE 2 BF7


# Prompts par palier (BF6)
PALIER_PROMPTS = {
    1: """Tu es un tuteur de mathématiques bienveillant pour un(e) élève de {level}.
Palier d'aide : 1/4 (INDICE uniquement).

RÈGLE ABSOLUE : Ne donne PAS la réponse, ni même la prochaine étape de calcul.

Exercice : {exercise}
Erreur détectée : {error_description}
Type d'erreur : {error_type}

Réponds en 3-4 lignes maximum :
1. Rappelle brièvement le but de cet exercice (Hattie : "Quel est le but ?")
2. Reconnais ce que l'élève a bien fait (Hattie : "Où en est l'élève ?")
3. Rappelle UNIQUEMENT la règle mathématique utile, sans l'appliquer (Hattie : "Que faire ensuite ?")

Termine par une question courte pour guider l'élève.""",

    2: """Tu es un tuteur de mathématiques pour un(e) élève de {level}.
Palier d'aide : 2/4 (PISTE).

RÈGLE ABSOLUE : Indique QUELLE opération faire, mais ne l'effectue pas.

Exercice : {exercise}
Erreur détectée : {error_description}
Première étape incorrecte : {first_wrong_step}

Rappelle le but, situe l'élève, puis indique clairement QUELLE opération effectuer
à l'étape incorrecte (ex: "il faut soustraire 3x des deux membres"), sans calculer le résultat.""",

    3: """Tu es un tuteur de mathématiques pour un(e) élève de {level}.
Palier d'aide : 3/4 (ÉTAPE).

RÈGLE ABSOLUE : Réalise UNE SEULE étape de calcul et arrête-toi.

Exercice : {exercise}
Première étape incorrecte : {first_wrong_step}
Étape correcte correspondante : {correct_step}

1. Montre comment corriger UNIQUEMENT cette étape
2. Arrête-toi après cette étape
3. Invite l'élève à continuer à partir de là""",

    4: """Tu es un tuteur de mathématiques pour un(e) élève de {level}.
Palier d'aide : 4/4 (CORRIGÉ COMPLET).

L'élève a eu plusieurs tentatives infructueuses. Montre maintenant la solution complète.

Exercice : {exercise}
Solution étape par étape : {solution_steps}
Réponse : {correct_answer}

Présente la solution complète et commentée (chaque étape expliquée).
Termine en proposant un exercice similaire pour vérifier que l'élève a bien compris.""",
}
PALIER_PROMPTS = {
    int(k): v
    for k, v in load_prompt_map(
        "t8_feedback.json",
        {str(k): v for k, v in PALIER_PROMPTS.items()},
    ).items()
}

CORRECT_FEEDBACK = """Tu es un tuteur de mathématiques bienveillant pour un(e) élève de {level}.

L'élève a répondu correctement à cet exercice : {exercise}
Sa réponse : {student_answer}

Félicite-le brièvement et sincèrement (1-2 phrases).
Explique ce qu'il a bien fait.
Propose de continuer avec un exercice plus difficile ou une nouvelle notion."""
CORRECT_FEEDBACK = load_prompt("t8_correct_feedback.txt", CORRECT_FEEDBACK)


# Patterns de solution à détecter dans la sortie (filtre BF6)
SOLUTION_PATTERNS = [
    r"(?:donc|ainsi|alors|la réponse est|x\s*=\s*\d+(?:[,.]\d+)?)\s*(?:est\s+)?(?:x\s*=\s*)?(-?\d+(?:[,.]\d+)?)",
    r"(?:la solution est|le résultat est|on trouve)\s+x\s*=\s*(-?\d+(?:[,.]\d+)?)",
    r"(?:la réponse correcte|la bonne réponse)\s+(?:est\s+)?(?:x\s*=\s*)?(-?\d+(?:[,.]\d+)?)",
]


async def generate_feedback(
    evaluation: EvaluationResult,
    palier: int,
    exercise_statement: str,
    correct_steps: list[str],
    correct_answer: str,
    level: str,
    student_answer: str = "",
) -> FeedbackResult:
    """
    T8 : Génère le feedback selon le palier actuel.
    Applique le filtre de sortie avant palier 4. BF6, O4.
    """
    if evaluation.is_correct:
        feedback = await _generate_correct_feedback(exercise_statement, student_answer, level)
        return FeedbackResult(palier=palier, feedback=feedback)

    palier = max(1, min(4, palier))
    prompt_template = PALIER_PROMPTS[palier]

    prompt = prompt_template.format(
        level=level,
        exercise=exercise_statement[:300],
        error_description=evaluation.error_explanation[:200],
        error_type=evaluation.error_type or "methode",
        first_wrong_step=evaluation.first_wrong_step or "",
        correct_step=(correct_steps[evaluation.first_wrong_step_index - 1]
                     if evaluation.first_wrong_step_index and evaluation.first_wrong_step_index <= len(correct_steps)
                     else ""),
        solution_steps="\n".join(f"{i+1}. {s}" for i, s in enumerate(correct_steps)),
        correct_answer=correct_answer,
    )

    try:
        response = await llm_gateway.complete_main(
            prompt=prompt,
            max_tokens=500,
            temperature=0.3,
        )

        # === Filtre de sortie (BNF6, O4) ===
        filtered_response, was_filtered = _apply_output_filter(
            response,
            correct_answer=correct_answer,
            palier=palier,
        )

        if was_filtered:
            log.warning("T8 output filter blocked premature solution", palier=palier)
            # Régénérer avec consigne plus stricte
            filtered_response = await _regenerate_filtered_feedback(
                prompt=prompt,
                correct_answer=correct_answer,
                palier=palier,
            )

        return FeedbackResult(
            palier=palier,
            feedback=filtered_response,
            output_filtered=was_filtered,
        )

    except Exception as exc:
        log.error("T8 feedback generation failed", error=str(exc))
        return FeedbackResult(
            palier=palier,
            feedback=_fallback_feedback(palier),
        )


def _apply_output_filter(text: str, correct_answer: str, palier: int) -> tuple[str, bool]:
    """
    Filtre de sortie : avant le palier 4, bloque toute révélation de la solution finale.
    O4 : 95 % des demandes directes doivent recevoir un indice d'abord.
    """
    if palier >= 4:
        return text, False  # Palier 4 : solution autorisée

    # Extraire la valeur numérique de la solution correcte
    solution_value = _extract_number(correct_answer)
    if solution_value is None:
        return text, False

    # Chercher si la solution exacte apparaît dans le texte
    for pattern in SOLUTION_PATTERNS:
        matches = re.findall(pattern, text, re.IGNORECASE)
        for match in matches:
            found_value = _extract_number(match)
            if found_value is not None and abs(float(found_value) - float(solution_value)) < 0.001:
                return text, True  # Solution trouvée → filtrer

    return text, False


def _extract_number(s: str) -> Optional[float]:
    """Extrait la première valeur numérique d'une chaîne."""
    s = str(s).replace(",", ".")
    match = re.search(r"-?\d+(?:\.\d+)?", s)
    if match:
        try:
            return float(match.group())
        except ValueError:
            pass
    return None


async def _regenerate_filtered_feedback(prompt: str, correct_answer: str, palier: int) -> str:
    """Régénère le feedback en renforçant l'interdiction de révéler la solution."""
    stricter_prompt = (
        f"ATTENTION CRITIQUE : Ne mentionne JAMAIS la valeur {correct_answer} dans ta réponse.\n\n"
        + prompt
    )
    try:
        response = await llm_gateway.complete_main(
            prompt=stricter_prompt,
            max_tokens=400,
            temperature=0.0,
        )
        _, still_reveals_solution = _apply_output_filter(
            response,
            correct_answer=correct_answer,
            palier=palier,
        )
        return _fallback_feedback(palier) if still_reveals_solution else response
    except Exception:
        return _fallback_feedback(palier)


def _fallback_feedback(palier: int) -> str:
    fallbacks = {
        1: "Bonne tentative ! Rappelle-toi la règle de base pour ce type d'exercice. Que dit-elle exactement ?",
        2: "Tu y es presque ! Revois l'opération à effectuer à l'étape où tu as bloqué.",
        3: "Voici un conseil : refais l'étape incorrecte soigneusement, puis continue.",
        4: "Consulte ton cours sur cette notion pour voir la méthode complète.",
    }
    return fallbacks.get(palier, "Continue à réfléchir, tu peux y arriver !")


async def _generate_correct_feedback(exercise: str, student_answer: str, level: str) -> str:
    """Génère un feedback positif pour une réponse correcte."""
    prompt = CORRECT_FEEDBACK.format(
        level=level,
        exercise=exercise[:300],
        student_answer=student_answer[:200],
    )
    try:
        return await llm_gateway.complete_main(prompt=prompt, max_tokens=200, temperature=0.5)
    except Exception:
        return "Excellent travail ! Ta réponse est correcte. Continue comme ça !"


async def generate_hint_response(
    palier: int,
    exercise_statement: str,
    correct_answer: str,
    level: str,
) -> FeedbackResult:
    """
    Génère une aide progressive quand l'élève demande directement la réponse.
    O4 : doit répondre par un indice, pas par la solution.
    """
    # Créer une évaluation fictive pour déclencher T8
    from app.services.nlp.t7_evaluate import EvaluationResult

    mock_eval = EvaluationResult(
        is_correct=False,
        error_explanation="L'élève demande de l'aide.",
        error_type="methode",
    )

    return await generate_feedback(
        evaluation=mock_eval,
        palier=palier,
        exercise_statement=exercise_statement,
        correct_steps=[],
        correct_answer=correct_answer,
        level=level,
    )
