"""Routes du tableau de bord enseignant — BF8."""
import csv
import io
import uuid
from collections import Counter
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, case

from app.core.database import get_db
from app.models.user import User, StudentProfile
from app.models.course import Class, ClassMembership, Course
from app.models.progress import StudentProgress
from app.models.exercise import Exercise, ExerciseAssignment, Correction
from app.api.deps import get_current_teacher

router = APIRouter(prefix="/teacher", tags=["Enseignant"])


class CreateClassRequest(BaseModel):
    name: str
    level: str
    subject: str = "Mathématiques"
    academic_year: Optional[str] = None


@router.post("/classes")
async def create_class(
    request: CreateClassRequest,
    current_user: User = Depends(get_current_teacher),
    db: AsyncSession = Depends(get_db),
):
    """Crée une nouvelle classe."""
    await db.refresh(current_user, ["teacher_profile"])

    class_ = Class(
        teacher_id=current_user.teacher_profile.id,
        name=request.name,
        level=request.level,
        subject=request.subject,
        academic_year=request.academic_year,
    )
    db.add(class_)
    await db.commit()
    await db.refresh(class_)

    return {
        "id": str(class_.id),
        "name": class_.name,
        "level": class_.level,
        "subject": class_.subject,
    }


@router.get("/classes")
async def list_classes(
    current_user: User = Depends(get_current_teacher),
    db: AsyncSession = Depends(get_db),
):
    """Liste les classes de l'enseignant."""
    await db.refresh(current_user, ["teacher_profile"])

    result = await db.execute(
        select(Class, func.count(ClassMembership.id).label("student_count"))
        .outerjoin(ClassMembership)
        .where(Class.teacher_id == current_user.teacher_profile.id)
        .group_by(Class.id)
        .order_by(Class.created_at.desc())
    )
    rows = result.all()

    return [
        {
            "id": str(row.Class.id),
            "name": row.Class.name,
            "level": row.Class.level,
            "subject": row.Class.subject,
            "student_count": row.student_count or 0,
            "academic_year": row.Class.academic_year,
        }
        for row in rows
    ]


async def _get_owned_class(class_id: str, teacher_id: uuid.UUID, db: AsyncSession) -> Class:
    class_result = await db.execute(
        select(Class).where(
            Class.id == uuid.UUID(class_id),
            Class.teacher_id == teacher_id,
        )
    )
    class_ = class_result.scalar_one_or_none()
    if not class_:
        raise HTTPException(status_code=403, detail="Classe non trouvée.")
    return class_


async def _build_class_dashboard(class_id: str, class_: Class, db: AsyncSession) -> dict:
    members_result = await db.execute(
        select(ClassMembership).where(ClassMembership.class_id == uuid.UUID(class_id))
    )
    memberships = members_result.scalars().all()
    student_ids = [m.student_id for m in memberships]

    if not student_ids:
        return {
            "class": {"id": class_id, "name": class_.name, "level": class_.level},
            "student_count": 0,
            "topics": [],
            "top_errors": [],
            "alerts": [],
        }

    progress_result = await db.execute(
        select(
            StudentProgress.topic_code,
            StudentProgress.topic_name,
            func.count().label("student_count"),
            func.avg(StudentProgress.total_exercises).label("avg_exercises"),
            func.avg(
                case(
                    (StudentProgress.total_exercises > 0,
                     StudentProgress.total_successes * 100.0 / StudentProgress.total_exercises),
                    else_=0
                )
            ).label("avg_success_rate"),
            func.count().filter(StudentProgress.is_acquired == True).label("acquired_count"),
        )
        .where(StudentProgress.student_id.in_(student_ids))
        .group_by(StudentProgress.topic_code, StudentProgress.topic_name)
        .order_by(func.count().desc())
    )
    topics = progress_result.all()

    student_rows_result = await db.execute(
        select(StudentProgress, User.pseudonym)
        .join(StudentProfile, StudentProfile.id == StudentProgress.student_id)
        .join(User, User.id == StudentProfile.user_id)
        .where(StudentProgress.student_id.in_(student_ids))
    )
    all_errors = []
    alerts = []
    for prog, pseudonym in student_rows_result.all():
        recent = prog.recent_errors or []
        all_errors.extend(recent)
        if prog.needs_reteaching or len(recent) >= 3:
            dominant = Counter(recent).most_common(1)[0][0] if recent else "methode"
            alerts.append({
                "student_pseudonym": pseudonym,
                "topic_code": prog.topic_code,
                "topic_name": prog.topic_name,
                "dominant_error": dominant,
                "dominant_error_label": _error_label(dominant),
                "recent_error_count": len(recent),
            })

    error_counts = Counter(all_errors).most_common(10)

    return {
        "class": {"id": class_id, "name": class_.name, "level": class_.level},
        "student_count": len(student_ids),
        "topics": [
            {
                "code": t.topic_code,
                "name": t.topic_name,
                "students_active": t.student_count,
                "avg_exercises": round(float(t.avg_exercises or 0), 1),
                "avg_success_rate": round(float(t.avg_success_rate or 0), 1),
                "acquired_count": t.acquired_count,
            }
            for t in topics
        ],
        "top_errors": [
            {"type": err_type, "count": count, "label": _error_label(err_type)}
            for err_type, count in error_counts
        ],
        "alerts": alerts,
    }


