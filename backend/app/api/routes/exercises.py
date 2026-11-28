"""Routes pour les exercices — génération, soumission et correction."""
import uuid

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.core.database import get_db
from app.core.config import settings
from app.models.user import User, UserRole
from app.models.exercise import Exercise, ExerciseAssignment
from app.schemas.exercise import GenerateExerciseRequest
from app.api.deps import get_current_user
from app.api.class_access import resolve_class_id
from app.services.nlp.t10_injection import detect_injection_async
from app.services.nlp.t9_anonymize import anonymize_text

router = APIRouter(prefix="/exercises", tags=["Exercices"])


@router.post("/generate")
async def generate_exercise(
    request: GenerateExerciseRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Génère un exercice validé par SymPy (T5).
    """
    from app.services.nlp.t5_exercise import generate_exercise as gen_ex
    from app.services.rag.retrieval import retrieve_context
    from app.services.exercise_pool import (
        exercise_pool_scope,
        schedule_pool_refill,
        take_exercise,
    )

    await db.refresh(current_user, ["student_profile", "teacher_profile"])
    class_id = await resolve_class_id(db, current_user, request.class_id)

    # Niveau de l'utilisateur
    level = request.level
    if not level:
        if current_user.role == UserRole.STUDENT and current_user.student_profile:
            level = current_user.student_profile.level.value
        else:
            level = "college"

    topic, _ = anonymize_text(request.topic.strip())
    topic = topic.casefold()
    injection = await detect_injection_async(topic)
    if injection.is_injection:
        raise HTTPException(
            status_code=400,
            detail="La notion contient une instruction non autorisée. Saisis uniquement une notion de mathématiques.",
        )
    difficulty = max(1, min(4, request.difficulty))
    # Contexte RAG si classe fournie
    context = ""
    if class_id:
        passages = await retrieve_context(
            query=request.topic,
            class_id=class_id,
            topic=request.topic,
        )
        if passages:
            context = "\n\n".join([p["content"] for p in passages[:3]])

    pool_scope = exercise_pool_scope(topic, level, context, class_id, difficulty)
    if current_user.role == UserRole.STUDENT and current_user.student_profile:
        exercise = await take_exercise(
            db,
            topic=topic,
            level=level,
            difficulty=difficulty,
            pool_scope=pool_scope,
            student_id=current_user.student_profile.id,
        )
        if exercise:
            assignment = ExerciseAssignment(
                exercise_id=exercise.id,
                student_id=current_user.student_profile.id,
            )
            db.add(assignment)
            await db.commit()
            if settings.has_llm:
                schedule_pool_refill(
                    topic=topic,
                    level=level,
                    difficulty=difficulty,
                    context=context,
                    pool_scope=pool_scope,
                    student_id=current_user.student_profile.id,
                )
            return {
                "id": str(exercise.id),
                "assignment_id": str(assignment.id),
                "topic": exercise.topic,
                "difficulty": exercise.difficulty,
                "statement": exercise.statement,
                "sympy_verified": exercise.sympy_verified,
                "current_palier": 1,
                "from_reserve": True,
            }

    if not settings.has_llm:
        raise HTTPException(
            status_code=503,
            detail="Aucun fournisseur IA n'est configure et aucun exercice compatible n'est en reserve.",
        )

    exercise_data = await gen_ex(
        topic=topic,
        level=level,
        difficulty=difficulty,
        context=context,
    )

    if not exercise_data:
        raise HTTPException(
            status_code=503,
            detail="Impossible de générer un exercice valide. Vérifiez la configuration LLM.",
        )

    # Stocker l'exercice en BDD
    exercise = Exercise(
        topic=topic,
        level=level,
        difficulty=exercise_data.niveau,
        statement=exercise_data.enonce,
        solution_steps=exercise_data.etapes,
        solution=exercise_data.reponse,
        probable_errors=exercise_data.erreurs_probables,
        sympy_verified=exercise_data.sympy_verified,
        is_valid=True,
        pool_scope=pool_scope,
    )
    db.add(exercise)
    await db.flush()

    # Créer l'assignation si l'utilisateur est un élève
    assignment_id = None
    if current_user.role == UserRole.STUDENT and current_user.student_profile:
        assignment = ExerciseAssignment(
            exercise_id=exercise.id,
            student_id=current_user.student_profile.id,
        )
        db.add(assignment)
        await db.flush()
        assignment_id = str(assignment.id)

    await db.commit()

    # Top up the reserve after returning the newly generated, verified exercise.
    if current_user.role == UserRole.STUDENT and current_user.student_profile:
        schedule_pool_refill(
            topic=topic,
            level=level,
            difficulty=exercise.difficulty,
            context=context,
            pool_scope=pool_scope,
            student_id=current_user.student_profile.id,
        )

    return {
        "id": str(exercise.id),
        "assignment_id": assignment_id,
        "topic": exercise.topic,
        "difficulty": exercise.difficulty,
        "statement": exercise.statement,
        "sympy_verified": exercise.sympy_verified,
        "current_palier": 1,
        "from_reserve": False,
    }


@router.post("/{exercise_id}/submit")
async def submit_answer(
    exercise_id: str,
    assignment_id: str,
    answer: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Soumet une réponse à un exercice — déclenche le pipeline de correction complet.
    T6 → T7 (SymPy) → T8 (feedback selon palier).
    """
    if not settings.has_llm:
        raise HTTPException(
            status_code=503,
            detail="Aucun fournisseur IA n'est configuré pour la correction. Ajoute GEMINI_API_KEY ou une autre clé dans .env puis redémarre le backend.",
        )

    from app.services.pedagogy.orchestrator import process_answer_stream

    await db.refresh(current_user, ["student_profile"])
    user_level = "college"
    if current_user.role == UserRole.STUDENT and current_user.student_profile:
        user_level = current_user.student_profile.level.value

    async def stream_correction():
        try:
            async for chunk in process_answer_stream(
                student_answer=answer,
                exercise_id=exercise_id,
                assignment_id=assignment_id,
                user_pseudonym=current_user.pseudonym,
                user_level=user_level,
                db=db,
            ):
                yield f"data: {chunk}\n\n"
        except Exception as exc:
            yield f"data: Une erreur est survenue lors de la correction : {str(exc)[:120]}\n\n"
        yield "data: [DONE]\n\n"

    return StreamingResponse(
        stream_correction(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.post("/{exercise_id}/hint")
async def request_hint(
    exercise_id: str,
    assignment_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Fournit un indice progressif (palier 1 à 4) pour un exercice en cours.
    """
    if not settings.has_llm:
        raise HTTPException(
            status_code=503,
            detail="Aucun fournisseur IA n'est configuré pour générer un indice.",
        )

    from app.services.nlp.t7_evaluate import EvaluationResult
    from app.services.nlp.t8_feedback import generate_feedback

    try:
        ex_uuid = uuid.UUID(exercise_id)
        as_uuid = uuid.UUID(assignment_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Identifiant invalide.")

    await db.refresh(current_user, ["student_profile"])
    exercise = await db.get(Exercise, ex_uuid)
    assignment = await db.get(ExerciseAssignment, as_uuid)
    if not exercise or not assignment or assignment.exercise_id != exercise.id:
        raise HTTPException(status_code=404, detail="Exercice ou assignation introuvable.")
    if current_user.student_profile and assignment.student_id != current_user.student_profile.id:
        raise HTTPException(status_code=403, detail="Accès refusé à cet exercice.")

    user_level = (
        current_user.student_profile.level.value
        if current_user.student_profile
        else "college"
    )
    used_palier = max(1, min(4, assignment.current_palier or 1))
    evaluation = EvaluationResult(
        is_correct=False,
        error_type="methode",
        error_explanation="L'élève demande un indice progressif pour démarrer ou continuer.",
    )
    feedback_result = await generate_feedback(
        evaluation=evaluation,
        palier=used_palier,
        exercise_statement=exercise.statement,
        correct_steps=exercise.solution_steps or [],
        correct_answer=exercise.solution or "",
        level=user_level,
    )

    assignment.current_palier = min(4, used_palier + 1)
    await db.commit()

    return {
        "hint": feedback_result.feedback,
        "palier": used_palier,
        "next_palier": assignment.current_palier,
    }


@router.get("/my")
async def get_my_exercises(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Liste les exercices assignés à l'élève connecté."""
    await db.refresh(current_user, ["student_profile"])

    if not current_user.student_profile:
        return []

    result = await db.execute(
        select(ExerciseAssignment, Exercise)
        .join(Exercise)
        .where(ExerciseAssignment.student_id == current_user.student_profile.id)
        .order_by(ExerciseAssignment.assigned_at.desc())
        .limit(20)
    )
    rows = result.all()

    return [
        {
            "assignment_id": str(row.ExerciseAssignment.id),
            "exercise_id": str(row.Exercise.id),
            "topic": row.Exercise.topic,
            "difficulty": row.Exercise.difficulty,
            "statement": row.Exercise.statement,
            "current_palier": row.ExerciseAssignment.current_palier,
            "attempt_count": row.ExerciseAssignment.attempt_count,
            "is_completed": row.ExerciseAssignment.is_completed,
            "is_success": row.ExerciseAssignment.is_success,
            "assigned_at": row.ExerciseAssignment.assigned_at.isoformat(),
        }
        for row in rows
    ]
