"""Permanent demonstration accounts used by the local learning workspace."""
import uuid

import structlog
from sqlalchemy import select

from app.core.database import AsyncSessionLocal
from app.core.security import generate_pseudonym, hash_password
from app.core.seed_achievements import _seed_achievements
from app.models.course import Class, ClassMembership
from app.models.user import (
    StudentProfile,
    TeacherProfile,
    User,
    UserLevel,
    UserRole,
)

log = structlog.get_logger()

DEMO_ACCOUNTS = [
    {
        "email": "demo_eleve@tuteur.demo",
        "password": "Demo1234!",
        "role": UserRole.STUDENT,
        "display_name": "Élève 1",
        "level": UserLevel.COLLEGE,
        "grade": "3ème",
        "class_name": "Classe 1 — Collège",
        "class_level": "3ème",
    },
    {
        "email": "demo_lycee@tuteur.demo",
        "password": "Demo1234!",
        "role": UserRole.STUDENT,
        "display_name": "Élève 2",
        "level": UserLevel.LYCEE,
        "grade": "Terminale",
        "class_name": "Classe 2 — Lycée",
        "class_level": "Terminale",
    },
    {
        "email": "demo_enseignant@tuteur.demo",
        "password": "Demo1234!",
        "role": UserRole.TEACHER,
        "display_name": "Professeur 2",
        "subject": "Mathématiques",
        "institution": "Établissement pédagogique",
    },
]


async def create_demo_accounts() -> None:
    """Create or refresh the permanent demonstration users and class memberships."""
    async with AsyncSessionLocal() as session:
        users: dict[str, User] = {}
        student_profiles: dict[str, StudentProfile] = {}
        teacher_profile: TeacherProfile | None = None

        for account in DEMO_ACCOUNTS:
            user = await session.scalar(
                select(User).where(User.email == account["email"])
            )
            if user is None:
                user = User(
                    id=uuid.uuid4(),
                    pseudonym=generate_pseudonym(),
                    email=account["email"],
                    hashed_password=hash_password(account["password"]),
                    role=account["role"],
                    is_demo=True,
                )
                session.add(user)
                await session.flush()

            users[account["email"]] = user
            user.is_demo = True

            if account["role"] == UserRole.STUDENT:
                profile = await session.scalar(
                    select(StudentProfile).where(StudentProfile.user_id == user.id)
                )
                if profile is None:
                    profile = StudentProfile(user_id=user.id)
                    session.add(profile)
                profile.display_name = account["display_name"]
                profile.level = account["level"]
                profile.grade = account["grade"]
                student_profiles[account["email"]] = profile
            else:
                teacher_profile = await session.scalar(
                    select(TeacherProfile).where(TeacherProfile.user_id == user.id)
                )
                if teacher_profile is None:
                    teacher_profile = TeacherProfile(user_id=user.id)
                    session.add(teacher_profile)
                teacher_profile.display_name = account["display_name"]
                teacher_profile.subject = account["subject"]
                teacher_profile.institution = account["institution"]

        await session.flush()

        if teacher_profile is not None:
            classes: dict[str, Class] = {}
            teacher_classes = list(
                (
                    await session.scalars(
                        select(Class)
                        .where(Class.teacher_id == teacher_profile.id)
                        .order_by(Class.created_at)
                    )
                ).all()
            )

            for account in DEMO_ACCOUNTS:
                if account["role"] != UserRole.STUDENT:
                    continue

                class_name = account["class_name"]
                class_ = next(
                    (
                        item
                        for item in teacher_classes
                        if item.name == class_name
                        or item.level == account["class_level"]
                    ),
                    None,
                )
                if class_ is None:
                    class_ = Class(
                        teacher_id=teacher_profile.id,
                        name=class_name,
                        level=account["class_level"],
                        subject="Mathématiques",
                        academic_year="2026-2027",
                    )
                    session.add(class_)
                    teacher_classes.append(class_)
                else:
                    class_.name = class_name
                    class_.level = account["class_level"]
                    class_.subject = "Mathématiques"

                classes[account["email"]] = class_

            await session.flush()

            for email, profile in student_profiles.items():
                class_ = classes[email]
                membership = await session.scalar(
                    select(ClassMembership).where(
                        ClassMembership.class_id == class_.id,
                        ClassMembership.student_id == profile.id,
                    )
                )
                if membership is None:
                    session.add(
                        ClassMembership(class_id=class_.id, student_id=profile.id)
                    )

        await session.commit()
        log.info(
            "Permanent demonstration accounts synchronized",
            count=len(users),
            students=len(student_profiles),
        )

        # Seed achievements
        await _seed_achievements()