@router.get("/classes/{class_id}/dashboard")
async def get_class_dashboard(
    class_id: str,
    current_user: User = Depends(get_current_teacher),
    db: AsyncSession = Depends(get_db),
):
    """
    Tableau de bord d'une classe : notions, erreurs fréquentes et alertes élèves.
    BF8 : Vue enseignant.
    """
    await db.refresh(current_user, ["teacher_profile"])
    class_ = await _get_owned_class(class_id, current_user.teacher_profile.id, db)
    return await _build_class_dashboard(class_id, class_, db)


@router.get("/classes/{class_id}/export")
async def export_class_csv(
    class_id: str,
    current_user: User = Depends(get_current_teacher),
    db: AsyncSession = Depends(get_db),
):
    """Exporte le bilan de la classe au format CSV."""
    await db.refresh(current_user, ["teacher_profile"])
    class_ = await _get_owned_class(class_id, current_user.teacher_profile.id, db)
    data = await _build_class_dashboard(class_id, class_, db)

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["Classe", data["class"]["name"], "Niveau", data["class"]["level"], "Élèves", data["student_count"]])
    writer.writerow([])
    writer.writerow(["Notion", "Élèves actifs", "Exercices moyens", "Taux de réussite (%)", "Acquis"])
    for t in data["topics"]:
        writer.writerow([t["name"], t["students_active"], t["avg_exercises"], t["avg_success_rate"], t["acquired_count"]])
    writer.writerow([])
    writer.writerow(["Erreur fréquente", "Occurrences"])
    for e in data["top_errors"]:
        writer.writerow([e["label"], e["count"]])
    writer.writerow([])
    writer.writerow(["Alerte élève (pseudonyme)", "Notion", "Erreur dominante", "Nb erreurs récentes"])
    for a in data["alerts"]:
        writer.writerow([a["student_pseudonym"], a["topic_name"], a["dominant_error_label"], a["recent_error_count"]])

    return Response(
        content=buf.getvalue().encode("utf-8-sig"),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="bilan_{class_id[:8]}.csv"'},
    )


def _error_label(error_type: str) -> str:
    labels = {
        "calcul": "Erreur de calcul",
        "methode": "Erreur de méthode",
        "comprehension": "Erreur de compréhension",
        "inattention": "Erreur d'inattention",
    }
    return labels.get(error_type, error_type)


