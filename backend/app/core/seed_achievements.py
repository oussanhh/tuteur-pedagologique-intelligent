"""Seed des badges de démonstration."""
from app.core.database import AsyncSessionLocal
from app.models.achievement import Achievement
from sqlalchemy import select
import structlog

log = structlog.get_logger()

DEMO_ACHIEVEMENTS = [
    {"code": "first_exercise", "name": "Premier pas", "description": "Tu as tenté ton premier exercice ! Le voyage commence ici.", "icon": "🌱", "category": "progression", "condition_type": "first_exercise", "condition_value": 1},
    {"code": "first_success", "name": "Première victoire", "description": "Tu as réussi ton premier exercice. Continue sur cette lancée !", "icon": "⭐", "category": "excellence", "condition_type": "first_success", "condition_value": 1},
    {"code": "no_hint_success", "name": "Autonome", "description": "Tu as réussi un exercice sans aucun indice. Bravo pour ton autonomie !", "icon": "💪", "category": "excellence", "condition_type": "no_hint_success", "condition_value": 1},
    {"code": "topic_mastered", "name": "Maîtrise", "description": "Tu as maîtrisé une notion complète. Excellent travail !", "icon": "🏆", "category": "progression", "condition_type": "topic_mastered", "condition_value": 1},
    {"code": "level_4_unlocked", "name": "Expert", "description": "Tu as débloqué le niveau 4 (Problèmes concrets). Tu es un expert !", "icon": "🔥", "category": "progression", "condition_type": "level_4_unlocked", "condition_value": 1},
    {"code": "streak_3", "name": "En série", "description": "Tu as réussi 3 exercices d'affilée. Ta régularité est impressionnante !", "icon": "⚡", "category": "regularite", "condition_type": "streak", "condition_value": 3},
    {"code": "streak_5", "name": "Inarrêtable", "description": "5 réussites consécutives ! Tu es dans une excellente dynamique.", "icon": "🚀", "category": "regularite", "condition_type": "streak", "condition_value": 5},
]


async def _seed_achievements():
    async with AsyncSessionLocal() as session:
        for data in DEMO_ACHIEVEMENTS:
            existing = await session.scalar(
                select(Achievement).where(Achievement.code == data["code"])
            )
            if not existing:
                session.add(Achievement(**data))
        await session.commit()
        log.info("Achievements seeded")
