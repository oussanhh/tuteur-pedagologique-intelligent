"""
T5 — Génération d'exercices.
Produit un énoncé, sa solution et les erreurs probables.
Vérifie la solution avec SymPy avant affichage. BNF1, BF3.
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

MAX_REGENERATION_ATTEMPTS = 3


class ExerciseData(BaseModel):
    notion: str
    niveau: int           # 1-4
    enonce: str
    etapes: list[str]     # Étapes SymPy
    reponse: str          # Réponse finale
    erreurs_probables: list[dict]
    equation: Optional[str] = None
    sympy_verified: bool = False


EXERCISE_PROMPT = """Tu es un professeur de mathématiques qui crée des exercices pour le niveau {level}.

Crée un exercice de niveau de difficulté {difficulty}/4 sur la notion : {topic}
- Niveau 1 : application directe d'une règle
- Niveau 2 : exercice à plusieurs étapes
- Niveau 3 : synthèse de plusieurs règles
- Niveau 4 : problème concret (contexte réel)

Réponds UNIQUEMENT en JSON valide :
{{
  "notion": "{topic}",
  "niveau": {difficulty},
  "enonce": "L'énoncé de l'exercice en français, clair et précis",
  "equation": "Equation formalisee de l'enonce, avec inconnue et egalite si applicable",
  "etapes": ["étape1 en syntaxe Python/SymPy", "étape2", "étape3"],
  "reponse": "La réponse finale exacte (ex: x = 4)",
  "erreurs_probables": [
    {{"type": "methode|calcul|comprehension|inattention", "etape": "étape incorrecte", "cause": "explication courte"}},
    {{"type": "calcul", "etape": "...", "cause": "..."}}
  ]
}}

