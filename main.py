import os
import secrets

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException, Security, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import APIKeyHeader

# Local: loads .env. On Azure: API_KEY comes from App Service Environment Variables
# (load_dotenv does not override variables that are already set).
load_dotenv()

app = FastAPI(title="Wellbeing API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


def verify_api_key(api_key: str | None = Security(api_key_header)) -> str:
    expected = os.getenv("API_KEY")
    if not expected or not api_key or not secrets.compare_digest(api_key, expected):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing API key",
        )
    return api_key


@app.get("/")
def root():
    return {"status": "ok", "message": "Wellbeing API is running"}


@app.get("/health")
def health():
    return {"status": "healthy"}


@app.get("/api/ping", dependencies=[Depends(verify_api_key)])
def ping():
    return {"status": "authenticated", "message": "Backend connected!"}
