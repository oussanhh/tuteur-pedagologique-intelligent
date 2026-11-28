"""Modèles exercices, réponses et corrections."""
import uuid
from datetime import datetime, timezone
from enum import Enum as PyEnum
from typing import Optional, List

from sqlalchemy import String, ForeignKey, DateTime, Text, Integer, Float, JSON, Boolean, Enum
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class DifficultyLevel(int, PyEnum):
    DIRECT = 1          # Application directe
    MULTI_STEP = 2      # Plusieurs étapes
    SYNTHESIS = 3       # Synthèse de plusieurs règles
    CONCRETE = 4        # Problème concret


class ErrorType(str, PyEnum):
    CALCULATION = "calcul"
    METHOD = "methode"
    UNDERSTANDING = "comprehension"
    INATTENTION = "inattention"


class AssistancePalier(int, PyEnum):
    INDICE = 1
    PISTE = 2
    ETAPE = 3
    CORRIGE = 4


class Exercise(Base):
    __tablename__ = "exercises"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    topic: Mapped[str] = mapped_column(String(100), nullable=False)
    level: Mapped[str] = mapped_column(String(50), nullable=False)
    difficulty: Mapped[int] = mapped_column(Integer, nullable=False)

    statement: Mapped[str] = mapped_column(Text, nullable=False)        # Énoncé
    solution_steps: Mapped[list] = mapped_column(JSON, nullable=False)  # Étapes de résolution
    solution: Mapped[str] = mapped_column(String(500), nullable=False)  # Réponse finale
    probable_errors: Mapped[list] = mapped_column(JSON, default=list)   # Erreurs probables
    sympy_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    is_valid: Mapped[bool] = mapped_column(Boolean, default=False)
    # Fingerprint of topic, level and RAG context used for the reserve.
    pool_scope: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)

    # Source RAG (optionnel)
    course_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("courses.id", ondelete="SET NULL"), nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )

    assignments: Mapped[List["ExerciseAssignment"]] = relationship(
        back_populates="exercise", cascade="all, delete-orphan"
    )


class ExerciseAssignment(Base):
    """Attribution d'un exercice à un élève."""
    __tablename__ = "exercise_assignments"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    exercise_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("exercises.id", ondelete="CASCADE")
    )
    student_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("student_profiles.id", ondelete="CASCADE")
    )
    conversation_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("conversations.id", ondelete="SET NULL"), nullable=True
    )

    current_palier: Mapped[int] = mapped_column(Integer, default=1)
    attempt_count: Mapped[int] = mapped_column(Integer, default=0)
    is_completed: Mapped[bool] = mapped_column(Boolean, default=False)
    is_success: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)

    assigned_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    exercise: Mapped["Exercise"] = relationship(back_populates="assignments")
    answers: Mapped[List["StudentAnswer"]] = relationship(
        back_populates="assignment", cascade="all, delete-orphan"
    )


class StudentAnswer(Base):
    __tablename__ = "student_answers"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    assignment_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("exercise_assignments.id", ondelete="CASCADE")
    )
    # Réponse brute, traitée comme donnée non fiable (BNF6)
    raw_answer: Mapped[str] = mapped_column(Text, nullable=False)
    # Étapes formalisées par T6
    formal_steps: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)

    is_correct: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    palier_at_submission: Mapped[int] = mapped_column(Integer, default=1)

    submitted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )

    assignment: Mapped["ExerciseAssignment"] = relationship(back_populates="answers")
    correction: Mapped[Optional["Correction"]] = relationship(
        back_populates="answer", uselist=False, cascade="all, delete-orphan"
    )


class Correction(Base):
    __tablename__ = "corrections"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    answer_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("student_answers.id", ondelete="CASCADE"), unique=True
    )

    # Diagnostic T7
    first_wrong_step: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    error_type: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)

    # Commentaire T8 (3 questions Hattie-Timperley)
    feedback_goal: Mapped[Optional[str]] = mapped_column(Text)      # Quel est le but ?
    feedback_current: Mapped[Optional[str]] = mapped_column(Text)   # Où en est l'apprenant ?
    feedback_next: Mapped[Optional[str]] = mapped_column(Text)      # Que faire ensuite ?
    feedback_full: Mapped[Optional[str]] = mapped_column(Text)      # Commentaire complet

    palier: Mapped[int] = mapped_column(Integer, default=1)
    output_filtered: Mapped[bool] = mapped_column(Boolean, default=False)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )

    answer: Mapped["StudentAnswer"] = relationship(back_populates="correction")


class ErrorCategory(Base):
    """Référentiel des catégories d'erreurs."""
    __tablename__ = "error_categories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(30), unique=True, nullable=False)
    label: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    subject: Mapped[str] = mapped_column(String(50), default="mathematiques")
