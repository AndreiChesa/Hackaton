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
