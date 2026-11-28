"""Routes de suivi de progression — BF7."""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from app.core.database import get_db
from app.models.user import User
from app.models.progress import StudentProgress
from app.api.deps import get_current_user, get_current_student

router = APIRouter(prefix="/progress", tags=["Progression"])


@router.get("/recommendations")
async def get_recommendations(
    current_user: User = Depends(get_current_student),
    db: AsyncSession = Depends(get_db),
):
    """Génère des recommandations pédagogiques personnalisées par IA (sur données réelles)."""
    await db.refresh(current_user, ["student_profile"])
    if not current_user.student_profile:
        return {"recommendations": []}

    progresses = (await db.execute(
        select(StudentProgress)
        .where(StudentProgress.student_id == current_user.student_profile.id)
        .order_by(StudentProgress.total_exercises.desc())
    )).scalars().all()

    from app.services.nlp.t11_recommend import generate_recommendations
    recs = await generate_recommendations(
        student_id=current_user.student_profile.id,
        db=db,
        progresses=list(progresses),
    )
    return {"recommendations": recs}


@router.get("/my")
async def get_my_progress(
    current_user: User = Depends(get_current_student),
    db: AsyncSession = Depends(get_db),
):
    """Retourne la progression de l'élève connecté sur toutes les notions."""
    await db.refresh(current_user, ["student_profile"])

    if not current_user.student_profile:
        return []

    result = await db.execute(
        select(StudentProgress)
        .where(StudentProgress.student_id == current_user.student_profile.id)
        .order_by(StudentProgress.updated_at.desc())
    )
    progresses = result.scalars().all()

    return [
        {
            "topic_code": p.topic_code,
            "topic_name": p.topic_name,
            "current_level": p.current_level,
            "consecutive_successes": p.consecutive_successes,
            "total_exercises": p.total_exercises,
            "total_successes": p.total_successes,
            "total_errors": p.total_errors,
            "success_rate": round(p.total_successes / p.total_exercises * 100, 1) if p.total_exercises > 0 else 0,
            "is_acquired": p.is_acquired,
            "recent_errors": p.recent_errors[-5:],
            "last_activity": p.last_activity_at.isoformat() if p.last_activity_at else None,
        }
        for p in progresses
    ]


@router.get("/summary")
async def get_progress_summary(
    current_user: User = Depends(get_current_student),
    db: AsyncSession = Depends(get_db),
):
    """Tableau de bord résumé de la progression."""
    await db.refresh(current_user, ["student_profile"])

    if not current_user.student_profile:
        return {}

    result = await db.execute(
        select(
            func.count(StudentProgress.id).label("topics_count"),
            func.sum(StudentProgress.total_exercises).label("total_exercises"),
            func.sum(StudentProgress.total_successes).label("total_successes"),
            func.count().filter(StudentProgress.is_acquired == True).label("acquired_count"),
        ).where(StudentProgress.student_id == current_user.student_profile.id)
    )
    row = result.one()

    # Erreurs récurrentes toutes notions confondues
    errors_result = await db.execute(
        select(StudentProgress.topic_code, StudentProgress.recent_errors)
        .where(StudentProgress.student_id == current_user.student_profile.id)
    )
    all_errors = []
    for prog_row in errors_result:
        all_errors.extend(prog_row.recent_errors or [])

    # Compter les types d'erreurs
    from collections import Counter
    error_counts = Counter(all_errors).most_common(5)

    return {
        "topics_worked": row.topics_count or 0,
        "total_exercises": row.total_exercises or 0,
        "total_successes": row.total_successes or 0,
        "topics_acquired": row.acquired_count or 0,
        "global_success_rate": round(
            (row.total_successes or 0) / (row.total_exercises or 1) * 100, 1
        ),
        "top_errors": [{"type": k, "count": v} for k, v in error_counts],
    }
