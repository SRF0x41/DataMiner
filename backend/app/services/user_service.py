
from app.schemas.user import UserCreate
from sqlalchemy.orm import Session
from pwdlib import PasswordHash


def create_new_user(db: Session, user: UserCreate):
    password_hash = PasswordHash.recommended()
    hashed = password_hash.hash(user.password)
    password_hash.verify(user.password,hashed)
        
    