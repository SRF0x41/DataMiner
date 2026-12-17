from fastapi import FastAPI
from contextlib import asynccontextmanager
from app.routers import analytics, documents, user_router
from app.models import analysis, document
from app.database import Base, SessionLocal, engine
from app.services.analysis_service import fail_interrupted_runs


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Runs once at startup
    Base.metadata.create_all(bind=engine)
    # Analysis runs that were in progress when the server last stopped
    # can never finish; mark them failed so new runs aren't blocked.
    with SessionLocal() as db:
        fail_interrupted_runs(db)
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
app.include_router(analytics.router)
