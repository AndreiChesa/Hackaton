"""Deployment config from environment variables (App Service settings on Azure). Never served to clients."""

import os

from dotenv import load_dotenv

# Local: loads .env. On Azure: values come from App Service environment variables
# (load_dotenv does not override variables that are already set).
load_dotenv()

# On Azure the app runs from /tmp (wiped on restart), so default to persistent /home
# when we detect App Service.
DB_PATH = os.getenv("DB_PATH") or (
    "/home/data/wellbeing.db" if os.getenv("WEBSITE_SITE_NAME") else "wellbeing.db"
)

# Gemini through google-genai (#5). The key never goes into responses or logs.
LLM_API_KEY = os.getenv("LLM_API_KEY")
# Stable and on the free tier in Google's model docs (checked 2026-12-12).
LLM_MODEL = os.getenv("LLM_MODEL") or "gemini-3.5-flash-lite"
