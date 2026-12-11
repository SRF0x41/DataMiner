from pydantic import BaseModel, ConfigDict


class UserCreate(BaseModel):
    username: str
    password: str


class UserProfile(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    username: str
    hashed_password: str


class UserLogin(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    username: str
    password: str


class Token(BaseModel):
    access_token: str
    token_type: str
