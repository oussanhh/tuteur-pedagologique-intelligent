"""Parcours d'apprentissage adaptatif par notion."""
import uuid
from datetime import datetime, timezone
from enum import Enum as PyEnum
from typing import Optional, List

from sqlalchemy import String, ForeignKey, DateTime, Integer, Boolean, JSON, Enum
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class PathStatus(str, PyEnum):
    ACTIVE = "active"
    COMPLETED = "completed"
    ABANDONED = "abandoned"


class LevelStatus(str, PyEnum):
    LOCKED = "locked"
    AVAILABLE = "available"
    PASSED = "passed"


class LearningPath(Base):
    """Parcours d'apprentissage d'un élève sur une notion."""
    __tablename__ = "learning_paths"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    student_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("student_profiles.id", ondelete="CASCADE"), nullable=False
    )
    topic_code: Mapped[str] = mapped_column(String(100), nullable=False)
    topic_name: Mapped[str] = mapped_column(String(200), nullable=False)
    school_level: Mapped[str] = mapped_column(String(50), default="college")

    current_level: Mapped[int] = mapped_column(Integer, default=1)  # 1-4
    status: Mapped[str] = mapped_column(
        Enum(PathStatus, name="pathstatus"), default=PathStatus.ACTIVE
    )

    # Suivi de réussites consécutives sans aide pour le niveau courant
    consecutive_no_hint_successes: Mapped[int] = mapped_column(Integer, default=0)
    mastery_threshold: Mapped[int] = mapped_column(Integer, default=2)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    levels: Mapped[List["LearningLevel"]] = relationship(
        back_populates="path", cascade="all, delete-orphan", order_by="LearningLevel.level"
    )

    def can_unlock_next(self) -> bool:
        return self.consecutive_no_hint_successes >= self.mastery_threshold and self.current_level < 4

    def unlock_next_level(self) -> Optional[int]:
        """Débloque le niveau suivant si les critères sont remplis. Retourne le nouveau niveau."""
        if not self.can_unlock_next():
            return None
        self.current_level += 1
        self.consecutive_no_hint_successes = 0
        self.updated_at = datetime.now(timezone.utc)
        # Met à jour le LearningLevel correspondant
        for lv in self.levels:
            if lv.level == self.current_level:
                lv.status = LevelStatus.AVAILABLE
        if self.current_level == 4:
            # Niveau max débloqué
            pass
        return self.current_level

    def record_attempt(self, success: bool, hint_used: bool):
        """Enregistre une tentative et met à jour le compteur."""
        self.updated_at = datetime.now(timezone.utc)
        if success and not hint_used:
            self.consecutive_no_hint_successes = (self.consecutive_no_hint_successes or 0) + 1
        else:
            self.consecutive_no_hint_successes = 0


class LearningLevel(Base):
    """Représente un niveau (1-4) dans un parcours d'apprentissage."""
    __tablename__ = "learning_levels"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    path_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("learning_paths.id", ondelete="CASCADE"), nullable=False
    )
    level: Mapped[int] = mapped_column(Integer, nullable=False)  # 1-4

    status: Mapped[str] = mapped_column(
        Enum(LevelStatus, name="levelstatus"), default=LevelStatus.LOCKED
    )

    attempts: Mapped[int] = mapped_column(Integer, default=0)
    successes: Mapped[int] = mapped_column(Integer, default=0)
    successes_in_row: Mapped[int] = mapped_column(Integer, default=0)

    unlocked_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    passed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    path: Mapped["LearningPath"] = relationship(back_populates="levels")
