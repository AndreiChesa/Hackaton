from fastapi import APIRouter, Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import suggestions, weekly_review
from app.auth import verify_api_key

app = FastAPI(title="Wellbeing API")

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


api.include_router(suggestions.router)
api.include_router(weekly_review.router)
app.include_router(api)