@router.get("/classes/{class_id}/students")
async def list_class_students(
    class_id: str,
    current_user: User = Depends(get_current_teacher),
    db: AsyncSession = Depends(get_db),
):
    """Liste des élèves d'une classe avec statistiques agrégées."""
    await db.refresh(current_user, ["teacher_profile"])
    class_ = await _get_owned_class(class_id, current_user.teacher_profile.id, db)

    members_result = await db.execute(
        select(ClassMembership).where(ClassMembership.class_id == uuid.UUID(class_id))
    )
    memberships = members_result.scalars().all()

    out = []
    for m in memberships:
        # Récupérer profil et user
        sp_result = await db.execute(
            select(StudentProfile, User.pseudonym, User.id.label("user_id"))
            .join(User, User.id == StudentProfile.user_id)
            .where(StudentProfile.id == m.student_id)
        )
        row = sp_result.first()
        if not row:
            continue
        sp, pseudonym, user_id = row

        # Stats agrégées
        stats_result = await db.execute(
            select(
                func.sum(StudentProgress.total_exercises).label("total_exercises"),
                func.sum(StudentProgress.total_successes).label("total_successes"),
                func.count(StudentProgress.id).label("topics_count"),
                func.count().filter(StudentProgress.is_acquired == True).label("acquired_count"),
                func.max(StudentProgress.last_activity_at).label("last_activity"),
            ).where(StudentProgress.student_id == m.student_id)
        )
        stats = stats_result.first()

        total_ex = stats.total_exercises or 0
        total_ok = stats.total_successes or 0

        # Alerte : taux de réussite < 40%
        success_rate = round(total_ok / total_ex * 100, 1) if total_ex > 0 else 0
        needs_help = success_rate < 40 and total_ex >= 3

        out.append({
            "student_id": str(m.student_id),
            "pseudonym": pseudonym,
            "display_name": sp.display_name,
            "level": sp.level.value if sp.level else "college",
            "grade": sp.grade,
            "total_exercises": total_ex,
            "total_successes": total_ok,
            "success_rate": success_rate,
            "topics_count": stats.topics_count or 0,
            "topics_acquired": stats.acquired_count or 0,
            "last_activity": stats.last_activity.isoformat() if stats.last_activity else None,
            "needs_help": needs_help,
        })

    return {
        "class_id": class_id,
        "class_name": class_.name,
        "students": out,
    }


@router.post("/classes/{class_id}/students")
async def add_student_to_class(
    class_id: str,
    body: dict,
    current_user: User = Depends(get_current_teacher),
    db: AsyncSession = Depends(get_db),
):
    """Inscrit un élève dans la classe par son email, pseudonyme ou ID."""
    await db.refresh(current_user, ["teacher_profile"])
    class_ = await _get_owned_class(class_id, current_user.teacher_profile.id, db)

    identifier = (body.get("identifier") or body.get("email") or "").strip()
    if not identifier:
        raise HTTPException(status_code=400, detail="Veuillez renseigner un email ou pseudonyme d'élève.")

    # Chercher l'élève par email, pseudonyme ou student_profile.id
    target_student_profile = None
    try:
        cand_uuid = uuid.UUID(identifier)
        sp_by_id = (await db.execute(
            select(StudentProfile).where(StudentProfile.id == cand_uuid)
        )).scalar_one_or_none()
        if sp_by_id:
            target_student_profile = sp_by_id
    except ValueError:
        pass

    if not target_student_profile:
        user_match = (await db.execute(
            select(User)
            .where((User.email == identifier.lower()) | (User.pseudonym == identifier))
        )).scalar_one_or_none()
        if user_match:
            await db.refresh(user_match, ["student_profile"])
            target_student_profile = user_match.student_profile

    if not target_student_profile:
        # Recherche par display_name
        sp_by_name = (await db.execute(
            select(StudentProfile).where(StudentProfile.display_name.ilike(f"%{identifier}%"))
        )).scalars().first()
        target_student_profile = sp_by_name

    if not target_student_profile:
        raise HTTPException(status_code=404, detail=f"Élève « {identifier} » introuvable.")

    # Vérifier si déjà inscrit
    existing = (await db.execute(
        select(ClassMembership).where(
            ClassMembership.class_id == class_.id,
            ClassMembership.student_id == target_student_profile.id,
        )
    )).scalar_one_or_none()

    if existing:
        return {"ok": True, "message": "L'élève est déjà inscrit dans cette classe.", "student_id": str(target_student_profile.id)}

    membership = ClassMembership(
        class_id=class_.id,
        student_id=target_student_profile.id,
    )
    db.add(membership)
    await db.commit()

    return {
        "ok": True,
        "message": f"Élève {target_student_profile.display_name} inscrit avec succès !",
        "student_id": str(target_student_profile.id),
        "display_name": target_student_profile.display_name,
    }


