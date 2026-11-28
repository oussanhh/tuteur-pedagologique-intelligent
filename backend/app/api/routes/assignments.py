"""Routes devoirs (teacher) et soumissions (student)."""
import uuid
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.core.database import get_db
from app.models.user import User, UserRole
from app.models.assignment import Assignment, AssignmentQuestion, AssignmentSubmission, AssignmentAnswer, SubmissionStatus
from app.models.course import Class, ClassMembership
from app.api.deps import get_current_user, get_current_teacher, get_current_student

router = APIRouter(prefix="/assignments", tags=["Devoirs"])


# ===== ENSEIGNANT =====

@router.post("/")
async def create_assignment(
    body: dict,
    current_user: User = Depends(get_current_teacher),
    db: AsyncSession = Depends(get_db),
):
    """Crée un nouveau devoir."""
    await db.refresh(current_user, ["teacher_profile"])
    if not current_user.teacher_profile:
        raise HTTPException(status_code=400, detail="Profil enseignant introuvable.")

    # Vérifier que la classe appartient bien à l'enseignant
    class_id = body.get("class_id")
    if not class_id:
        raise HTTPException(status_code=400, detail="class_id requis.")
    try:
        class_uuid = uuid.UUID(class_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="class_id invalide.")

    cls = await db.execute(
        select(Class).where(
            Class.id == class_uuid,
            Class.teacher_id == current_user.teacher_profile.id,
        )
    )
    if not cls.scalar_one_or_none():
        raise HTTPException(status_code=403, detail="Classe non trouvée ou accès non autorisé.")

    due_date = None
    if body.get("due_date"):
        try:
            due_date = datetime.fromisoformat(body["due_date"])
        except Exception:
            pass

    assignment = Assignment(
        teacher_id=current_user.teacher_profile.id,
        class_id=class_uuid,
        title=body.get("title", "Devoir sans titre"),
        description=body.get("description"),
        instructions=body.get("instructions"),
        topic_code=(body.get("topic_code") or "").strip().casefold(),
        topic_name=body.get("topic_name") or body.get("topic_code", ""),
        school_level=body.get("school_level", "college"),
        difficulty_min=max(1, min(4, int(body.get("difficulty_min", 1)))),
        difficulty_max=max(1, min(4, int(body.get("difficulty_max", 3)))),
        due_date=due_date,
        max_score=float(body.get("max_score", 20.0)),
        is_published=False,
    )
    db.add(assignment)
    await db.commit()
    await db.refresh(assignment)
    return _serialize_assignment(assignment, questions=[], submissions_count=0)


@router.get("/teacher")
async def list_teacher_assignments(
    current_user: User = Depends(get_current_teacher),
    db: AsyncSession = Depends(get_db),
):
    """Liste les devoirs créés par l'enseignant."""
    await db.refresh(current_user, ["teacher_profile"])
    if not current_user.teacher_profile:
        return []

    result = await db.execute(
        select(Assignment)
        .where(Assignment.teacher_id == current_user.teacher_profile.id)
        .order_by(Assignment.created_at.desc())
    )
    assignments = result.scalars().all()
    out = []
    for a in assignments:
        questions = (await db.execute(
            select(AssignmentQuestion).where(AssignmentQuestion.assignment_id == a.id)
        )).scalars().all()
        subs_count = len((await db.execute(
            select(AssignmentSubmission).where(AssignmentSubmission.assignment_id == a.id)
        )).scalars().all())
        out.append(_serialize_assignment(a, questions, subs_count))
    return out


@router.post("/{assignment_id}/questions/generate")
async def add_ai_question(
    assignment_id: str,
    body: dict,
    current_user: User = Depends(get_current_teacher),
    db: AsyncSession = Depends(get_db),
):
    """Génère une question avec l'IA et l'ajoute au devoir."""
    await db.refresh(current_user, ["teacher_profile"])
    a = await _get_assignment_for_teacher(db, assignment_id, current_user)

    # Générer via T5
    from app.services.nlp.t5_exercise import generate_exercise as gen_ex
    difficulty = int(body.get("difficulty", a.difficulty_min))
    exercise = await gen_ex(
        topic=a.topic_code or a.title,
        level=a.school_level,
        difficulty=difficulty,
        context="",
    )

    if not exercise:
        raise HTTPException(
            status_code=503,
            detail="Impossible de générer un exercice pour cette notion.",
        )

    # Compter les questions actuelles pour l'ordre
    existing = (await db.execute(
        select(AssignmentQuestion).where(AssignmentQuestion.assignment_id == a.id)
    )).scalars().all()
    order_index = len(existing)

    question = AssignmentQuestion(
        assignment_id=a.id,
        question_text=exercise.enonce,
        expected_answer=exercise.reponse,
        solution_steps=exercise.etapes if hasattr(exercise, "etapes") else [],
        order_index=order_index,
        max_points=float(body.get("max_points", a.max_score / max(1, 5))),
    )
    db.add(question)
    await db.commit()
    await db.refresh(question)

    return {
        "id": str(question.id),
        "order_index": question.order_index,
        "question_text": question.question_text,
        "expected_answer": question.expected_answer,
        "solution_steps": question.solution_steps,
        "max_points": question.max_points,
    }


