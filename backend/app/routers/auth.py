from typing import Dict
from fastapi import APIRouter, Depends, HTTPException, status
from app.jwt_auth import create_access_token, get_current_user
from app.schemas import ChangePasswordRequest, LoginRequest
from auth import authenticate_user, change_staff_password

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


@router.post("/login")
def login(body: LoginRequest):
    ok, profile, msg = authenticate_user(body.username, body.password)
    if not ok or profile is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=msg)
    token = create_access_token(profile)
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {
            "username": profile["username"],
            "full_name": profile["full_name"],
            "role": profile["role"],
            "department": profile["department"],
        },
        "message": msg,
    }


@router.get("/me")
def me(user: Dict = Depends(get_current_user)):
    return {"user": user}


@router.post("/change-password")
def change_own_password(body: ChangePasswordRequest, user: Dict = Depends(get_current_user)):
    if user["role"] != "Admin" and body.username.lower() != user["username"].lower():
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You can only change your own password.")
    ok, msg = change_staff_password(body.username, body.new_password)
    if not ok:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=msg)
    return {"ok": True, "message": msg}
