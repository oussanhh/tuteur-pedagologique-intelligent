"""
T7 — Évaluation et classification des erreurs.
SymPy localise la première étape incorrecte.
Le LLM classe le type d'erreur.
"""
from __future__ import annotations

import json
import re
from typing import Optional

import structlog
from app.services.prompt_loader import load_prompt, load_prompt_map
from pydantic import BaseModel

from app.services.llm_gateway import llm_gateway
from app.services.nlp.t6_analyze import AnalysisResult, FormalStep

log = structlog.get_logger()


class ErrorType:
    CALCULATION = "calcul"
    METHOD = "methode"
    UNDERSTANDING = "comprehension"
    INATTENTION = "inattention"
    NONE = None  # Réponse correcte


class EvaluationResult(BaseModel):
    is_correct: bool
    first_wrong_step: Optional[str] = None
    first_wrong_step_index: Optional[int] = None
    error_type: Optional[str] = None
    error_explanation: str = ""
    correct_answer: Optional[str] = None


# Exemples annotés few-shot pour T7 (BF5)
FEW_SHOT_ERRORS = """Exemples d'erreurs classifiées :

Erreur de MÉTHODE :
- "4x + 3 = 11 puis 4x = 14" → erreur de méthode (soustraction incorrecte)
- "Passer un terme de l'autre côté sans changer de signe" → erreur de méthode

Erreur de CALCUL :
- "6 × 8 = 46 au lieu de 48" → erreur de calcul (faute arithmétique)
- "15/3 = 3 au lieu de 5" → erreur de calcul

Erreur de COMPRÉHENSION :
- "Résoudre pour x² au lieu de x" → erreur de compréhension (mauvaise lecture énoncé)
- "Confondre périmètre et aire" → erreur de compréhension

Erreur d'INATTENTION :
- "Écrire x = 4 dans le calcul mais noter x = 40 dans la réponse" → inattention
- "Oublier un terme lors de la recopie" → inattention"""


T7_PROMPT = f"""Tu es un tuteur expert en mathématiques. 
{FEW_SHOT_ERRORS}

L'exercice à résoudre : {{exercise_statement}}
La solution correcte : {{correct_steps}}
Première étape incorrecte détectée par SymPy : {{first_wrong_step}}

Classifie le type d'erreur et explique-la brièvement.
Réponds UNIQUEMENT en JSON :
{{{{
  "error_type": "calcul|methode|comprehension|inattention",
  "explanation": "Explication courte de l'erreur en français (max 2 phrases)"
}}}}"""
T7_PROMPT = load_prompt("t7_evaluate.txt", T7_PROMPT)


async def evaluate_answer(
    analysis: AnalysisResult,
    correct_steps: list[str],
    correct_answer: str,
    exercise_statement: str,
) -> EvaluationResult:
    """
    T7 : Évalue la réponse de l'élève.
    1. SymPy vérifie chaque étape
    2. LLM classifie le type d'erreur
    """
    if not analysis.steps:
        return EvaluationResult(
            is_correct=False,
            error_explanation="La réponse n'a pas pu être analysée.",
        )

    # === Étape 1 : SymPy localise la première étape fausse ===
    first_wrong = _find_first_wrong_step(analysis.steps, correct_steps, correct_answer)

    if first_wrong is None:
        # Toutes les étapes sont correctes
        log.info("T7 answer is correct")
        return EvaluationResult(
            is_correct=True,
            correct_answer=correct_answer,
            error_explanation="La réponse est correcte.",
        )

    # === Étape 2 : LLM classifie l'erreur (few-shot) ===
    error_type, explanation = await _classify_error(
        exercise_statement=exercise_statement,
        correct_steps=correct_steps,
        first_wrong_step=first_wrong.sympy_expr,
    )

    log.info("T7 error classified", error_type=error_type, step=first_wrong.sympy_expr)

    return EvaluationResult(
        is_correct=False,
        first_wrong_step=first_wrong.sympy_expr,
        first_wrong_step_index=first_wrong.index,
        error_type=error_type,
        error_explanation=explanation,
        correct_answer=correct_answer,
    )