@router.post("/{assignment_id}/questions/manual")
async def add_manual_question(
    assignment_id: str,
    body: dict,
    current_user: User = Depends(get_current_teacher),
    db: AsyncSession = Depends(get_db),
):
    """Ajoute une question manuelle au devoir."""
    await db.refresh(current_user, ["teacher_profile"])
    a = await _get_assignment_for_teacher(db, assignment_id, current_user)

    existing = (await db.execute(
        select(AssignmentQuestion).where(AssignmentQuestion.assignment_id == a.id)
    )).scalars().all()

    question = AssignmentQuestion(
        assignment_id=a.id,
        question_text=body.get("question_text", ""),
        expected_answer=body.get("expected_answer"),
        solution_steps=body.get("solution_steps"),
        order_index=len(existing),
        max_points=float(body.get("max_points", 4.0)),
    )
    db.add(question)
    await db.commit()
    await db.refresh(question)

    return {
        "id": str(question.id),
        "order_index": question.order_index,
        "question_text": question.question_text,
        "expected_answer": question.expected_answer,
        "max_points": question.max_points,
    }


@router.post("/{assignment_id}/publish")
async def publish_assignment(
    assignment_id: str,
    current_user: User = Depends(get_current_teacher),
    db: AsyncSession = Depends(get_db),
):
    """Publie un devoir (le rend visible pour les élèves)."""
    await db.refresh(current_user, ["teacher_profile"])
    a = await _get_assignment_for_teacher(db, assignment_id, current_user)

    # Vérifier qu'il y a au moins une question
    questions = (await db.execute(
        select(AssignmentQuestion).where(AssignmentQuestion.assignment_id == a.id)
    )).scalars().all()
    if not questions:
        raise HTTPException(status_code=400, detail="Ajoutez au moins une question avant de publier.")

    a.is_published = True
    a.published_at = datetime.now(timezone.utc)
    await db.commit()

    # Notifier les élèves de la classe
    from app.models.notification import Notification, NotificationType
    members = (await db.execute(
        select(ClassMembership).where(ClassMembership.class_id == a.class_id)
    )).scalars().all()

    for member in members:
        # Récupérer l'user_id depuis le student_profile
        from app.models.user import StudentProfile
        sp = (await db.execute(
            select(StudentProfile).where(StudentProfile.id == member.student_id)
        )).scalar_one_or_none()
        if sp:
            notif = Notification(
                user_id=sp.user_id,
                type=NotificationType.NEW_ASSIGNMENT,
                title=f"📝 Nouveau devoir : {a.title}",
                body=f"Votre enseignant a publié un devoir sur « {a.topic_name} »."
                     + (f" À rendre avant le {a.due_date.strftime('%d/%m/%Y')}." if a.due_date else ""),
                icon="📝",
                related_id=str(a.id),
                related_type="assignment",
            )
            db.add(notif)

    await db.commit()
    return {"ok": True, "published": True}


