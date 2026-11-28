"""
Orchestrateur pédagogique — Couche 3.
Assemble T1–T10 et applique les règles pédagogiques BF1–BF8.
Chaque message passe par : T9 → T10 → T1 → T2 → module pédagogique → filtre sortie.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import AsyncIterator, Optional

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.nlp.t1_intent import classify_intent, classify_intent_deterministic, Intent
from app.services.nlp.t2_entity import extract_entities
from app.services.nlp.t9_anonymize import anonymize_text
from app.services.nlp.t10_injection import detect_injection_async, sanitize_for_llm

log = structlog.get_logger()


class OrchestratorResponse:
    def __init__(self, intent: str, topic: Optional[str] = None):
        self.intent = intent
        self.topic = topic
        self.sources: list[dict] = []
        self.palier: Optional[int] = None
        self.error_type: Optional[str] = None
        self.metadata: dict = {}


async def process_message_stream(
    message: str,
    user_pseudonym: str,
    user_level: str,
    class_id: Optional[str],
    conversation_id: str,
    db: AsyncSession,
) -> AsyncIterator[str]:
    """
    Traitement complet d'un message en streaming SSE.
    Flux : T9 → T10 → T1 → T2 → module → filtre sortie.
    """
    # === Garde-fou d'entrée ===

    # T9 : Anonymisation
    anonymized_message, was_anonymized = anonymize_text(message)

    # T10 : Détection d'injection
    injection_result = await detect_injection_async(anonymized_message)
    if injection_result.is_injection:
        log.warning("Injection detected, blocking request", user=user_pseudonym)
        yield "Je suis ici pour t'aider à apprendre les mathématiques. Je ne peux pas répondre à ce type de demande."
        return

    # === Routage T1 + T2 ===

    # Vérification déterministe d'abord (plus rapide)
    deterministic_intent = classify_intent_deterministic(anonymized_message)

    if deterministic_intent:
        intent_result_intent = deterministic_intent
    else:
        intent_result = await classify_intent(anonymized_message)
        intent_result_intent = intent_result.intent

    previous_explanation = ""
    if intent_result_intent == Intent.REFORMULATION:
        from sqlalchemy import select
        from app.models.conversation import Conversation, Message
        from app.services.nlp.t2_entity import EntityResult, MATH_TOPICS

        conversation = await db.get(Conversation, uuid.UUID(conversation_id))
        if conversation and conversation.topic:
            topic_info = MATH_TOPICS.get(conversation.topic, {})
            topic_result = EntityResult(
                topic_code=conversation.topic,
                topic_name=conversation.topic.replace("_", " ").title(),
                level=topic_info.get("level", user_level or "college"),
                confidence=1.0,
            )
            previous_explanation = await db.scalar(
                select(Message.content)
                .where(
                    Message.conversation_id == conversation.id,
                    Message.role == "assistant",
                )
                .order_by(Message.created_at.desc())
                .limit(1)
            ) or ""
        else:
            topic_result = await extract_entities(anonymized_message)
    else:
        topic_result = await extract_entities(anonymized_message)

    topic_code = topic_result.topic_code
    topic_name = topic_result.topic_name
    level = user_level or topic_result.level

    from app.models.conversation import Conversation
    conversation = await db.get(Conversation, uuid.UUID(conversation_id))
    if conversation and topic_code != "notion_inconnue":
        conversation.topic = topic_code
        await db.commit()

    log.info(
        "Routing complete",
        intent=intent_result_intent,
        topic=topic_code,
        user=user_pseudonym,
    )

    # === Dispatch vers le module pédagogique ===

    if intent_result_intent == Intent.EXPLANATION:
        from app.services.nlp.t4_explain import generate_explanation
        async for chunk in generate_explanation(
            topic=topic_name,
            level=level,
            class_id=class_id,
        ):
            yield chunk

    elif intent_result_intent == Intent.REFORMULATION:
        from app.services.nlp.t4_explain import generate_reformulation
        async for chunk in generate_reformulation(
            topic=topic_name,
            level=level,
            previous_explanation=previous_explanation,
            class_id=class_id,
        ):
            yield chunk

    elif intent_result_intent == Intent.EXERCISE:
        from app.services.nlp.t5_exercise import generate_exercise
        from app.services.rag.retrieval import retrieve_context

        # Récupérer le contexte du cours
        context = ""
        if class_id:
            passages = await retrieve_context(query=topic_name, class_id=class_id, topic=topic_code)
            context = "\n\n".join([p["content"] for p in passages]) if passages else ""

        # Niveau de difficulté par défaut selon le profil
        difficulty = await _get_adaptive_difficulty(
            db=db,
            user_pseudonym=user_pseudonym,
            topic_code=topic_code,
            user_level=user_level,
        )
        exercise = await generate_exercise(
            topic=topic_name,
            level=level,
            difficulty=difficulty,
            context=context,
        )

        if exercise:
            yield f"**Exercice — {topic_name} (Niveau {exercise.niveau}/4)**\n\n"
            yield f"{exercise.enonce}\n\n"
            yield "_Saisis ta réponse et clique sur Soumettre pour obtenir une correction._"
            # Stocker l'exercice en BDD (géré par l'API)
        else:
            yield "Je n'ai pas pu générer un exercice valide pour l'instant. Réessaie dans quelques instants."

    elif intent_result_intent == Intent.HELP:
        from sqlalchemy import select
        from app.models.exercise import AssistanceLevel, Exercise, ExerciseAssignment
        from app.models.user import StudentProfile, User
        from app.services.nlp.t8_feedback import generate_hint_response

        active_result = await db.execute(
            select(ExerciseAssignment, Exercise)
            .join(Exercise, ExerciseAssignment.exercise_id == Exercise.id)
            .join(StudentProfile, ExerciseAssignment.student_id == StudentProfile.id)
            .join(User, StudentProfile.user_id == User.id)
            .where(
                User.pseudonym == user_pseudonym,
                ExerciseAssignment.is_completed.is_(False),
            )
            .order_by(ExerciseAssignment.assigned_at.desc())
            .limit(1)
        )
        active = active_result.first()
        if active:
            assignment, exercise = active
            requested_palier = max(1, min(4, assignment.current_palier))
            hint = await generate_hint_response(
                palier=requested_palier,
                exercise_statement=exercise.statement,
                correct_answer=exercise.solution,
                level=user_level,
            )
            db.add(
                AssistanceLevel(
                    assignment_id=assignment.id,
                    palier=requested_palier,
                    triggered_by="student_help_request",
                )
            )
            assignment.current_palier = min(4, requested_palier + 1)
            await db.commit()
            yield hint.feedback
        else:
            yield "Je peux te donner un indice progressif. Ouvre d'abord un exercice, puis dis-moi où tu bloques."

    elif intent_result_intent == Intent.OFF_TOPIC:
        yield (
            "Je suis ton tuteur de mathématiques. Je suis là pour t'aider à comprendre des notions, "
            "générer des exercices et corriger tes réponses.\n\n"
            "Sur quelle notion aimerais-tu travailler aujourd'hui ?"
        )

    else:
        yield (
            "Je suis là pour t'aider en mathématiques ! Tu peux me demander :\n"
            "- D'**expliquer** une notion (ex: \"Explique-moi les équations\")\n"
            "- De **générer un exercice** (ex: \"Donne-moi un exercice sur les fractions\")\n"
            "- De **corriger ta réponse** (soumets ta réponse via le bouton dédié)"
        )


async def process_answer_stream(
    student_answer: str,
    exercise_id: str,
    assignment_id: str,
    user_pseudonym: str,
    user_level: str,
    db: AsyncSession,
) -> AsyncIterator[str]:
    """
    Traitement d'une réponse d'élève — parcours complet de correction.
    Sections 8.3 et 12 des spécifications.
    """
    from sqlalchemy import select
    from app.models.exercise import Exercise, ExerciseAssignment, StudentAnswer

    # T9 : Anonymisation
    anonymized_answer, _ = anonymize_text(student_answer)

    # T10 : Détection injection
    injection = await detect_injection_async(anonymized_answer)
    if injection.is_injection:
        yield "Je ne peux pas utiliser cette réponse car elle contient une instruction qui détourne le tuteur. Reformule-la comme une démarche mathématique."
        return

    # Encadrer la réponse comme DONNÉE (BNF6)
    wrapped_answer = sanitize_for_llm(anonymized_answer)

    # Charger l'exercice depuis la BDD
    exercise = await db.get(Exercise, uuid.UUID(exercise_id))
    assignment = await db.get(ExerciseAssignment, uuid.UUID(assignment_id))

    if not exercise or not assignment:
        yield "Exercice non trouvé. Génère un nouvel exercice."
        return

    palier = assignment.current_palier

    # Enregistrer la réponse brute
    answer = StudentAnswer(
        assignment_id=assignment.id,
        raw_answer=anonymized_answer[:5000],  # Limite taille et conserve l'anonymisation
        palier_at_submission=palier,
    )
    db.add(answer)
    await db.flush()

    yield "⏳ _Analyse de ta réponse en cours..._\n\n"

    # T6 : Analyse sémantique
    from app.services.nlp.t6_analyze import analyze_student_answer
    analysis = await analyze_student_answer(
        student_answer_wrapped=wrapped_answer,
        exercise_statement=exercise.statement,
    )
    answer.formal_steps = [s.dict() for s in analysis.steps]

    yield "🔍 _Vérification mathématique..._\n\n"

    # T7 : Évaluation avec SymPy
    from app.services.nlp.t7_evaluate import evaluate_answer
    evaluation = await evaluate_answer(
        analysis=analysis,
        correct_steps=exercise.solution_steps,
        correct_answer=exercise.solution,
        exercise_statement=exercise.statement,
    )
    answer.is_correct = evaluation.is_correct

    feedback_palier = (
        4 if not evaluation.is_correct and assignment.attempt_count >= 2 else palier
    )

    # T8 : Génération du feedback
    from app.services.nlp.t8_feedback import generate_feedback
    feedback_result = await generate_feedback(
        evaluation=evaluation,
        palier=feedback_palier,
        exercise_statement=exercise.statement,
        correct_steps=exercise.solution_steps,
        correct_answer=exercise.solution,
        level=user_level,
        student_answer=anonymized_answer,
    )

    # Enregistrer la correction
    from app.models.exercise import Correction
    correction = Correction(
        answer_id=answer.id,
        first_wrong_step=evaluation.first_wrong_step,
        error_type=evaluation.error_type,
        feedback_full=feedback_result.feedback,
        palier=palier,
        output_filtered=feedback_result.output_filtered,
    )
    db.add(correction)

    # Mise à jour du palier et de la progression (BF7)
    needs_reteach = None
    if not evaluation.is_correct:
        assignment.attempt_count += 1
        assignment.current_palier = _advance_palier(
            current_palier=palier,
            attempt_count=assignment.attempt_count,
        )

        # Mettre à jour la progression
        needs_reteach = await _update_progress(
            db=db,
            student_id=str(assignment.student_id),
            topic=exercise.topic,
            is_success=False,
            error_type=evaluation.error_type,
        )
    else:
        assignment.is_completed = True
        assignment.is_success = True
        await _update_progress(
            db=db,
            student_id=str(assignment.student_id),
            topic=exercise.topic,
            is_success=True,
            error_type=None,
            with_help=palier > 1,
        )

    await db.commit()

    # Streamer le feedback
    yield feedback_result.feedback

    if needs_reteach:
        from sqlalchemy import select
        from app.models.course import ClassMembership
        from app.models.exercise import Exercise, ExerciseAssignment
        from app.models.progress import StudentProgress
        from app.services.nlp.t4_explain import generate_explanation
        from app.services.nlp.t5_exercise import generate_exercise

        membership_result = await db.execute(
            select(ClassMembership.class_id)
            .where(ClassMembership.student_id == assignment.student_id)
            .limit(1)
        )
        class_id = membership_result.scalar_one_or_none()
        yield "\n\n### Reprise ciblée\n\nReprenons cette notion avant un nouvel exercice.\n\n"
        async for chunk in generate_explanation(
            topic=exercise.topic,
            level=user_level,
            class_id=str(class_id) if class_id else None,
        ):
            yield chunk

        level_result = await db.execute(
            select(StudentProgress.current_level).where(
                StudentProgress.student_id == assignment.student_id,
                StudentProgress.topic_code == exercise.topic,
            )
        )
        target_level = level_result.scalar_one_or_none() or 1
        targeted = await generate_exercise(
            topic=exercise.topic,
            level=user_level,
            difficulty=max(1, min(4, target_level)),
        )
        if targeted:
            followup = Exercise(
                topic=targeted.notion,
                level=user_level,
                difficulty=targeted.niveau,
                statement=targeted.enonce,
                solution_steps=targeted.etapes,
                solution=targeted.reponse,
                probable_errors=targeted.erreurs_probables,
                sympy_verified=targeted.sympy_verified,
                is_valid=True,
            )
            db.add(followup)
            await db.flush()
            db.add(
                ExerciseAssignment(
                    exercise_id=followup.id,
                    student_id=assignment.student_id,
                )
            )
            await db.commit()
            yield f"\n\n**Exercice ciblé — niveau {targeted.niveau}/4**\n\n{targeted.enonce}"


def _advance_palier(current_palier: int, attempt_count: int) -> int:
    """
    Détermine le prochain palier selon les règles BF6.
    1ère demande → palier 1
    Blocage persistant → palier 2
    2 tentatives sans succès → palier 3
    3 tentatives sans succès → palier 4
    """
    return min(4, max(current_palier, attempt_count + 1))


async def _update_progress(
    db: AsyncSession,
    student_id: str,
    topic: str,
    is_success: bool,
    error_type: Optional[str],
    with_help: bool = False,
) -> Optional[str]:
    """Met à jour StudentProgress selon les règles BF7."""
    from sqlalchemy import select
    from app.models.progress import StudentProgress

    result = await db.execute(
        select(StudentProgress).where(
            StudentProgress.student_id == uuid.UUID(student_id),
            StudentProgress.topic_code == topic,
        )
    )
    progress = result.scalar_one_or_none()

    if not progress:
        progress = StudentProgress(
            student_id=uuid.UUID(student_id),
            topic_code=topic,
            topic_name=topic.replace("_", " ").title(),
        )
        db.add(progress)

    if is_success and not with_help:
        progress.record_success_no_help()
    elif is_success:
        progress.consecutive_successes = 0
        progress.total_successes = (progress.total_successes or 0) + 1
        progress.total_exercises = (progress.total_exercises or 0) + 1
        progress.last_activity_at = datetime.now(timezone.utc)
    else:
        progress.record_error(error_type or "methode")

    # Vérifier RÈGLE 2 (BF7) : 2 erreurs du même type → nouvelle explication
    needs_reteach = progress.needs_reteaching()
    if needs_reteach:
        log.info("BF7 Rule 2 triggered: re-teaching needed", topic=topic, error_type=needs_reteach)
    return needs_reteach


def _get_default_difficulty(level: str) -> int:
    """Niveau de difficulté par défaut selon le profil de l'élève."""
    if level == "universite":
        return 3
    if level == "lycee":
        return 2
    return 1


async def _get_adaptive_difficulty(
    db: AsyncSession,
    user_pseudonym: str,
    topic_code: str,
    user_level: str,
) -> int:
    """Use the learner's saved mastery level when choosing the next exercise."""
    from sqlalchemy import select
    from app.models.progress import StudentProgress
    from app.models.user import StudentProfile, User

    student_result = await db.execute(
        select(StudentProfile.id)
        .join(User, StudentProfile.user_id == User.id)
        .where(User.pseudonym == user_pseudonym)
    )
    student_id = student_result.scalar_one_or_none()
    if student_id is None:
        return _get_default_difficulty(user_level)

    progress_result = await db.execute(
        select(StudentProgress.current_level).where(
            StudentProgress.student_id == student_id,
            StudentProgress.topic_code == topic_code,
        )
    )
    current_level = progress_result.scalar_one_or_none()
    if current_level is None:
        return _get_default_difficulty(user_level)
    return max(1, min(4, current_level))
