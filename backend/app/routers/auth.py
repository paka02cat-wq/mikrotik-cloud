from datetime import datetime, timedelta
from typing import Annotated
from fastapi import APIRouter, HTTPException, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, Field
import jwt
import bcrypt

from ..config import settings
from ..db import get_admin_user_by_username, update_admin_last_login, create_admin_user

router = APIRouter()
security = HTTPBearer()

# JWT Configuration
JWT_SECRET = settings.secret_key if hasattr(settings, 'secret_key') else "change-me-in-production"
JWT_ALGORITHM = "HS256"
JWT_EXPIRATION_HOURS = 24


class LoginRequest(BaseModel):
    username: str
    password: str


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: dict


class RegisterAdminRequest(BaseModel):
    username: str = Field(min_length=3)
    email: str
    password: str = Field(min_length=8)
    role: str = Field(pattern="^(super_admin|isp_admin)$")
    tenant_id: int | None = None


def hash_password(password: str) -> str:
    """Hash a password using bcrypt."""
    return bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a password against its hash."""
    return bcrypt.checkpw(plain_password.encode('utf-8'), hashed_password.encode('utf-8'))


def create_access_token(data: dict) -> str:
    """Create a JWT access token."""
    to_encode = data.copy()
    expire = datetime.utcnow() + timedelta(hours=JWT_EXPIRATION_HOURS)
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, JWT_SECRET, algorithm=JWT_ALGORITHM)


def decode_token(token: str) -> dict:
    """Decode and verify a JWT token."""
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        return payload
    except jwt.ExpiredSignatureError:
        raise HTTPException(401, "Token has expired")
    except jwt.InvalidTokenError:
        raise HTTPException(401, "Invalid token")


async def get_current_user(credentials: Annotated[HTTPAuthorizationCredentials, Depends(security)]) -> dict:
    """Dependency to get the current authenticated user."""
    token = credentials.credentials
    payload = decode_token(token)
    
    user_id = payload.get("user_id")
    if not user_id:
        raise HTTPException(401, "Invalid token payload")
    
    # In production, you might want to fetch fresh user data from DB
    return payload


def require_role(allowed_roles: list[str]):
    """Dependency factory to require specific roles."""
    async def check_role(user: Annotated[dict, Depends(get_current_user)]):
        if user.get("role") not in allowed_roles:
            raise HTTPException(403, f"Requires one of roles: {allowed_roles}")
        return user
    return check_role


@router.post("/login", response_model=LoginResponse)
def login(req: LoginRequest):
    """Authenticate admin user and return JWT token."""
    user = get_admin_user_by_username(req.username)
    
    if not user:
        raise HTTPException(401, "Invalid username or password")
    
    if not user.get("is_active"):
        raise HTTPException(403, "Account is disabled")
    
    if not verify_password(req.password, user["password_hash"]):
        raise HTTPException(401, "Invalid username or password")
    
    # Update last login
    update_admin_last_login(user["id"])
    
    # Create token payload
    token_data = {
        "user_id": user["id"],
        "username": user["username"],
        "role": user["role"],
        "tenant_id": user.get("tenant_id"),
    }
    
    access_token = create_access_token(token_data)
    
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user": {
            "id": user["id"],
            "username": user["username"],
            "email": user["email"],
            "role": user["role"],
            "tenant_id": user.get("tenant_id"),
        }
    }


@router.post("/register", dependencies=[Depends(require_role(["super_admin"]))])
def register_admin(req: RegisterAdminRequest, current_user: Annotated[dict, Depends(get_current_user)]):
    """Register a new admin user (Super Admin only)."""
    # Validate: ISP admins must have tenant_id
    if req.role == "isp_admin" and not req.tenant_id:
        raise HTTPException(400, "isp_admin role requires tenant_id")
    
    # Validate: Super admins cannot have tenant_id
    if req.role == "super_admin" and req.tenant_id:
        raise HTTPException(400, "super_admin role cannot have tenant_id")
    
    # Check if username already exists
    existing = get_admin_user_by_username(req.username)
    if existing:
        raise HTTPException(400, "Username already exists")
    
    password_hash = hash_password(req.password)
    user_id = create_admin_user(
        username=req.username,
        email=req.email,
        password_hash=password_hash,
        role=req.role,
        tenant_id=req.tenant_id,
    )
    
    return {"id": user_id, "username": req.username, "role": req.role}


@router.get("/me")
def get_me(current_user: Annotated[dict, Depends(get_current_user)]):
    """Get current user profile."""
    return current_user
