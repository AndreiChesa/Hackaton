"""Deployment config from environment variables (App Service settings on Azure). Never served to clients."""

import os

from dotenv import load_dotenv

# Local: loads .env. On Azure: values come from App Service environment variables
# (load_dotenv does not override variables that are already set).
load_dotenv()

# Gemini through google-genai (#5). The key never goes into responses or logs.
LLM_API_KEY = os.getenv("LLM_API_KEY")
# Stable and on the free tier in Google's model docs (checked 2026-12-12).
LLM_MODEL = os.getenv("LLM_MODEL") or "gemini-3.5-flash-lite"
# The endpoint answers with its template if Gemini takes longer than this.
LLM_TIMEOUT_SECONDS = 10
# Gemini calls allowed per minute across the AI endpoints, to protect the free quota.
AI_CALLS_PER_MINUTE = 10
