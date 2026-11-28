"""Routes d'authentification — inscription, connexion, profil."""
import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from jose import JWTError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.core.database import get_db
from app.core.security import (
    hash_password,
    verify_password,
    create_access_token,
    create_refresh_token,
    decode_token,
    generate_pseudonym,
)
from app.models.user import User, UserRole, StudentProfile, TeacherProfile, UserLevel
from app.schemas.auth import RegisterRequest, LoginRequest, RefreshRequest, TokenResponse, UserResponse
from app.api.deps import get_current_user

router = APIRouter(prefix="/auth", tags=["Authentification"])


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
async def register(request: RegisterRequest, db: AsyncSession = Depends(get_db)):
    """Inscription d'un nouvel utilisateur (élève ou enseignant)."""

    # Vérifier que l'email n'existe pas déjà
    existing = await db.execute(select(User).where(User.email == request.email))
    if existing.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Un compte avec cet email existe déjà.",
        )

    # Créer l'utilisateur avec pseudonyme (BNF5)
    user = User(
        id=uuid.uuid4(),
        pseudonym=generate_pseudonym(),
        email=request.email,
        hashed_password=hash_password(request.password),
        role=UserRole(request.role),
    )
    db.add(user)
    await db.flush()

    # Créer le profil selon le rôle
    display_name = request.display_name
    if request.role == "student":
        profile = StudentProfile(
            user_id=user.id,
            display_name=display_name,
            level=UserLevel(request.level or "college"),
            grade=request.grade,
        )
        db.add(profile)
    else:
        profile = TeacherProfile(
            user_id=user.id,
            display_name=display_name,
            subject=request.subject or "Mathématiques",
            institution=request.institution,
        )
        db.add(profile)

    await db.commit()
    await db.refresh(user)

    access_token = create_access_token(str(user.id), user.role.value)
    refresh_token = create_refresh_token(str(user.id))

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        user_id=str(user.id),
        role=user.role.value,
        display_name=display_name,
    )


@router.post("/login", response_model=TokenResponse)
async def login(request: LoginRequest, db: AsyncSession = Depends(get_db)):
    """Connexion d'un utilisateur existant."""

    result = await db.execute(select(User).where(User.email == request.email))
    user = result.scalar_one_or_none()

    if not user or not verify_password(request.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Email ou mot de passe incorrect.",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Ce compte est désactivé.",
        )

    # Charger les profils explicitement (SQLAlchemy async ne permet pas le lazy loading)
    await db.refresh(user, ["student_profile", "teacher_profile"])

    # Récupérer le nom d'affichage
    display_name = ""
    if user.role == UserRole.STUDENT and user.student_profile:
        display_name = user.student_profile.display_name
    elif user.role == UserRole.TEACHER and user.teacher_profile:
        display_name = user.teacher_profile.display_name

    access_token = create_access_token(str(user.id), user.role.value)
    refresh_token = create_refresh_token(str(user.id))

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        user_id=str(user.id),
        role=user.role.value,
        display_name=display_name,
    )


@router.get("/me", response_model=UserResponse)
async def get_me(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """Retourne le profil de l'utilisateur connecté."""
    # Charger le profil
    await db.refresh(current_user, ["student_profile", "teacher_profile"])

    display_name = ""
    level = None

    if current_user.role == UserRole.STUDENT and current_user.student_profile:
        display_name = current_user.student_profile.display_name
        level = current_user.student_profile.level.value
    elif current_user.role == UserRole.TEACHER and current_user.teacher_profile:
        display_name = current_user.teacher_profile.display_name

    return UserResponse(
        id=str(current_user.id),
        pseudonym=current_user.pseudonym,
        email=current_user.email,
        role=current_user.role.value,
        display_name=display_name,
        level=level,
        is_demo=current_user.is_demo,
    )


@router.post("/refresh", response_model=TokenResponse)
async def refresh_session(request: RefreshRequest, db: AsyncSession = Depends(get_db)):
    """Renouvelle les tokens à partir d'un refresh_token valide."""
    try:
        payload = decode_token(request.refresh_token)
        if payload.get("type") != "refresh":
            raise ValueError("Type de token invalide")
        user_id = payload.get("sub")
        if not user_id:
            raise ValueError("Token sans sujet")
        user_uuid = uuid.UUID(user_id)
    except (JWTError, ValueError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expirée. Reconnecte-toi.",
        )

    result = await db.execute(select(User).where(User.id == user_uuid))
    user = result.scalar_one_or_none()
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Utilisateur non trouvé ou désactivé.",
        )

    await db.refresh(user, ["student_profile", "teacher_profile"])
    display_name = ""
    if user.role == UserRole.STUDENT and user.student_profile:
        display_name = user.student_profile.display_name
    elif user.role == UserRole.TEACHER and user.teacher_profile:
        display_name = user.teacher_profile.display_name

    return TokenResponse(
        access_token=create_access_token(str(user.id), user.role.value),
        refresh_token=create_refresh_token(str(user.id)),
        user_id=str(user.id),
        role=user.role.value,
        display_name=display_name,
    )
