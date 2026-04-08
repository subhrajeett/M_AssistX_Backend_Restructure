"""
config.py
---------
Single Responsibility : load and expose all environment configuration.
Nothing else lives here. Import from this module everywhere config is needed.
"""

import logging
import os

from dotenv import load_dotenv

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger(__name__)

# ── Database ──────────────────────────────────────────────────────────────────
DB_SERVER   = os.getenv("DB_SERVER",   "localhost")
DB_NAME     = os.getenv("DB_NAME",     "ManufacturingDB")
DB_USER     = os.getenv("DB_USER",     "sa")
DB_PASSWORD = os.getenv("DB_PASSWORD", "")

# ── AWS Bedrock ───────────────────────────────────────────────────────────────
AWS_REGION = os.getenv("AWS_REGION",        "us-east-1")
MODEL_ID   = os.getenv("BEDROCK_MODEL_ID",  "amazon.nova-pro-v1:0")