@router.delete("/classes/{class_id}/students/{student_id}")
async def remove_student_from_class(
    class_id: str,
    student_id: str,
    current_user: User = Depends(get_current_teacher),
    db: AsyncSession = Depends(get_db),
):
    """Retire un élève d'une classe."""
    await db.refresh(current_user, ["teacher_profile"])
    class_ = await _get_owned_class(class_id, current_user.teacher_profile.id, db)

    try:
        s_uuid = uuid.UUID(student_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="ID élève invalide.")

    membership = (await db.execute(
        select(ClassMembership).where(
            ClassMembership.class_id == class_.id,
            ClassMembership.student_id == s_uuid,
        )
    )).scalar_one_or_none()

    if not membership:
        raise HTTPException(status_code=404, detail="Cet élève n'est pas dans cette classe.")

    await db.delete(membership)
    await db.commit()
    return {"ok": True, "message": "Élève retiré de la classe."}


@router.post("/classes/{class_id}/exercises")
async def create_class_exercise(
    class_id: str,
    body: dict,
    current_user: User = Depends(get_current_teacher),
    db: AsyncSession = Depends(get_db),
):
    """Crée un exercice personnalisé par l'enseignant pour sa classe / cours."""
    await db.refresh(current_user, ["teacher_profile"])
    class_ = await _get_owned_class(class_id, current_user.teacher_profile.id, db)

    statement = (body.get("statement") or body.get("enonce") or "").strip()
    solution = (body.get("solution") or body.get("reponse") or "").strip()
    topic = (body.get("topic") or body.get("notion") or "mathematiques").strip().casefold()
    level = body.get("level") or class_.level or "college"
    difficulty = max(1, min(4, int(body.get("difficulty") or body.get("niveau") or 1)))
    steps = body.get("solution_steps") or body.get("etapes") or [solution]

    if not statement:
        raise HTTPException(status_code=400, detail="L'énoncé de l'exercice est requis.")
    if not solution:
        raise HTTPException(status_code=400, detail="La réponse/solution attendue est requise.")

    course_id = None
    if body.get("course_id"):
        try:
            course_id = uuid.UUID(body["course_id"])
        except ValueError:
            pass

    exercise = Exercise(
        topic=topic,
        level=level,
        difficulty=difficulty,
        statement=statement,
        solution_steps=steps,
        solution=solution,
        probable_errors=body.get("probable_errors", []),
        sympy_verified=True,
        is_valid=True,
        course_id=course_id,
    )
    db.add(exercise)
    await db.commit()
    await db.refresh(exercise)

    return {
        "id": str(exercise.id),
        "topic": exercise.topic,
        "difficulty": exercise.difficulty,
        "statement": exercise.statement,
        "solution": exercise.solution,
        "course_id": str(exercise.course_id) if exercise.course_id else None,
        "message": "Exercice créé et ajouté au référentiel !",
    }


@router.get("/classes/{class_id}/exercises")
async def list_class_exercises(
    class_id: str,
    current_user: User = Depends(get_current_teacher),
    db: AsyncSession = Depends(get_db),
):
    """Liste les exercices créés pour les cours de cette classe."""
    await db.refresh(current_user, ["teacher_profile"])
    class_ = await _get_owned_class(class_id, current_user.teacher_profile.id, db)

    courses_result = await db.execute(
        select(Course.id).where(Course.class_id == class_.id)
    )
    course_ids = courses_result.scalars().all()

    if not course_ids:
        return []

    exercises_result = await db.execute(
        select(Exercise).where(Exercise.course_id.in_(course_ids)).order_by(Exercise.created_at.desc())
    )
    exercises = exercises_result.scalars().all()

    return [
        {
            "id": str(e.id),
            "topic": e.topic,
            "level": e.level,
            "difficulty": e.difficulty,
            "statement": e.statement,
            "solution": e.solution,
            "course_id": str(e.course_id),
            "created_at": e.created_at.isoformat() if e.created_at else None,
        }
        for e in exercises
    ]