@router.get("/{assignment_id}/results")
async def get_assignment_results(
    assignment_id: str,
    current_user: User = Depends(get_current_teacher),
    db: AsyncSession = Depends(get_db),
):
    """Consulte les soumissions et résultats d'un devoir (enseignant)."""
    await db.refresh(current_user, ["teacher_profile"])
    a = await _get_assignment_for_teacher(db, assignment_id, current_user)

    submissions = (await db.execute(
        select(AssignmentSubmission).where(AssignmentSubmission.assignment_id == a.id)
    )).scalars().all()

    out = []
    for sub in submissions:
        from app.models.user import StudentProfile, User as UserModel
        sp = (await db.execute(
            select(StudentProfile).where(StudentProfile.id == sub.student_id)
        )).scalar_one_or_none()
        student_name = "Élève"
        if sp:
            user = (await db.execute(select(UserModel).where(UserModel.id == sp.user_id))).scalar_one_or_none()
            if user:
                student_name = user.pseudonym or user.email

        answers = (await db.execute(
            select(AssignmentAnswer).where(AssignmentAnswer.submission_id == sub.id)
        )).scalars().all()

        out.append({
            "submission_id": str(sub.id),
            "student_id": str(sub.student_id),
            "student_name": student_name,
            "status": sub.status,
            "submitted_at": sub.submitted_at.isoformat() if sub.submitted_at else None,
            "total_score": sub.total_score,
            "teacher_feedback": sub.teacher_feedback,
            "answers_count": len(answers),
        })

    return {
        "assignment_id": str(a.id),
        "title": a.title,
        "total_submissions": len(submissions),
        "submissions": out,
    }


# ===== ÉTUDIANT =====

@router.get("/my")
async def list_student_assignments(
    current_user: User = Depends(get_current_student),
    db: AsyncSession = Depends(get_db),
):
    """Liste les devoirs disponibles pour l'élève connecté."""
    await db.refresh(current_user, ["student_profile"])
    if not current_user.student_profile:
        return []

    # Trouver les classes de l'élève
    memberships = (await db.execute(
        select(ClassMembership).where(ClassMembership.student_id == current_user.student_profile.id)
    )).scalars().all()
    class_ids = [m.class_id for m in memberships]

    if class_ids:
        # Devoirs publiés pour ses classes
        result = await db.execute(
            select(Assignment)
            .where(Assignment.class_id.in_(class_ids), Assignment.is_published == True)
            .order_by(Assignment.published_at.desc())
        )
        assignments = result.scalars().all()
        if not assignments:
            # Fallback : afficher les devoirs publiés de l'établissement
            fallback_res = await db.execute(
                select(Assignment)
                .where(Assignment.is_published == True)
                .order_by(Assignment.published_at.desc())
                .limit(20)
            )
            assignments = fallback_res.scalars().all()
    else:
        # Fallback pour élève sans classe encore attribuée : afficher les devoirs publiés
        result = await db.execute(
            select(Assignment)
            .where(Assignment.is_published == True)
            .order_by(Assignment.published_at.desc())
            .limit(20)
        )
        assignments = result.scalars().all()

    out = []
    for a in assignments:
        # Statut de soumission
        sub = (await db.execute(
            select(AssignmentSubmission).where(
                AssignmentSubmission.assignment_id == a.id,
                AssignmentSubmission.student_id == current_user.student_profile.id,
            )
        )).scalar_one_or_none()

        questions = (await db.execute(
            select(AssignmentQuestion).where(AssignmentQuestion.assignment_id == a.id)
        )).scalars().all()

        out.append({
            **_serialize_assignment(a, questions, 0),
            "submission_status": sub.status if sub else "not_started",
            "submission_id": str(sub.id) if sub else None,
            "my_score": sub.total_score if sub else None,
        })
    return out


