"""Routes parcours d'apprentissage adaptatif."""
import uuid
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.core.database import get_db
from app.models.user import User
from app.models.learning_path import LearningPath, LearningLevel, LevelStatus, PathStatus
from app.models.notification import Notification, NotificationType
from app.api.deps import get_current_user, get_current_student
from app.api.routes.achievements import check_and_award

router = APIRouter(prefix="/learning-path", tags=["Parcours adaptatif"])

LEVEL_LABELS = {
    1: "Application directe",
    2: "Exercices multi-étapes",
    3: "Synthèse de règles",
    4: "Problèmes concrets",
}


async def get_or_create_path(
    db: AsyncSession,
    student_id: uuid.UUID,
    topic_code: str,
    topic_name: str,
    school_level: str = "college",
) -> LearningPath:
    """Récupère ou crée un parcours pour un élève sur une notion."""
    result = await db.execute(
        select(LearningPath)
        .options(selectinload(LearningPath.levels))
        .where(
            LearningPath.student_id == student_id,
            LearningPath.topic_code == topic_code,
        )
        .order_by(LearningPath.updated_at.desc(), LearningPath.created_at.desc())
    )
    path = result.scalars().first()

    if path is None:
        path = LearningPath(
            student_id=student_id,
            topic_code=topic_code,
            topic_name=topic_name,
            school_level=school_level,
            current_level=1,
            status=PathStatus.ACTIVE,
            consecutive_no_hint_successes=0,
        )
        db.add(path)
        await db.flush()

        # Créer les 4 niveaux : niveau 1 disponible, les autres verrouillés
        for lv in range(1, 5):
            ll = LearningLevel(
                path_id=path.id,
                level=lv,
                status=LevelStatus.AVAILABLE if lv == 1 else LevelStatus.LOCKED,
                unlocked_at=datetime.now(timezone.utc) if lv == 1 else None,
            )
            db.add(ll)

        await db.commit()

        # Recharger proprement avec ses niveaux
        result = await db.execute(
            select(LearningPath)
            .options(selectinload(LearningPath.levels))
            .where(LearningPath.id == path.id)
        )
        path = result.scalar_one()

    return path


def _serialize_path(path: LearningPath) -> dict:
    levels_data = []
    for lv in sorted(path.levels, key=lambda x: x.level):
        levels_data.append({
            "level": lv.level,
            "label": LEVEL_LABELS.get(lv.level, f"Niveau {lv.level}"),
            "status": lv.status,
            "attempts": lv.attempts,
            "successes": lv.successes,
            "unlocked_at": lv.unlocked_at.isoformat() if lv.unlocked_at else None,
            "passed_at": lv.passed_at.isoformat() if lv.passed_at else None,
        })
    return {
        "id": str(path.id),
        "topic_code": path.topic_code,
        "topic_name": path.topic_name,
        "current_level": path.current_level,
        "status": path.status,
        "consecutive_no_hint_successes": path.consecutive_no_hint_successes,
        "mastery_threshold": path.mastery_threshold,
        "can_unlock_next": path.can_unlock_next(),
        "levels": levels_data,
        "current_level_label": LEVEL_LABELS.get(path.current_level, f"Niveau {path.current_level}"),
        "created_at": path.created_at.isoformat(),
        "updated_at": path.updated_at.isoformat(),
    }


@router.post("/start")
async def start_learning_path(
    body: dict,
    current_user: User = Depends(get_current_student),
    db: AsyncSession = Depends(get_db),
):
    """Démarre ou reprend un parcours d'apprentissage sur une notion."""
    await db.refresh(current_user, ["student_profile"])
    if not current_user.student_profile:
        raise HTTPException(status_code=400, detail="Profil élève introuvable.")

    topic_code = (body.get("topic_code") or "").strip().casefold()
    topic_name = body.get("topic_name") or topic_code
    school_level = body.get("school_level") or (
        current_user.student_profile.level.value if current_user.student_profile else "college"
    )

    if not topic_code:
        raise HTTPException(status_code=400, detail="La notion (topic_code) est requise.")

    path = await get_or_create_path(
        db,
        student_id=current_user.student_profile.id,
        topic_code=topic_code,
        topic_name=topic_name,
        school_level=school_level,
    )
    return _serialize_path(path)


@router.get("/my")
async def list_my_paths(
    current_user: User = Depends(get_current_student),
    db: AsyncSession = Depends(get_db),
):
    """Liste tous les parcours de l'élève connecté."""
    await db.refresh(current_user, ["student_profile"])
    if not current_user.student_profile:
        return []

    result = await db.execute(
        select(LearningPath)
        .options(selectinload(LearningPath.levels))
        .where(LearningPath.student_id == current_user.student_profile.id)
        .order_by(LearningPath.updated_at.desc())
    )
    paths = result.scalars().all()
    return [_serialize_path(path) for path in paths]


@router.get("/{topic_code}")
async def get_path_status(
    topic_code: str,
    current_user: User = Depends(get_current_student),
    db: AsyncSession = Depends(get_db),
):
    """Retourne le statut du parcours d'un élève sur une notion."""
    await db.refresh(current_user, ["student_profile"])
    if not current_user.student_profile:
        raise HTTPException(status_code=404, detail="Profil élève introuvable.")

    result = await db.execute(
        select(LearningPath)
        .options(selectinload(LearningPath.levels))
        .where(
            LearningPath.student_id == current_user.student_profile.id,
            LearningPath.topic_code == topic_code.casefold(),
        )
        .order_by(LearningPath.updated_at.desc(), LearningPath.created_at.desc())
    )
    path = result.scalars().first()
    if not path:
        raise HTTPException(status_code=404, detail="Parcours non trouvé. Démarrez d'abord un parcours.")

    return _serialize_path(path)


