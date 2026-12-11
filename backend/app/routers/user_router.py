from fastapi import Depends, APIRouter, Response
from fastapi import status as http_status
from sqlalchemy.orm import Session
from app.dependencies import get_db
from pwdlib import PasswordHash
from app.services.user_service import create_new_user

from app.schemas.user import UserCreate, UserProfile, UserLogin

from typing import Annotated
from fastapi import HTTPException
from fastapi.security import OAuth2PasswordRequestForm

from app.services.user_service import authenticate_user, create_access_token
from app.schemas.user import Token

router = APIRouter(
    prefix="/users",
    tags=["users"],
)


# Create user
@router.post("", status_code=http_status.HTTP_201_CREATED, response_model=UserProfile)
def create_user(user: UserCreate, db: Session = Depends(get_db)):
    return create_new_user(db, user)


# Get login user token
@router.post("/token", response_model=Token)
def login_user(
    login_credentials: UserLogin,
    db: Session = Depends(get_db),
):
    user = authenticate_user(db, login_credentials.username, login_credentials.password)
    if not user:
        raise HTTPException(
            status_code=http_status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    access_token = create_access_token(subject=user.username)
    return Token(access_token=access_token, token_type="bearer")
