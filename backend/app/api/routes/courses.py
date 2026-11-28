"""Routes pour la gestion des cours — importation, indexation, consultation."""
import os
import shutil
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, BackgroundTasks
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.core.database import get_db
from app.models.user import User, UserRole, StudentProfile, TeacherProfile
from app.models.course import Course, CourseDocument, Class, ClassMembership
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


@router.get("/my")
async def list_my_courses(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Liste tous les cours accessibles par l'utilisateur connecté (élève ou enseignant)."""
    class_ids = []
    class_map = {}

    if current_user.role == UserRole.TEACHER:
        await db.refresh(current_user, ["teacher_profile"])
        if current_user.teacher_profile:
            classes_result = await db.execute(
                select(Class).where(Class.teacher_id == current_user.teacher_profile.id)
            )
            classes = classes_result.scalars().all()
            class_ids = [c.id for c in classes]
            class_map = {c.id: c for c in classes}
    elif current_user.role == UserRole.STUDENT:
        await db.refresh(current_user, ["student_profile"])
        if current_user.student_profile:
            memberships = (await db.execute(
                select(ClassMembership).where(ClassMembership.student_id == current_user.student_profile.id)
            )).scalars().all()
            class_ids = [m.class_id for m in memberships]
            if class_ids:
                classes = (await db.execute(
                    select(Class).where(Class.id.in_(class_ids))
                )).scalars().all()
                class_map = {c.id: c for c in classes}

    query = select(Course).options(selectinload(Course.documents))
    if class_ids:
        query = query.where(Course.class_id.in_(class_ids))
    elif current_user.role == UserRole.STUDENT and current_user.student_profile and current_user.student_profile.level:
        query = query.where(Course.level == current_user.student_profile.level.value)

    result = await db.execute(query.order_by(Course.created_at.desc()))
    courses = result.scalars().all()

    # Si l'élève n'a pas encore de cours spécifiques, proposer tous les cours disponibles en fallback
    if not courses and current_user.role == UserRole.STUDENT:
        fallback_result = await db.execute(
            select(Course).options(selectinload(Course.documents)).order_by(Course.created_at.desc()).limit(20)
        )
        courses = fallback_result.scalars().all()
        if courses:
            f_class_ids = list({c.class_id for c in courses})
            f_classes = (await db.execute(
                select(Class).where(Class.id.in_(f_class_ids))
            )).scalars().all()
            for fc in f_classes:
                class_map[fc.id] = fc

    out = []
    for c in courses:
        cls_info = class_map.get(c.class_id)
        docs = [
            {
                "id": str(d.id),
                "filename": d.filename,
                "file_type": d.file_type,
                "file_size_bytes": d.file_size_bytes,
                "chunk_count": d.chunk_count,
                "status": d.status,
                "created_at": d.created_at.isoformat() if d.created_at else None,
            }
            for d in (c.documents or [])
        ]
        out.append({
            "id": str(c.id),
            "class_id": str(c.class_id),
            "class_name": cls_info.name if cls_info else "Cours général",
            "title": c.title,
            "topic": c.topic,
            "level": c.level,
            "description": c.description,
            "is_indexed": c.is_indexed,
            "created_at": c.created_at.isoformat() if c.created_at else None,
            "documents": docs,
        })
    return out


@router.get("/documents/{document_id}/download")
async def download_course_document(
    document_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Permet de télécharger ou visualiser un document de cours."""
    try:
        doc_uuid = uuid.UUID(document_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="ID document invalide.")

    doc = (await db.execute(
        select(CourseDocument).where(CourseDocument.id == doc_uuid)
    )).scalar_one_or_none()

    if not doc or not os.path.exists(doc.file_path):
        raise HTTPException(status_code=404, detail="Fichier non trouvé sur le serveur.")

    media_type = "application/pdf" if doc.file_type == "pdf" else "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    return FileResponse(
        path=doc.file_path,
        filename=doc.filename,
        media_type=media_type,
    )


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
