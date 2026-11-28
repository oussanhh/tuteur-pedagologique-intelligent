"""Routes pour la gestion des cours — importation, indexation, consultation."""
import os
import shutil
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.core.config import settings
from app.core.database import get_db
from app.models.user import User
from app.models.course import Course, CourseDocument, Class
from app.api.deps import get_current_teacher, get_current_user
from app.api.class_access import resolve_class_id

router = APIRouter(prefix="/courses", tags=["Cours"])

ALLOWED_TYPES = {"application/pdf", "application/vnd.openxmlformats-officedocument.wordprocessingml.document"}
ALLOWED_EXTENSIONS = {".pdf", ".docx"}


@router.post("/upload")
async def upload_course_document(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    class_id: str = Form(...),
    topic: str = Form(...),
    title: str = Form(...),
    level: str = Form("college"),
    current_user: User = Depends(get_current_teacher),
    db: AsyncSession = Depends(get_db),
):
    """
    Importe un document PDF ou Word dans le système RAG.
    Déclenche l'ingestion en arrière-plan.
    """
    # Validation du fichier
    suffix = Path(file.filename).suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Format non supporté. Formats acceptés : PDF, DOCX.",
        )

    file_size = 0
    upload_dir = Path(settings.upload_dir) / class_id
    upload_dir.mkdir(parents=True, exist_ok=True)

    # Vérifier que la classe appartient à l'enseignant
    await db.refresh(current_user, ["teacher_profile"])
    class_result = await db.execute(
        select(Class).where(
            Class.id == uuid.UUID(class_id),
            Class.teacher_id == current_user.teacher_profile.id,
        )
    )
    class_ = class_result.scalar_one_or_none()
    if not class_:
        raise HTTPException(status_code=403, detail="Classe non trouvée ou accès non autorisé.")

    # Trouver ou créer le cours
    course_result = await db.execute(
        select(Course).where(Course.class_id == uuid.UUID(class_id), Course.topic == topic)
    )
    course = course_result.scalar_one_or_none()
    if not course:
        course = Course(
            class_id=uuid.UUID(class_id),
            title=title,
            topic=topic,
            level=level,
        )
        db.add(course)
        await db.flush()

    # Sauvegarder le fichier
    doc_id = uuid.uuid4()
    file_path = upload_dir / f"{doc_id}{suffix}"

    content = await file.read()
    file_size = len(content)

    if file_size > settings.upload_max_size_mb * 1024 * 1024:
        raise HTTPException(status_code=413, detail=f"Fichier trop grand (max {settings.upload_max_size_mb} Mo).")

    with open(file_path, "wb") as f:
        f.write(content)

    # Créer l'entrée en BDD
    document = CourseDocument(
        id=doc_id,
        course_id=course.id,
        filename=file.filename,
        file_type=suffix.lstrip("."),
        file_path=str(file_path),
        file_size_bytes=file_size,
        status="pending",
    )
    db.add(document)
    await db.commit()
    await db.refresh(document)

    # Lancer l'ingestion en arrière-plan
    from app.services.rag.ingestion import ingest_document
    background_tasks.add_task(
        ingest_document,
        document_id=str(document.id),
        file_path=str(file_path),
        file_type=suffix.lstrip("."),
        class_id=class_id,
        topic=topic,
        level=level,
    )

    return {
        "document_id": str(document.id),
        "filename": file.filename,
        "status": "pending",
        "message": "Document reçu. L'indexation démarre en arrière-plan.",
    }


@router.get("/class/{class_id}")
async def get_class_courses(
    class_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Liste les cours d'une classe."""
    authorized_class_id = await resolve_class_id(db, current_user, class_id)
    if not authorized_class_id:
        raise HTTPException(status_code=404, detail="Classe non trouvée.")
    result = await db.execute(
        select(Course, Class)
        .join(Class)
        .where(Course.class_id == uuid.UUID(authorized_class_id))
    )
    rows = result.all()

    return [
        {
            "id": str(row.Course.id),
            "title": row.Course.title,
            "topic": row.Course.topic,
            "level": row.Course.level,
            "is_indexed": row.Course.is_indexed,
            "created_at": row.Course.created_at.isoformat(),
        }
        for row in rows
    ]


@router.get("/document/{document_id}/status")
async def get_document_status(
    document_id: str,
    current_user: User = Depends(get_current_teacher),
    db: AsyncSession = Depends(get_db),
):
    """Vérifie le statut d'indexation d'un document."""
    await db.refresh(current_user, ["teacher_profile"])
    if not current_user.teacher_profile:
        raise HTTPException(status_code=403, detail="Accès réservé aux enseignants.")
    result = await db.execute(
        select(CourseDocument)
        .join(Course, CourseDocument.course_id == Course.id)
        .join(Class, Course.class_id == Class.id)
        .where(
            CourseDocument.id == uuid.UUID(document_id),
            Class.teacher_id == current_user.teacher_profile.id,
        )
    )
    doc = result.scalar_one_or_none()
    if not doc:
        raise HTTPException(status_code=404, detail="Document non trouvé.")

    return {
        "document_id": document_id,
        "filename": doc.filename,
        "status": doc.status,
        "chunk_count": doc.chunk_count,
    }
