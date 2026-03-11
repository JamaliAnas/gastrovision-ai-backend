from datetime import datetime, timedelta, timezone
from typing import Optional
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from passlib.context import CryptContext
from sqlalchemy.orm import Session

from settings import get_settings
from database import get_db
from models import User
from schemas import TokenData
from services.security import Principal
from services import jwks

settings = get_settings()

pwd_context = CryptContext(schemes=["pbkdf2_sha256"], deprecated="auto")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")


def verify_password(plain_password, hashed_password):
    return pwd_context.verify(plain_password, hashed_password)


def get_password_hash(password):
    return pwd_context.hash(password)


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None):
    if settings.environment == "production" and not settings.auth_jwks_url:
        raise RuntimeError("External IdP (JWKS) is required for token issuance in production")
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + (expires_delta or timedelta(minutes=settings.jwt_access_minutes))
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def get_user_by_email(db: Session, email: str) -> Optional[User]:
    return db.query(User).filter(User.email == email).first()


def authenticate_user(db: Session, email: str, password: str) -> Optional[User]:
    user = get_user_by_email(db, email)
    if not user or not verify_password(password, user.hashed_password):
        return None
    return user


def _decode_remote_token(token: str) -> Principal:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if not settings.auth_audience or not settings.auth_issuer:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="AUTH_AUDIENCE and AUTH_ISSUER required")
    header = jwt.get_unverified_header(token)
    kid = header.get("kid")
    key_data = jwks.get_jwk(kid or "")
    if not key_data:
        raise credentials_exception
    try:
        claims = jwt.decode(
            token,
            key_data,
            algorithms=[settings.jwt_algorithm],
            audience=settings.auth_audience or None,
            issuer=settings.auth_issuer or None,
            options={"verify_aud": bool(settings.auth_audience)},
        )
    except JWTError:
        raise credentials_exception
    subject = claims.get("sub")
    if not subject:
        raise credentials_exception
    return Principal(id=subject, email=claims.get("email"), is_active=True)


async def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> Principal:
    if settings.environment == "production" and not settings.auth_jwks_url:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="External IdP required in production")
    if settings.auth_jwks_url:
        if settings.jwt_algorithm != "RS256":
            raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="RS256 required when JWKS is configured")
        return _decode_remote_token(token)

    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm])
        sub: str = payload.get("sub")
        if sub is None:
            raise credentials_exception
        token_data = TokenData(sub=sub)
    except JWTError:
        raise credentials_exception
    user = db.query(User).filter(User.id == token_data.sub).first()
    if user is None:
        raise credentials_exception
    return Principal(id=user.id, email=user.email, is_active=user.is_active)


async def get_current_active_user(current_user: Principal = Depends(get_current_user)) -> Principal:
    if not current_user.is_active:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Inactive user")
    return current_user