Contexte du cours :
{context}"""
EXERCISE_PROMPT = load_prompt("t5_exercise.txt", EXERCISE_PROMPT)


async def generate_exercise(
    topic: str,
    level: str,
    difficulty: int,
    context: str = "",
) -> Optional[ExerciseData]:
    """
    T5 : Génère un exercice et le vérifie avec SymPy.
    Régénère jusqu'à MAX_REGENERATION_ATTEMPTS fois en cas d'échec.
    """
    difficulty = max(1, min(4, difficulty))

    for attempt in range(1, MAX_REGENERATION_ATTEMPTS + 1):
        try:
            prompt = EXERCISE_PROMPT.format(
                level=level,
                difficulty=difficulty,
                topic=topic,
                context=context[:1500] if context else "Aucun cours spécifique disponible.",
            )

            response = await llm_gateway.complete_main(
                prompt=prompt,
                max_tokens=800,
                temperature=0.7 if attempt == 1 else 0.9,  # Plus de variété à la 2e tentative
            )

            data = _extract_json(response)
            exercise = ExerciseData(**data)

            # Vérification SymPy (BNF1, O2)
            verified = verify_exercise_with_sympy(exercise)
            exercise.sympy_verified = verified

            if verified:
                log.info("T5 exercise generated and verified", topic=topic, attempt=attempt)
                return exercise
            else:
                log.warning("T5 exercise failed SymPy verification", attempt=attempt)

        except Exception as exc:
            log.warning("T5 exercise generation error", attempt=attempt, error=str(exc))

    log.error("T5 failed to generate valid exercise after max attempts", topic=topic)
    return None


def verify_exercise_with_sympy(exercise: ExerciseData) -> bool:
    """Check the proposed answer and each step against the formal equation."""
    try:
        import sympy

        equation_text = exercise.equation or _extract_equation(exercise.enonce)
        problem = _parse_equation(equation_text)
        answer = _parse_equation(exercise.reponse)
        if problem is None or answer is None or not exercise.etapes:
            return False

        variables = sorted((problem[0] - problem[1]).free_symbols, key=str)
        if not _equations_are_equivalent(problem, answer, variables, sympy):
            return False

        for step in exercise.etapes:
            parsed_step = _parse_equation(step)
            if parsed_step is None or not _equations_are_equivalent(
                problem, parsed_step, variables, sympy
            ):
                return False
        return True
    except Exception as exc:
        log.warning("T5 SymPy verification error", error=str(exc))
        return False


def _extract_equation(text: str) -> Optional[str]:
    match = re.search(
        r"([0-9xyztnXYZTN+*/().^\s,-]+=[0-9xyztnXYZTN+*/().^\s,-]+)", text
    )
    return match.group(1).strip(" .") if match else None


def _parse_equation(value: Optional[str]):
    """Parse only simple arithmetic expressions and a small symbol allow-list."""
    if not value:
        return None
    from app.services.nlp.safe_math import parse_safe_expression

    clean = value.strip().replace("^", "**")
    if not re.fullmatch(r"[0-9A-Za-z+*/().,=\-\s]+", clean):
        return None
    identifiers = set(re.findall(r"[A-Za-z]+", clean))
    allowed = {"Eq", "x", "y", "z", "t", "n", "sqrt", "pi", "E"}
    if not identifiers.issubset(allowed):
        return None

    if "=" not in clean and not clean.startswith("Eq("):
        try:
            import sympy
            return parse_safe_expression(clean), sympy.Integer(0)
        except (SyntaxError, TypeError, ValueError, ZeroDivisionError):
            return None

    if clean.startswith("Eq(") and clean.endswith(")"):
        inner = clean[3:-1]
        depth = 0
        split_at = None
        for index, char in enumerate(inner):
            depth += (char == "(") - (char == ")")
            if char == "," and depth == 0:
                split_at = index
                break
        if split_at is None:
            return None
        left, right = inner[:split_at], inner[split_at + 1:]
    elif "=" in clean:
        left, right = clean.split("=", 1)
    else:
        return None

    try:
        return (
            parse_safe_expression(left.replace(",", ".")),
            parse_safe_expression(right.replace(",", ".")),
        )
    except (SyntaxError, TypeError, ValueError, ZeroDivisionError):
        return None


def _equations_are_equivalent(problem, candidate, variables, sympy) -> bool:
    if not variables:
        # For arithmetic-only work, compare the exact value being calculated;
        # do not accept an unrelated true equality such as 10 = 10.
        problem_is_equality = problem[1] != 0
        if problem_is_equality and sympy.simplify(problem[0] - problem[1]) != 0:
            return False
        expected_value = problem[1] if problem_is_equality else problem[0]
        if candidate[1] != 0 and sympy.simplify(candidate[0] - candidate[1]) != 0:
            return False
        candidate_value = candidate[0]
        return sympy.simplify(expected_value - candidate_value) == 0
    try:
        expected = sympy.solve(sympy.Eq(*problem), variables)
        proposed = sympy.solve(sympy.Eq(*candidate), variables)
        return bool(expected) and len(expected) == len(proposed) and all(
            any(sympy.simplify(left - right) == 0 for right in proposed)
            for left in expected
        )
    except Exception:
        return False

def _is_valid_sympy_expr(expr_str: str) -> bool:
    """Vérifie qu'une expression est syntaxiquement valide pour SymPy."""
    try:
        import sympy
        # Nettoyer l'expression
        clean = expr_str.strip().replace("^", "**")
        # Accepter les équations type "Eq(x, 4)"
        if clean.startswith("Eq(") or "=" in clean:
            return _parse_equation(clean) is not None
        sympy.sympify(clean)
        return True
    except Exception:
        return False


def _extract_json(text: str) -> dict:
    """Extrait le premier objet JSON valide d'une chaîne."""
    # Chercher un bloc JSON (peut être sur plusieurs lignes)
    match = re.search(r"\{.*?\}", text, re.DOTALL)
    if match:
        # Trouver le vrai bloc complet (gérer les accolades imbriquées)
        start = text.find("{")
        depth = 0
        for i, c in enumerate(text[start:], start):
            if c == "{":
                depth += 1
            elif c == "}":
                depth -= 1
                if depth == 0:
                    return json.loads(text[start : i + 1])
    raise ValueError(f"Aucun JSON valide trouvé dans : {text[:200]}")
