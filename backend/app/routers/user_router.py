from fastapi import Depends, APIRouter, Response
from fastapi import status as http_status
from sqlalchemy.orm import Session
from app.dependencies import get_db
from pwdlib import PasswordHash
from app.services.user_service import create_new_user

from app.schemas.user import UserCreate, UserProfile

router = APIRouter(
    prefix="/users",
    tags=["users"],
)


# Create user
@router.post("", status_code=http_status.HTTP_201_CREATED, response_model=None)
def create_user(user: UserCreate, db: Session = Depends(get_db)):
    return create_new_user(db, user)
