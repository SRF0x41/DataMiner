from app.schemas.user import UserCreate
from sqlalchemy.orm import Session
from pwdlib import PasswordHash
from app.schemas.user import UserProfile
from app.models.user import User


def create_new_user(db: Session, user: UserCreate):
    password_hash = PasswordHash.recommended()
    hashed = password_hash.hash(user.password)
    password_hash.verify(user.password, hashed)

    new_user = User(username=user.username, hashed_password=hashed)

    user.password = hashed
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    return new_user
