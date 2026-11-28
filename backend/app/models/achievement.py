"""Système de badges et récompenses."""
import uuid
from datetime import datetime, timezone
from typing import Optional, List

from sqlalchemy import String, ForeignKey, DateTime, Integer, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class Achievement(Base):
    """Référentiel des badges disponibles."""
    __tablename__ = "achievements"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    icon: Mapped[str] = mapped_column(String(10), default="🏆")  # emoji
    category: Mapped[str] = mapped_column(String(50), default="general")  # "progression", "excellence", "regularite"

    # Condition de déclenchement
    condition_type: Mapped[str] = mapped_column(String(50), nullable=False)  # "first_exercise", "streak", "topic_mastered", etc.
    condition_value: Mapped[int] = mapped_column(Integer, default=1)  # Seuil numérique si applicable

    student_achievements: Mapped[List["StudentAchievement"]] = relationship(
        back_populates="achievement", cascade="all, delete-orphan"
    )


class StudentAchievement(Base):
    """Badge obtenu par un élève."""
    __tablename__ = "student_achievements"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    student_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("student_profiles.id", ondelete="CASCADE"), nullable=False
    )
    achievement_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("achievements.id", ondelete="CASCADE"), nullable=False
    )

    earned_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )

    achievement: Mapped["Achievement"] = relationship(back_populates="student_achievements")

    __table_args__ = (
        UniqueConstraint("student_id", "achievement_id", name="uq_student_achievement"),
    )
