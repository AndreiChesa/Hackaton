from contextlib import asynccontextmanager

from fastapi import APIRouter, Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.auth import verify_api_key
from app.routers import config, profile, quests
from app.seed import seed
from app.storage import storage


@asynccontextmanager
async def lifespan(app: FastAPI):
    storage.init()
    seed(storage)
    yield


app = FastAPI(title="Wellbeing API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
def root():
    return {"status": "ok", "message": "Wellbeing API is running"}


@app.get("/health")
def health():
    return {"status": "healthy"}


# Every /api route goes through this router, so every one of them needs the API key.
api = APIRouter(prefix="/api", dependencies=[Depends(verify_api_key)])


@api.get("/ping")
def ping():
    return {"status": "authenticated", "message": "Backend connected!"}


api.include_router(config.router)
api.include_router(profile.router)
api.include_router(quests.router)
app.include_router(api)
