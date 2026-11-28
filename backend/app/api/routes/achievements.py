"""Routes badges et récompenses."""
import uuid as uuid_module
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.core.database import get_db
from app.models.user import User
from app.models.achievement import Achievement, StudentAchievement
from app.api.deps import get_current_user, get_current_student

router = APIRouter(prefix="/achievements", tags=["Badges"])


@router.get("/my")
async def get_my_achievements(
    current_user: User = Depends(get_current_student),
    db: AsyncSession = Depends(get_db),
):
    """Retourne les badges obtenus et disponibles pour l'élève connecté."""
    await db.refresh(current_user, ["student_profile"])
    if not current_user.student_profile:
        return {"earned": [], "available": []}

    # Tous les badges
    all_achievements = (await db.execute(select(Achievement))).scalars().all()

    # Badges obtenus
    earned_result = await db.execute(
        select(StudentAchievement)
        .where(StudentAchievement.student_id == current_user.student_profile.id)
    )
    earned = {sa.achievement_id: sa.earned_at for sa in earned_result.scalars().all()}

    earned_list = []
    locked_list = []

    for ach in all_achievements:
        item = {
            "id": ach.id,
            "code": ach.code,
            "name": ach.name,
            "description": ach.description,
            "icon": ach.icon,
            "category": ach.category,
            "condition_type": ach.condition_type,
            "condition_value": ach.condition_value,
        }
        if ach.id in earned:
            earned_list.append({**item, "earned_at": earned[ach.id].isoformat()})
        else:
            locked_list.append(item)

    return {
        "earned": earned_list,
        "locked": locked_list,
        "earned_count": len(earned_list),
        "total_count": len(all_achievements),
    }


async def check_and_award(
    db: AsyncSession,
    student_id: uuid_module.UUID,
    user_id: uuid_module.UUID,
    event_type: str,
    context: dict = None,
):
    """
    Vérifie et attribue des badges selon l'événement.
    event_type: "exercise_attempted", "exercise_success", "no_hint_success", "topic_mastered", "level_4_unlocked", "streak"
    """
    from app.models.notification import Notification, NotificationType

    context = context or {}
    all_achievements = (await db.execute(select(Achievement))).scalars().all()

    for ach in all_achievements:
        # Vérifier si déjà obtenu
        existing = await db.execute(
            select(StudentAchievement).where(
                StudentAchievement.student_id == student_id,
                StudentAchievement.achievement_id == ach.id,
            )
        )
        if existing.scalar_one_or_none():
            continue

        earned = False

        if ach.condition_type == "first_exercise" and event_type == "exercise_attempted":
            earned = True
        elif ach.condition_type == "first_success" and event_type == "exercise_success":
            earned = True
        elif ach.condition_type == "no_hint_success" and event_type == "no_hint_success":
            earned = True
        elif ach.condition_type == "topic_mastered" and event_type == "topic_mastered":
            earned = True
        elif ach.condition_type == "level_4_unlocked" and event_type == "level_4_unlocked":
            earned = True
        elif ach.condition_type == "streak" and event_type == "streak":
            streak_count = context.get("streak", 0)
            if streak_count >= ach.condition_value:
                earned = True

        if earned:
            sa = StudentAchievement(
                student_id=student_id,
                achievement_id=ach.id,
            )
            db.add(sa)

            # Notification de badge
            notif = Notification(
                user_id=user_id,
                type=NotificationType.BADGE_EARNED,
                title=f"{ach.icon} Badge obtenu : {ach.name}",
                body=ach.description,
                icon=ach.icon,
                related_id=str(ach.id),
                related_type="achievement",
            )
            db.add(notif)

    await db.flush()