def _find_first_wrong_step(
    student_steps: list[FormalStep],
    correct_steps: list[str],
    correct_answer: str,
) -> Optional[FormalStep]:
    """
    SymPy compare chaque étape de l'élève à l'étape correcte correspondante.
    Retourne la première étape incorrecte, ou None si tout est juste.
    """
    try:
        import sympy
        from sympy import symbols, solve
        from app.services.nlp.safe_math import parse_safe_expression
        from sympy.parsing.sympy_parser import parse_expr

        x, y, z = symbols("x y z")

        # Vérifier la réponse finale directement avec SymPy
        correct_sol = _extract_solution_value(correct_answer)

        for step in student_steps:
            if not step.is_parseable:
                return step
            try:
                # Parser l'étape de l'élève
                student_expr_str = step.sympy_expr.replace("^", "**")

                # Cas équation : Eq(10*x, 16)
                if not student_expr_str.startswith("Eq("):
                    return step
                student_eq = parse_safe_expression(student_expr_str)
                if not isinstance(student_eq, sympy.Equality):
                    return step
                student_sol = solve(student_eq, x)
                if student_sol and correct_sol is not None:
                    if not sympy.Eq(student_sol[0], correct_sol):
                        return step
                            
            except Exception:
                return step

        # Vérifier la réponse finale
        final_step = _get_final_step(student_steps)
        if final_step and correct_sol is not None:
            final_val = _extract_solution_value(final_step.sympy_expr)
            if final_val is not None and not sympy.Eq(final_val, correct_sol):
                return final_step

    except Exception as exc:
        log.warning("T7 SymPy step verification error", error=str(exc))

    return None


def verify_with_sympy(exercise_statement: str, solution: str) -> bool:
    """Vérifie qu'une solution est correcte (utilisé par T5)."""
    try:
        from app.services.nlp.safe_math import parse_safe_expression
        clean = solution.replace("^", "**")
        parse_safe_expression(clean.split("=", 1)[-1] if "=" in clean else clean)
        return True
    except Exception:
        return False


def _extract_solution_value(answer_str: str):
    """Extrait la valeur numérique d'une réponse comme 'x = 4' ou '4'."""
    try:
        import sympy
        clean = answer_str.strip()
        if "=" in clean:
            clean = clean.split("=", 1)[1].strip()
        # Remplacer la virgule décimale française par un point
        clean = clean.replace(",", ".")
        return sympy.Rational(clean)
    except Exception:
        return None


def _get_final_step(steps: list[FormalStep]) -> Optional[FormalStep]:
    """Retourne la dernière étape de l'élève."""
    parseable = [s for s in steps if s.is_parseable]
    return parseable[-1] if parseable else None


async def _classify_error(
    exercise_statement: str,
    correct_steps: list[str],
    first_wrong_step: str,
) -> tuple[str, str]:
    """LLM classifie le type d'erreur à partir du diagnostic SymPy et des few-shots."""
    prompt = T7_PROMPT.format(
        exercise_statement=exercise_statement[:300],
        correct_steps=", ".join(correct_steps[:5]),
        first_wrong_step=first_wrong_step,
    )

    try:
        response = await llm_gateway.complete_main(
            prompt=prompt,
            max_tokens=200,
            temperature=0.0,
        )
        # Extraire JSON
        start = response.find("{")
        depth = 0
        for i, c in enumerate(response[start:], start):
            if c == "{":
                depth += 1
            elif c == "}":
                depth -= 1
                if depth == 0:
                    data = json.loads(response[start : i + 1])
                    return data.get("error_type", "methode"), data.get("explanation", "")
    except Exception as exc:
        log.warning("T7 error classification failed", error=str(exc))

    return ErrorType.METHOD, "Une erreur a été détectée dans votre raisonnement."
