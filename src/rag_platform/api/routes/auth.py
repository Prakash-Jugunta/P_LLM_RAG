"""Authentication endpoints: register (with tenant creation), login, and profile."""

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from rag_platform.api.deps import AppContainer, get_container, get_current_user, get_db
from rag_platform.api.schemas import LoginRequest, RegisterRequest, TokenResponse, UserResponse
from rag_platform.auth.security import create_access_token, hash_password, verify_password
from rag_platform.core.exceptions import AuthenticationError, ConflictError
from rag_platform.db.models import Tenant, User

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=TokenResponse, status_code=201)
def register(
    body: RegisterRequest,
    container: AppContainer = Depends(get_container),
    db: Session = Depends(get_db),
) -> TokenResponse:
    """Register a user and attach them to an existing or newly created tenant."""
    email = body.email.strip().lower()
    if db.scalar(select(User).where(User.email == email)) is not None:
        raise ConflictError("An account with this email already exists.")

    tenant = db.scalar(select(Tenant).where(Tenant.name == body.tenant_name.strip()))
    if tenant is None:
        tenant = Tenant(name=body.tenant_name.strip())
        db.add(tenant)
        db.flush()

    user = User(
        tenant_id=tenant.id,
        email=email,
        password_hash=hash_password(body.password),
        role=body.role,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    token = create_access_token(
        user_id=user.id,
        tenant_id=user.tenant_id,
        role=user.role,
        secret_key=container.settings.jwt_secret_key,
        algorithm=container.settings.jwt_algorithm,
        expires_minutes=container.settings.jwt_expire_minutes,
    )
    return TokenResponse(
        access_token=token,
        user_id=user.id,
        tenant_id=user.tenant_id,
        role=user.role,
    )


@router.post("/login", response_model=TokenResponse)
def login(
    body: LoginRequest,
    container: AppContainer = Depends(get_container),
    db: Session = Depends(get_db),
) -> TokenResponse:
    """Authenticate with email and password and issue a Bearer JWT."""
    email = body.email.strip().lower()
    user = db.scalar(select(User).where(User.email == email))
    if user is None or not verify_password(body.password, user.password_hash):
        raise AuthenticationError("Invalid email or password.")

    token = create_access_token(
        user_id=user.id,
        tenant_id=user.tenant_id,
        role=user.role,
        secret_key=container.settings.jwt_secret_key,
        algorithm=container.settings.jwt_algorithm,
        expires_minutes=container.settings.jwt_expire_minutes,
    )
    return TokenResponse(
        access_token=token,
        user_id=user.id,
        tenant_id=user.tenant_id,
        role=user.role,
    )


@router.get("/me", response_model=UserResponse)
def me(user: User = Depends(get_current_user)) -> UserResponse:
    return UserResponse(id=user.id, tenant_id=user.tenant_id, email=user.email, role=user.role)
