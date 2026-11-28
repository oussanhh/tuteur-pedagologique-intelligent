"""Routes du chat — conversation avec le tuteur."""
import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.core.database import get_db
from app.models.user import User, UserRole, UserLevel
from app.models.conversation import Conversation, Message
from app.api.deps import get_current_user
from app.api.class_access import resolve_class_id
from app.services.pedagogy.orchestrator import process_message_stream
from app.core.config import settings
from app.services.nlp.t9_anonymize import anonymize_text

router = APIRouter(prefix="/chat", tags=["Chat"])


class ChatRequest(BaseModel):
    message: str
    conversation_id: Optional[str] = None
    class_id: Optional[str] = None


class ConversationResponse(BaseModel):
    id: str
    topic: Optional[str]
    created_at: str
    message_count: int

    model_config = {"from_attributes": True}


@router.post("/message")
async def send_message(
    request: ChatRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Envoie un message au tuteur et reçoit une réponse en streaming (SSE).
    Passe par l'orchestrateur complet : T9 → T10 → T1 → T2 → module pédagogique.
    """
    if len(request.message.strip()) == 0:
        raise HTTPException(status_code=400, detail="Le message ne peut pas être vide.")

    class_id = await resolve_class_id(db, current_user, request.class_id)
    if not settings.has_llm:
        raise HTTPException(
            status_code=503,
            detail=(
                "Aucun fournisseur IA n'est configuré. Ajoute GEMINI_API_KEY ou une autre clé "
                "fournisseur dans .env, puis redémarre le backend."
            ),
        )

    if len(request.message) > 5000:
        raise HTTPException(status_code=400, detail="Message trop long (max 5000 caractères).")

    # Récupérer ou créer la conversation
    conversation = await _get_or_create_conversation(
        db=db,
        user_id=str(current_user.id),
        conversation_id=request.conversation_id,
    )

    # Profil pedagogique pour la generation.
    user_level = "college"
    await db.refresh(current_user, ["student_profile", "teacher_profile"])
    if current_user.role == UserRole.STUDENT and current_user.student_profile:
        user_level = current_user.student_profile.level.value


    # Enregistrer le message de l'utilisateur
    stored_message, _ = anonymize_text(request.message)
    user_message = Message(
        conversation_id=conversation.id,
        role="user",
        content=stored_message,
        anonymized=True,
    )
    db.add(user_message)
    await db.commit()

    async def stream_response():
        """Génère la réponse en streaming SSE."""
        full_response = []
        try:
            async for chunk in process_message_stream(
                message=request.message,
                user_pseudonym=current_user.pseudonym,
                user_level=user_level,
                class_id=class_id,
                conversation_id=str(conversation.id),
                db=db,
            ):
                full_response.append(chunk)
                # Format SSE
                yield f"data: {chunk}\n\n"

        except Exception as exc:
            yield f"data: Une erreur est survenue : {str(exc)[:100]}\n\n"

        finally:
            # Enregistrer la réponse complète
            if full_response:
                try:
                    assistant_message = Message(
                        conversation_id=conversation.id,
                        role="assistant",
                        content="".join(full_response),
                        anonymized=True,
                    )
                    db.add(assistant_message)
                    await db.commit()
                except Exception:
                    pass

            yield "data: [DONE]\n\n"

    return StreamingResponse(
        stream_response(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
        },
    )


@router.get("/conversations", response_model=list[ConversationResponse])
async def list_conversations(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Liste les conversations de l'utilisateur."""
    from sqlalchemy import func
    result = await db.execute(
        select(Conversation, func.count(Message.id).label("msg_count"))
        .outerjoin(Message)
        .where(Conversation.user_id == current_user.id)
        .group_by(Conversation.id)
        .order_by(Conversation.updated_at.desc())
        .limit(50)
    )
    rows = result.all()
    return [
        ConversationResponse(
            id=str(row.Conversation.id),
            topic=row.Conversation.topic,
            created_at=row.Conversation.created_at.isoformat(),
            message_count=row.msg_count or 0,
        )
        for row in rows
    ]


@router.get("/conversations/{conversation_id}/messages")
async def get_conversation_messages(
    conversation_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Retourne les messages d'une conversation."""
    result = await db.execute(
        select(Conversation).where(
            Conversation.id == uuid.UUID(conversation_id),
            Conversation.user_id == current_user.id,
        )
    )
    conversation = result.scalar_one_or_none()
    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation non trouvée.")

    result = await db.execute(
        select(Message)
        .where(Message.conversation_id == conversation.id)
        .order_by(Message.created_at.asc())
    )
    messages = result.scalars().all()

    return [
        {
            "id": str(m.id),
            "role": m.role,
            "content": m.content,
            "intent": m.intent,
            "topic": m.topic,
            "created_at": m.created_at.isoformat(),
        }
        for m in messages
    ]


async def _get_or_create_conversation(
    db: AsyncSession,
    user_id: str,
    conversation_id: Optional[str],
) -> Conversation:
    """Récupère ou crée une conversation."""
    if conversation_id:
        result = await db.execute(
            select(Conversation).where(
                Conversation.id == uuid.UUID(conversation_id),
                Conversation.user_id == uuid.UUID(user_id),
            )
        )
        conv = result.scalar_one_or_none()
        if conv:
            return conv

    # Créer une nouvelle conversation
    conv = Conversation(user_id=uuid.UUID(user_id))
    db.add(conv)
    await db.flush()
    return conv
