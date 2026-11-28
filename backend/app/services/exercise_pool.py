"""Reserve of already generated and SymPy-validated exercises."""
from __future__ import annotations

import asyncio
import hashlib
import json
import threading

import structlog
from sqlalchemy import func, select, or_, case
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.models.exercise import Exercise, ExerciseAssignment

log = structlog.get_logger()
_refill_lock = threading.Lock()
_refilling_scopes: set[str] = set()


def exercise_pool_scope(
    topic: str,
    level: str,
    context: str = "",
    class_id: str | None = None,
    difficulty: int = 1,
) -> str:
    """Keep course-grounded exercises isolated by class and exact retrieved context."""
    normalized_context = " ".join(context.split())
    payload = {
        "v": 1,
        "topic": topic.strip().casefold(),
        "level": level.strip().casefold(),
        "difficulty": max(1, min(4, difficulty)),
        "context": normalized_context,
        "class_id": class_id if normalized_context else None,
    }
    return hashlib.sha256(
        json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")
    ).hexdigest()


async def take_exercise(
    db: AsyncSession,
    *,
    topic: str,
    level: str,
    difficulty: int,
    pool_scope: str,
    student_id,
) -> Exercise | None:
    """Return a verified matching exercise the student has not already received."""
    already_assigned = (
        select(ExerciseAssignment.id)
        .where(
            ExerciseAssignment.exercise_id == Exercise.id,
            ExerciseAssignment.student_id == student_id,
        )
        .exists()
    )
    result = await db.execute(
        select(Exercise)
        .where(
            Exercise.topic == topic,
            Exercise.difficulty == difficulty,
            or_(
                Exercise.pool_scope == pool_scope,
                Exercise.course_id.is_not(None),
                Exercise.pool_scope.is_(None),
            ),
            Exercise.is_valid.is_(True),
            Exercise.sympy_verified.is_(True),
            ~already_assigned,
        )
        .order_by(
            case((Exercise.course_id.is_not(None), 0), (Exercise.pool_scope == pool_scope, 1), else_=2),
            Exercise.created_at.asc(),
        )
        .limit(1)
        .with_for_update(skip_locked=True)
    )
    return result.scalar_one_or_none()


def schedule_pool_refill(
    *,
    topic: str,
    level: str,
    difficulty: int,
    context: str,
    pool_scope: str,
    student_id,
) -> None:
    """Refill in the background; no call is made when the pool is already warm."""
    target = max(0, min(settings.exercise_pool_target, 10))
    if target == 0 or not settings.has_llm:
        return
    with _refill_lock:
        if pool_scope in _refilling_scopes:
            return
        _refilling_scopes.add(pool_scope)
    asyncio.create_task(_refill_pool(
        topic=topic,
        level=level,
        difficulty=difficulty,
        context=context,
        pool_scope=pool_scope,
        target=target,
        student_id=student_id,
    ))


async def _refill_pool(
    *,
    topic: str,
    level: str,
    difficulty: int,
    context: str,
    pool_scope: str,
    target: int,
    student_id,
) -> None:
    try:
        from app.services.nlp.t5_exercise import generate_exercise

        async with AsyncSessionLocal() as db:
            available = select(func.count(Exercise.id)).where(
                    Exercise.topic == topic,
                    Exercise.level == level,
                    Exercise.difficulty == difficulty,
                    Exercise.pool_scope == pool_scope,
                    Exercise.is_valid.is_(True),
                    Exercise.sympy_verified.is_(True),
                )
            if student_id is not None:
                already_assigned = select(ExerciseAssignment.id).where(
                    ExerciseAssignment.exercise_id == Exercise.id,
                    ExerciseAssignment.student_id == student_id,
                ).exists()
                available = available.where(~already_assigned)
            count = await db.scalar(available) or 0

            while count < target:
                exercise = await generate_exercise(
                    topic=topic,
                    level=level,
                    difficulty=difficulty,
                    context=context,
                )
                if exercise is None:
                    break
                db.add(Exercise(
                    topic=topic,
                    level=level,
                    difficulty=exercise.niveau,
                    statement=exercise.enonce,
                    solution_steps=exercise.etapes,
                    solution=exercise.reponse,
                    probable_errors=exercise.erreurs_probables,
                    sympy_verified=True,
                    is_valid=True,
                    pool_scope=pool_scope,
                ))
                await db.commit()
                count += 1
                log.info("Exercise pool refilled", topic=topic, level=level, count=count)
    except Exception as exc:
        log.warning("Exercise pool refill failed", topic=topic, error=str(exc))
    finally:
        with _refill_lock:
            _refilling_scopes.discard(pool_scope)
