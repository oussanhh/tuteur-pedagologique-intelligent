"""Authorization helpers for class-scoped course data."""
from __future__ import annotations

import uuid

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.course import Class, ClassMembership
from app.models.user import StudentProfile, TeacherProfile, User, UserRole


async def resolve_class_id(
    db: AsyncSession,
    user: User,
    requested_class_id: str | None,
) -> str | None:
    """Return a class ID the caller may access, or reject a foreign class ID."""
    if requested_class_id:
        try:
            class_uuid = uuid.UUID(requested_class_id)
        except (ValueError, AttributeError):
            raise HTTPException(status_code=400, detail="Identifiant de classe invalide.")

        if user.role == UserRole.STUDENT:
            profile_id = await db.scalar(
                select(StudentProfile.id).where(StudentProfile.user_id == user.id)
            )
            allowed = profile_id and await db.scalar(
                select(ClassMembership.id).where(
                    ClassMembership.student_id == profile_id,
                    ClassMembership.class_id == class_uuid,
                )
            )
        elif user.role == UserRole.TEACHER:
            profile_id = await db.scalar(
                select(TeacherProfile.id).where(TeacherProfile.user_id == user.id)
            )
            allowed = profile_id and await db.scalar(
                select(Class.id).where(
                    Class.id == class_uuid,
                    Class.teacher_id == profile_id,
                )
            )
        else:
            allowed = await db.scalar(select(Class.id).where(Class.id == class_uuid))

        if not allowed:
            raise HTTPException(status_code=403, detail="Accès à cette classe refusé.")
        return str(class_uuid)

    if user.role == UserRole.STUDENT:
        profile_id = await db.scalar(
            select(StudentProfile.id).where(StudentProfile.user_id == user.id)
        )
        if profile_id:
            class_id = await db.scalar(
                select(ClassMembership.class_id)
                .where(ClassMembership.student_id == profile_id)
                .order_by(ClassMembership.joined_at.asc())
                .limit(1)
            )
            return str(class_id) if class_id else None
    return None