@router.get("/classes/{class_id}/students/{student_id}")
async def get_student_dossier(
    class_id: str,
    student_id: str,
    current_user: User = Depends(get_current_teacher),
    db: AsyncSession = Depends(get_db),
):
    """Dossier pédagogique complet d'un élève."""
    await db.refresh(current_user, ["teacher_profile"])
    class_ = await _get_owned_class(class_id, current_user.teacher_profile.id, db)

    try:
        student_uuid = uuid.UUID(student_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="ID élève invalide.")

    # Vérifier que l'élève est dans la classe
    membership = await db.execute(
        select(ClassMembership).where(
            ClassMembership.class_id == uuid.UUID(class_id),
            ClassMembership.student_id == student_uuid,
        )
    )
    if not membership.scalar_one_or_none():
        raise HTTPException(status_code=403, detail="Cet élève n'est pas dans cette classe.")

    # Profil élève
    sp_result = await db.execute(
        select(StudentProfile, User.pseudonym, User.email)
        .join(User, User.id == StudentProfile.user_id)
        .where(StudentProfile.id == student_uuid)
    )
    sp_row = sp_result.first()
    if not sp_row:
        raise HTTPException(status_code=404, detail="Profil élève introuvable.")
    sp, pseudonym, email = sp_row

    # Progression par notion
    progresses = (await db.execute(
        select(StudentProgress)
        .where(StudentProgress.student_id == student_uuid)
        .order_by(StudentProgress.total_exercises.desc())
    )).scalars().all()

    # Dernières tentatives (exercices)
    assignments_result = await db.execute(
        select(ExerciseAssignment)
        .where(ExerciseAssignment.student_id == student_uuid)
        .order_by(ExerciseAssignment.assigned_at.desc())
        .limit(20)
    )
    recent_assignments = assignments_result.scalars().all()

    # Statistiques globales
    total_ex = sum(p.total_exercises for p in progresses)
    total_ok = sum(p.total_successes for p in progresses)
    topics_acquired = sum(1 for p in progresses if p.is_acquired)

    return {
        "student": {
            "id": str(sp.id),
            "pseudonym": pseudonym,
            "display_name": sp.display_name,
            "level": sp.level.value if sp.level else "college",
            "grade": sp.grade,
        },
        "global_stats": {
            "total_exercises": total_ex,
            "total_successes": total_ok,
            "success_rate": round(total_ok / total_ex * 100, 1) if total_ex > 0 else 0,
            "topics_worked": len(progresses),
            "topics_acquired": topics_acquired,
        },
        "topics": [
            {
                "topic_code": p.topic_code,
                "topic_name": p.topic_name,
                "current_level": p.current_level,
                "total_exercises": p.total_exercises,
                "total_successes": p.total_successes,
                "success_rate": round(p.total_successes / p.total_exercises * 100, 1) if p.total_exercises > 0 else 0,
                "consecutive_successes": p.consecutive_successes,
                "is_acquired": p.is_acquired,
                "recent_errors": p.recent_errors[-5:] if p.recent_errors else [],
                "last_activity": p.last_activity_at.isoformat() if p.last_activity_at else None,
            }
            for p in progresses
        ],
        "recent_exercises": [
            {
                "assignment_id": str(a.id),
                "attempt_count": a.attempt_count,
                "is_completed": a.is_completed,
                "is_success": a.is_success,
                "current_palier": a.current_palier,
                "assigned_at": a.assigned_at.isoformat(),
                "completed_at": a.completed_at.isoformat() if a.completed_at else None,
            }
            for a in recent_assignments
        ],
    }
