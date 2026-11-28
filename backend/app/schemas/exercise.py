"""Schémas pour les exercices."""
from typing import Optional
from pydantic import BaseModel, Field


class GenerateExerciseRequest(BaseModel):
    topic: str = Field(min_length=1, max_length=200)
    difficulty: int = Field(default=1, ge=1, le=4)
    level: Optional[str] = None
    class_id: Optional[str] = None


class SubmitAnswerRequest(BaseModel):
    assignment_id: str
    answer: str


class ExerciseResponse(BaseModel):
    id: str
    assignment_id: str
    topic: str
    difficulty: int
    statement: str
    current_palier: int = 1
    attempt_count: int = 0

    model_config = {"from_attributes": True}


class CorrectionResponse(BaseModel):
    is_correct: bool
    error_type: Optional[str] = None
    feedback: str
    palier: int
    next_palier: int
    attempts_remaining: int
