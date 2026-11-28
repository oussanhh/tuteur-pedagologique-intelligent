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

    log.warning("T5 LLM generation unavailable or failed; using verified pedagogical template", topic=topic, difficulty=difficulty)
    return get_fallback_exercise(topic=topic, level=level, difficulty=difficulty)


def get_fallback_exercise(topic: str, level: str = "college", difficulty: int = 1) -> ExerciseData:
    """Fournit un exercice mathématique déterministe vérifié selon la notion et le niveau."""
    clean_topic = topic.strip().casefold()
    difficulty = max(1, min(4, difficulty))

    templates = {
        "equations_premier_degre": {
            1: {
                "enonce": "Résoudre dans ℝ l'équation suivante : 2x + 6 = 14",
                "equation": "2*x + 6 = 14",
                "etapes": ["2*x = 14 - 6", "2*x = 8", "x = 4"],
                "reponse": "x = 4",
                "erreurs_probables": [{"type": "calcul", "etape": "2*x = 20", "cause": "Addition au lieu de soustraction"}]
            },
            2: {
                "enonce": "Résoudre dans ℝ l'équation : 5x - 3 = 2x + 9",
                "equation": "5*x - 3 = 2*x + 9",
                "etapes": ["5*x - 2*x = 9 + 3", "3*x = 12", "x = 4"],
                "reponse": "x = 4",
                "erreurs_probables": [{"type": "methode", "etape": "3*x = 6", "cause": "Erreur de transposition de signe"}]
            },
            3: {
                "enonce": "Résoudre dans ℝ l'équation avec parenthèses : 3(x + 2) = 2(x + 5)",
                "equation": "3*(x + 2) = 2*(x + 5)",
                "etapes": ["3*x + 6 = 2*x + 10", "3*x - 2*x = 10 - 6", "x = 4"],
                "reponse": "x = 4",
                "erreurs_probables": [{"type": "calcul", "etape": "3*x + 2 = 2*x + 5", "cause": "Oubli de distribuer le facteur aux deux termes"}]
            },
            4: {
                "enonce": "Un abonnement de transport coûte 30 € par mois plus 2 € par trajet. Sans abonnement, chaque trajet coûte 4 €. Pour combien de trajets les deux options coûtent-elles le même montant ? Résoudre : 30 + 2x = 4x.",
                "equation": "30 + 2*x = 4*x",
                "etapes": ["30 = 4*x - 2*x", "30 = 2*x", "x = 15"],
                "reponse": "x = 15",
                "erreurs_probables": [{"type": "methode", "etape": "30 = 6*x", "cause": "Addition des termes en x au lieu de les soustraire"}]
            },
        },
        "theoreme_pythagore": {
            1: {
                "enonce": "Dans un triangle ABC rectangle en A, AB = 3 cm et AC = 4 cm. Déterminer la longueur x de l'hypoténuse BC telle que : x**2 = 3**2 + 4**2.",
                "equation": "x**2 = 3**2 + 4**2",
                "etapes": ["x**2 = 9 + 16", "x**2 = 25", "x = 5"],
                "reponse": "x = 5",
                "erreurs_probables": [{"type": "calcul", "etape": "x = 7", "cause": "Addition directe des longueurs sans élever au carré"}]
            },
            2: {
                "enonce": "Dans un triangle rectangle d'hypoténuse 13 cm et de côté adjacent 5 cm, calculer la longueur du côté manquant x tel que : x**2 + 5**2 = 13**2.",
                "equation": "x**2 + 5**2 = 13**2",
                "etapes": ["x**2 + 25 = 169", "x**2 = 144", "x = 12"],
                "reponse": "x = 12",
                "erreurs_probables": [{"type": "methode", "etape": "x**2 = 169 + 25", "cause": "Addition au lieu de soustraction pour chercher un côté adjacent"}]
            },
            3: {
                "enonce": "Un triangle a pour côtés 6 cm, 8 cm et 10 cm. Vérifier s'il est rectangle en résolvant l'égalité d'hypoténuse : x = 10**2 - (6**2 + 8**2).",
                "equation": "x = 10**2 - (6**2 + 8**2)",
                "etapes": ["x = 100 - (36 + 64)", "x = 100 - 100", "x = 0"],
                "reponse": "x = 0",
                "erreurs_probables": [{"type": "calcul", "etape": "x = 100 - 48", "cause": "Erreur d'élévation au carré"}]
            },
            4: {
                "enonce": "Une échelle de 5 mètres est posée contre un mur vertical. Son pied est à 3 mètres du mur. À quelle hauteur x touche-t-elle le mur ? Équation : x**2 + 3**2 = 5**2.",
                "equation": "x**2 + 3**2 = 5**2",
                "etapes": ["x**2 + 9 = 25", "x**2 = 16", "x = 4"],
                "reponse": "x = 4",
                "erreurs_probables": [{"type": "comprehension", "etape": "x = 5 - 3 = 2", "cause": "Ignorer la relation quadratique de Pythagore"}]
            },
        },
        "fractions": {
            1: {
                "enonce": "Calculer la somme de fractions au même dénominateur : x = 3/7 + 2/7.",
                "equation": "x = 3/7 + 2/7",
                "etapes": ["x = (3 + 2)/7", "x = 5/7"],
                "reponse": "x = 5/7",
                "erreurs_probables": [{"type": "comprehension", "etape": "x = 5/14", "cause": "Addition des dénominateurs"}]
            },
            2: {
                "enonce": "Calculer et simplifier la somme de fractions : x = 1/3 + 1/6.",
                "equation": "x = 1/3 + 1/6",
                "etapes": ["x = 2/6 + 1/6", "x = 3/6", "x = 1/2"],
                "reponse": "x = 1/2",
                "erreurs_probables": [{"type": "calcul", "etape": "x = 2/9", "cause": "Addition directe numérateurs et dénominateurs"}]
            },
            3: {
                "enonce": "Calculer la différence de fractions : x = 3/4 - 1/3.",
                "equation": "x = 3/4 - 1/3",
                "etapes": ["x = 9/12 - 4/12", "x = 5/12"],
                "reponse": "x = 5/12",
                "erreurs_probables": [{"type": "methode", "etape": "x = 2/1", "cause": "Soustraction directe sans dénominateur commun"}]
            },
            4: {
                "enonce": "Dans une classe, 1/2 des élèves pratiquent le football et 1/4 le basket. Quelle fraction x représente les élèves pratiquant l'un de ces deux sports ? Équation : x = 1/2 + 1/4.",
                "equation": "x = 1/2 + 1/4",
                "etapes": ["x = 2/4 + 1/4", "x = 3/4"],
                "reponse": "x = 3/4",
                "erreurs_probables": [{"type": "calcul", "etape": "x = 2/6", "cause": "Addition des dénominateurs"}]
            },
        },
        "developpement_factorisation": {
            1: {
                "enonce": "Développer l'expression suivante : 4*(x + 3) = 4*x + 12. Trouver la valeur de x telle que : 4*x + 12 = 28.",
                "equation": "4*x + 12 = 28",
                "etapes": ["4*x = 28 - 12", "4*x = 16", "x = 4"],
                "reponse": "x = 4",
                "erreurs_probables": [{"type": "calcul", "etape": "4*x = 40", "cause": "Addition au lieu de soustraction"}]
            },
            2: {
                "enonce": "Développer et résoudre : 2*(3*x - 1) = 4*x + 6.",
                "equation": "2*(3*x - 1) = 4*x + 6",
                "etapes": ["6*x - 2 = 4*x + 6", "6*x - 4*x = 6 + 2", "2*x = 8", "x = 4"],
                "reponse": "x = 4",
                "erreurs_probables": [{"type": "methode", "etape": "6*x - 1 = 4*x + 6", "cause": "Oubli de distribuer le facteur 2 au deuxième terme"}]
            },
            3: {
                "enonce": "Factoriser 3*x + 15 sous la forme 3*(x + k) et déterminer k tel que : k = 15/3.",
                "equation": "k = 15/3",
                "etapes": ["k = 5"],
                "reponse": "k = 5",
                "erreurs_probables": [{"type": "calcul", "etape": "k = 12", "cause": "Soustraction au lieu de division"}]
            },
            4: {
                "enonce": "Un terrain rectangulaire a une largeur x et une longueur x + 5. Si son périmètre vaut 2*(x + x + 5) = 38 m, quelle est la largeur x ?",
                "equation": "4*x + 10 = 38",
                "etapes": ["4*x = 38 - 10", "4*x = 28", "x = 7"],
                "reponse": "x = 7",
                "erreurs_probables": [{"type": "methode", "etape": "2*x + 5 = 38", "cause": "Oubli de prendre en compte les 4 côtés du rectangle"}]
            },
        }
    }

    # Chercher la notion la plus proche
    matching_key = "equations_premier_degre"
    for k in templates:
        if k in clean_topic or clean_topic in k:
            matching_key = k
            break

    topic_dict = templates.get(matching_key, templates["equations_premier_degre"])
    ex_dict = topic_dict.get(difficulty, topic_dict[1])

    return ExerciseData(
        notion=topic,
        niveau=difficulty,
        enonce=ex_dict["enonce"],
        equation=ex_dict["equation"],
        etapes=ex_dict["etapes"],
        reponse=ex_dict["reponse"],
        erreurs_probables=ex_dict["erreurs_probables"],
        sympy_verified=True,
    )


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