@router.get("/{assignment_id}")
async def get_assignment_detail(
    assignment_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Détail d'un devoir (élève ou enseignant)."""
    try:
        a_uuid = uuid.UUID(assignment_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="ID invalide.")

    a = (await db.execute(select(Assignment).where(Assignment.id == a_uuid))).scalar_one_or_none()
    if not a:
        raise HTTPException(status_code=404, detail="Devoir introuvable.")

    # Accès enseignant
    if current_user.role in (UserRole.TEACHER,):
        await db.refresh(current_user, ["teacher_profile"])
        if not current_user.teacher_profile or a.teacher_id != current_user.teacher_profile.id:
            raise HTTPException(status_code=403, detail="Accès refusé.")

    questions = (await db.execute(
        select(AssignmentQuestion)
        .where(AssignmentQuestion.assignment_id == a.id)
        .order_by(AssignmentQuestion.order_index)
    )).scalars().all()

    result = _serialize_assignment(a, questions, 0)
    result["questions"] = [
        {
            "id": str(q.id),
            "order_index": q.order_index,
            "question_text": q.question_text,
            "max_points": q.max_points,
            # Ne pas exposer la réponse attendue aux élèves
            "expected_answer": q.expected_answer if current_user.role != UserRole.STUDENT else None,
        }
        for q in questions
    ]
    return result


@router.post("/{assignment_id}/submit")
async def submit_assignment(
    assignment_id: str,
    body: dict,
    current_user: User = Depends(get_current_student),
    db: AsyncSession = Depends(get_db),
):
    """Soumet les réponses d'un élève pour un devoir."""
    await db.refresh(current_user, ["student_profile"])
    if not current_user.student_profile:
        raise HTTPException(status_code=400, detail="Profil élève introuvable.")

    try:
        a_uuid = uuid.UUID(assignment_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="ID invalide.")

    a = (await db.execute(select(Assignment).where(Assignment.id == a_uuid, Assignment.is_published == True))).scalar_one_or_none()
    if not a:
        raise HTTPException(status_code=404, detail="Devoir introuvable.")

    # Vérifier que l'élève est dans la classe (ou l'inscrire automatiquement pour lier la copie)
    membership = (await db.execute(
        select(ClassMembership).where(
            ClassMembership.class_id == a.class_id,
            ClassMembership.student_id == current_user.student_profile.id,
        )
    )).scalar_one_or_none()
    if not membership:
        membership = ClassMembership(
            class_id=a.class_id,
            student_id=current_user.student_profile.id,
        )
        db.add(membership)
        await db.flush()

    # Récupérer ou créer la soumission
    sub = (await db.execute(
        select(AssignmentSubmission).where(
            AssignmentSubmission.assignment_id == a.id,
            AssignmentSubmission.student_id == current_user.student_profile.id,
        )
    )).scalar_one_or_none()

    if sub and sub.status == SubmissionStatus.SUBMITTED:
        raise HTTPException(status_code=400, detail="Vous avez déjà soumis ce devoir.")

    if not sub:
        sub = AssignmentSubmission(
            assignment_id=a.id,
            student_id=current_user.student_profile.id,
            status=SubmissionStatus.IN_PROGRESS,
            started_at=datetime.now(timezone.utc),
        )
        db.add(sub)
        await db.flush()

    # Enregistrer les réponses
    answers_data: list = body.get("answers", [])
    questions = (await db.execute(
        select(AssignmentQuestion).where(AssignmentQuestion.assignment_id == a.id)
    )).scalars().all()
    question_map = {str(q.id): q for q in questions}

    total_score = 0.0
    for ans in answers_data:
        q_id = ans.get("question_id")
        student_answer = ans.get("answer", "")
        if q_id not in question_map:
            continue
        q = question_map[q_id]

        # Correction simple : comparer (sera améliorée via T7)
        is_correct = False
        if q.expected_answer:
            from app.services.nlp.safe_math import compare_math_answers
            is_correct = compare_math_answers(student_answer, q.expected_answer)
        score = q.max_points if is_correct else 0.0
        total_score += score

        aa = AssignmentAnswer(
            submission_id=sub.id,
            question_id=q.id,
            student_answer=student_answer,
            is_correct=is_correct,
            score=score,
        )
        db.add(aa)

    sub.status = SubmissionStatus.SUBMITTED
    sub.submitted_at = datetime.now(timezone.utc)
    sub.total_score = total_score

    await db.commit()

    return {
        "ok": True,
        "submission_id": str(sub.id),
        "total_score": total_score,
        "max_score": a.max_score,
    }


# ===== HELPERS =====

def _serialize_assignment(a: Assignment, questions: list, submissions_count: int) -> dict:
    return {
        "id": str(a.id),
        "title": a.title,
        "description": a.description,
        "instructions": a.instructions,
        "topic_code": a.topic_code,
        "topic_name": a.topic_name,
        "school_level": a.school_level,
        "difficulty_min": a.difficulty_min,
        "difficulty_max": a.difficulty_max,
        "due_date": a.due_date.isoformat() if a.due_date else None,
        "is_published": a.is_published,
        "published_at": a.published_at.isoformat() if a.published_at else None,
        "max_score": a.max_score,
        "questions_count": len(questions),
        "submissions_count": submissions_count,
        "created_at": a.created_at.isoformat(),
    }


async def _get_assignment_for_teacher(
    db: AsyncSession, assignment_id: str, current_user: User
) -> Assignment:
    try:
        a_uuid = uuid.UUID(assignment_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="ID invalide.")

    a = (await db.execute(
        select(Assignment).where(
            Assignment.id == a_uuid,
            Assignment.teacher_id == current_user.teacher_profile.id,
        )
    )).scalar_one_or_none()

    if not a:
        raise HTTPException(status_code=404, detail="Devoir introuvable ou accès non autorisé.")
    return a
