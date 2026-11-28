"""Système de notifications in-app."""
import uuid
from datetime import datetime, timezone
from enum import Enum as PyEnum
from typing import Optional

from sqlalchemy import String, ForeignKey, DateTime, Boolean, Text, Enum
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class NotificationType(str, PyEnum):
    NEW_ASSIGNMENT = "new_assignment"
    DEADLINE = "deadline"
    RESULT_AVAILABLE = "result_available"
    LEVEL_UNLOCKED = "level_unlocked"
    BADGE_EARNED = "badge_earned"
    RECOMMENDATION = "recommendation"
    TEACHER_ALERT = "teacher_alert"
    NEW_COURSE = "new_course"
    GENERAL = "general"


class Notification(Base):
    """Notification in-app pour un utilisateur."""
    __tablename__ = "notifications"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )

    type: Mapped[str] = mapped_column(
        Enum(NotificationType, name="notificationtype"), nullable=False
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    icon: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)  # emoji ou nom d'icône

    is_read: Mapped[bool] = mapped_column(Boolean, default=False)

    # Référence optionnelle vers l'entité concernée
    related_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    related_type: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)  # "assignment", "level", "badge"

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
