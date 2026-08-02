"""Settings, constants, and logging configuration for epoche.

Model string, filing-clock constants, and KB/data paths live here so nothing
downstream hardcodes them. Risk-acceptability thresholds are deliberately NOT
here -- they live in SOP-001 (data/kb/) and are read by the retriever, not
imported as Python constants. See BUILD_PLAN.md Sec 13 on why that split matters.
"""

import logging
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

logger = logging.getLogger(__name__)

# Anthropic model id for all LLM nodes. Verify at docs.claude.com before changing --
# LangGraph/langchain-anthropic model strings are not forward- or backward-compatible
# across releases (BUILD_PLAN.md Sec 11, guardrail 3).
MODEL_NAME = "claude-sonnet-5"

# Kettleborough Medical fictional device line (BUILD_PLAN.md Sec 3). Do not add or
# change names here without web-searching for collisions first (guardrail 11).
COMPANY_NAME = "Kettleborough Medical"
MODEL_NUMBERS = ("KM-100", "KM-50", "KM-200")

# The real openFDA product code the DEV-xxx profiles and search_precedent are
# grounded in. Confirmed live 2026-07-21 (BUILD_PLAN.md Sec 2).
OPENFDA_PRODUCT_CODE = "QFG"

# The investigate loop is a bounded ReAct loop, not an open-ended agent -- capped
# because an unbounded investigation on a 30-day clock is worse than escalating.
MAX_INVESTIGATION_ITERATIONS = 3

RETRIEVAL_TOP_K = 3  # one chunk per KB doc; whole-SOP retrieval, see Sec 11 fallback ladder

# --- Paths ---
PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_ROOT / "data"
KB_DIR = DATA_DIR / "kb"
CHROMA_DIR = DATA_DIR / "chroma"
OPENFDA_CACHE_DIR = DATA_DIR / "openfda_cache"
AGGREGATES_DIR = DATA_DIR / "aggregates"
EVAL_DATASET_PATH = DATA_DIR / "eval" / "complaints.jsonl"
DEVICES_DB_PATH = DATA_DIR / "devices.json"
REGISTER_DB_PATH = DATA_DIR / "register.sqlite"
CHECKPOINT_DB_PATH = DATA_DIR / "checkpoints.sqlite"

LOG_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"


class Settings(BaseSettings):
    """The one setting not read implicitly by an SDK from the environment.

    Anthropic and LangSmith read their own env vars directly once `load_dotenv()`
    has run; this exists only because openfda.py needs to opt into the key
    explicitly (the request is unauthenticated without it).
    """

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    openfda_api_key: str | None = None


def configure_logging(level: int = logging.INFO) -> None:
    """Configure root logging once. Must be called only from an entry point.

    Individual modules must never call this -- they only acquire a module-level
    ``logger = logging.getLogger(__name__)`` and log through it.
    """
    logging.basicConfig(level=level, format=LOG_FORMAT)
    logger.debug("logging configured at level=%s", logging.getLevelName(level))


def ensure_data_dirs() -> None:
    """Create data subdirectories that are gitignored (runtime DBs, indexes, cache)."""
    for path in (CHROMA_DIR, OPENFDA_CACHE_DIR, AGGREGATES_DIR):
        path.mkdir(parents=True, exist_ok=True)