@router.post("/{topic_code}/record-attempt")
async def record_path_attempt(
    topic_code: str,
    body: dict,
    current_user: User = Depends(get_current_student),
    db: AsyncSession = Depends(get_db),
):
    """
    Enregistre une tentative sur le parcours et débloque éventuellement le niveau suivant.
    Body: { success: bool, hint_used: bool }
    """
    await db.refresh(current_user, ["student_profile"])
    if not current_user.student_profile:
        raise HTTPException(status_code=400, detail="Profil élève introuvable.")

    success: bool = bool(body.get("success", False))
    hint_used: bool = bool(body.get("hint_used", False))

    result = await db.execute(
        select(LearningPath)
        .options(selectinload(LearningPath.levels))
        .where(
            LearningPath.student_id == current_user.student_profile.id,
            LearningPath.topic_code == topic_code.casefold(),
        )
        .order_by(LearningPath.updated_at.desc(), LearningPath.created_at.desc())
    )
    path = result.scalars().first()
    if not path:
        raise HTTPException(status_code=404, detail="Parcours non trouvé.")

    # Trouver le LearningLevel courant
    current_level_obj = next((lv for lv in path.levels if lv.level == path.current_level), None)
    if not current_level_obj:
        lvl_result = await db.execute(
            select(LearningLevel).where(
                LearningLevel.path_id == path.id,
                LearningLevel.level == path.current_level,
            )
        )
        current_level_obj = lvl_result.scalar_one_or_none()
    if current_level_obj:
        current_level_obj.attempts = (current_level_obj.attempts or 0) + 1
        if success:
            current_level_obj.successes = (current_level_obj.successes or 0) + 1
            if not hint_used:
                current_level_obj.successes_in_row = (current_level_obj.successes_in_row or 0) + 1
            else:
                current_level_obj.successes_in_row = 0
        else:
            current_level_obj.successes_in_row = 0

    path.record_attempt(success, hint_used)

    level_unlocked = False
    new_level = None

    # Critère de déblocage : 2 réussites à ce niveau (ou compteur consécutif)
    can_advance = (
        path.current_level < 4
        and (
            (current_level_obj and (current_level_obj.successes or 0) >= 2)
            or path.can_unlock_next()
        )
    )

    if can_advance:
        # Marquer niveau courant comme passé
        if current_level_obj:
            current_level_obj.status = LevelStatus.PASSED
            current_level_obj.passed_at = datetime.now(timezone.utc)

        # Déterminer et assigner le niveau supérieur
        new_level = path.current_level + 1
        path.current_level = new_level
        path.consecutive_no_hint_successes = 0
        path.updated_at = datetime.now(timezone.utc)
        level_unlocked = True

        # Débloquer le prochain LearningLevel en DB
        next_lvl_result = await db.execute(
            select(LearningLevel).where(
                LearningLevel.path_id == path.id,
                LearningLevel.level == new_level,
            )
        )
        next_lvl_obj = next_lvl_result.scalar_one_or_none()
        if next_lvl_obj:
            next_lvl_obj.status = LevelStatus.AVAILABLE
            next_lvl_obj.unlocked_at = datetime.now(timezone.utc)

        # Si niveau 4 atteint et réussi plus tard
        if new_level == 4:
            await check_and_award(
                db, current_user.student_profile.id, current_user.id, "level_4_unlocked"
            )

        # Créer une notification
        notif = Notification(
            user_id=current_user.id,
            type=NotificationType.LEVEL_UNLOCKED,
            title=f"🎉 Niveau {new_level} débloqué !",
            body=f"Bravo ! Tu as débloqué le niveau {new_level} ({LEVEL_LABELS.get(new_level, '')}) sur la notion « {path.topic_name} ».",
            icon="🎉",
            related_id=str(path.id),
            related_type="learning_path",
        )
        db.add(notif)

    # Attribution des badges selon l'événement
    try:
        await check_and_award(
            db, current_user.student_profile.id, current_user.id, "exercise_attempted"
        )
        if success:
            await check_and_award(
                db, current_user.student_profile.id, current_user.id, "exercise_success"
            )
            if not hint_used:
                await check_and_award(
                    db, current_user.student_profile.id, current_user.id, "no_hint_success"
                )
            if path.consecutive_no_hint_successes >= 3:
                await check_and_award(
                    db,
                    current_user.student_profile.id,
                    current_user.id,
                    "streak",
                    context={"streak": path.consecutive_no_hint_successes},
                )
        if path.status == PathStatus.COMPLETED:
            await check_and_award(
                db, current_user.student_profile.id, current_user.id, "topic_mastered"
            )
    except Exception as badge_err:
        pass

    await db.commit()

    result = await db.execute(
        select(LearningPath)
        .options(selectinload(LearningPath.levels))
        .where(LearningPath.id == path.id)
    )
    path = result.scalar_one()

    return {
        **_serialize_path(path),
        "level_unlocked": level_unlocked,
        "new_level": new_level,
    }
