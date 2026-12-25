"""
jwt_auth.py — PyJWT HS256 authentication & strict RBAC dependencies.
"""
from datetime import datetime, timedelta, timezone
from typing import Dict
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.config import JWT_ALGORITHM, JWT_EXPIRE_MINUTES, JWT_SECRET

security_scheme = HTTPBearer(auto_error=False)


def create_access_token(user_profile: Dict) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": user_profile["username"],
        "full_name": user_profile.get("full_name", user_profile["username"]),
        "role": user_profile["role"],
        "department": user_profile.get("department", "All"),
        "iat": now,
        "exp": now + timedelta(minutes=JWT_EXPIRE_MINUTES),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def decode_access_token(token: str) -> Dict:
    try:
        return jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session expired. Please sign in again.")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid authentication token.")


def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security_scheme)) -> Dict:
    if credentials is None or not credentials.credentials:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required.")
    payload = decode_access_token(credentials.credentials)
    return {
        "username": payload["sub"],
        "full_name": payload.get("full_name", payload["sub"]),
        "role": payload.get("role", "Manager"),
        "department": payload.get("department", "All"),
    }


def require_staff(user: Dict = Depends(get_current_user)) -> Dict:
    if user.get("role") not in ("Admin", "HOD", "Manager"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Staff privileges required.")
    return user


def require_admin(user: Dict = Depends(get_current_user)) -> Dict:
    if user.get("role") != "Admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access restricted strictly to System Admin / Registrar.")
    return user


def enforce_dept_scope(user: Dict, target_dept: str) -> None:
    if user.get("role") == "Admin":
        return
    if target_dept == "All" or target_dept != user.get("department"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Your role ({user.get('role')}) is scoped only to {user.get('department')}.",
        )
