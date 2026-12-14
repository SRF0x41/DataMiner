from fastapi import FastAPI
from contextlib import asynccontextmanager
from app.routers import documents, user_router
from app.models import document
from app.database import Base, engine


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Runs once at startup
    Base.metadata.create_all(bind=engine)
    yield
    # runs at shutdowm


"""
Preliminary API contract 

Document store 

Document retrival by id, name

User create and login 







"""


app = FastAPI(lifespan=lifespan)

app.include_router(documents.router)
app.include_router(user_router.router)
