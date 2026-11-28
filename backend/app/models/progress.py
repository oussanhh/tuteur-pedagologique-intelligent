"""Suivi de progression — BF7."""
import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import String, ForeignKey, DateTime, Integer, Float, JSON, Boolean
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class LearningTopic(Base):
    """Référentiel des notions pédagogiques."""
    __tablename__ = "learning_topics"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    subject: Mapped[str] = mapped_column(String(100), nullable=False)
    level: Mapped[str] = mapped_column(String(50), nullable=False)
    prerequisites: Mapped[list] = mapped_column(JSON, default=list)  # codes des prérequis


class StudentProgress(Base):
    """Progression d'un élève sur une notion — règles BF7."""
    __tablename__ = "student_progress"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    student_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("student_profiles.id", ondelete="CASCADE")
    )
    topic_code: Mapped[str] = mapped_column(String(100), nullable=False)
    topic_name: Mapped[str] = mapped_column(String(200), nullable=False)
    subject: Mapped[str] = mapped_column(String(100), default="mathematiques")
    current_level: Mapped[int] = mapped_column(Integer, default=1)  # Niveau de difficulté 1-4

    # Compteurs — règles BF7
    consecutive_successes: Mapped[int] = mapped_column(Integer, default=0)
    # RÈGLE 1 : 3 réussites consécutives sans aide → passage niveau suivant
    total_exercises: Mapped[int] = mapped_column(Integer, default=0)
    total_successes: Mapped[int] = mapped_column(Integer, default=0)
    total_errors: Mapped[int] = mapped_column(Integer, default=0)
    # RÈGLE 2 : 2 erreurs du même type → nouvelle explication + exercice ciblé
    recent_errors: Mapped[list] = mapped_column(JSON, default=list)  # Derniers types d'erreur

    is_acquired: Mapped[bool] = mapped_column(Boolean, default=False)
    last_activity_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    student: Mapped["StudentProfile"] = relationship(back_populates="progresses")  # noqa: F821

    def record_success_no_help(self):
        """RÈGLE 1 : 3 réussites consécutives sans aide → niveau supérieur."""
        self.consecutive_successes = (self.consecutive_successes or 0) + 1
        self.total_successes = (self.total_successes or 0) + 1
        self.total_exercises = (self.total_exercises or 0) + 1
        self.current_level = self.current_level or 1
        self.last_activity_at = datetime.now(timezone.utc)
        if self.consecutive_successes >= 3 and self.current_level < 4:
            self.current_level += 1
            self.consecutive_successes = 0

    def record_error(self, error_type: str):
        """RÈGLE 2 : 2 erreurs du même type → nouvelle explication."""
        self.consecutive_successes = 0
        self.total_errors = (self.total_errors or 0) + 1
        self.total_exercises = (self.total_exercises or 0) + 1
        self.last_activity_at = datetime.now(timezone.utc)
        # Conserver les 10 dernières erreurs
        self.recent_errors = ((self.recent_errors or []) + [error_type])[-10:]

    def needs_reteaching(self) -> Optional[str]:
        """
        RÈGLE 2 : retourne le type d'erreur si 2 erreurs consécutives du même type.
        Retourne None sinon.
        """
        errors = self.recent_errors or []
        if len(errors) >= 2:
            last_two = errors[-2:]
            if last_two[0] == last_two[1]:
                return last_two[0]
        return None


class AssistanceLevel(Base):
    """Historique des paliers d'aide utilisés par un élève sur un exercice."""
    __tablename__ = "assistance_levels"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    assignment_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("exercise_assignments.id", ondelete="CASCADE")
    )
    palier: Mapped[int] = mapped_column(Integer, nullable=False)
    triggered_by: Mapped[str] = mapped_column(String(50))  # "first_request", "persistent_block", etc.
    requested_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
