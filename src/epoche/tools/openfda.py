"""openFDA device-event API client with mandatory on-disk response caching.

Every call goes through the cache in OPENFDA_CACHE_DIR -- the eval loop must
run offline (BUILD_PLAN.md Sec 11, guardrail 5). The cache key excludes the
API key so cached responses are portable and safe to commit to a public repo.
"""

import hashlib
import json
import logging
import time
from pathlib import Path
from typing import Any, TypedDict

import httpx
from langchain_core.tools import tool

from epoche.config import OPENFDA_CACHE_DIR, Settings
from epoche.tools.device_db import get_device_profile

logger = logging.getLogger(__name__)

BASE_URL = "https://api.fda.gov/device"
TIMEOUT_SECONDS = 15.0
VALID_ENDPOINTS = ("event", "classification", "recall", "enforcement")

# The anonymous openFDA tier is documented as flaky under load (BUILD_PLAN.md Sec 2)
# and has been observed to return a transient 404 for queries with real matches.
# Retried requests are never cached until one succeeds.
MAX_RETRIES = 3
RETRY_BACKOFF_SECONDS = 1.5


class OpenFDAError(RuntimeError):
    """Raised when openFDA returns an error response or the request fails."""


def _query_string(endpoint: str, search: str | None, count: str | None, limit: int | None) -> str:
    """Build the key-bearing part of the request, excluding the API key."""
    parts = [f"endpoint={endpoint}"]
    if search:
        parts.append(f"search={search}")
    if count:
        parts.append(f"count={count}")
    if limit:
        parts.append(f"limit={limit}")
    return "&".join(parts)


def _cache_path(query_string: str) -> Path:
    digest = hashlib.sha256(query_string.encode("utf-8")).hexdigest()
    return OPENFDA_CACHE_DIR / f"{digest}.json"


def _read_cache(query_string: str) -> dict[str, Any] | None:
    path = _cache_path(query_string)
    if not path.exists():
        return None
    logger.debug("openfda cache hit path=%s", path)
    return json.loads(path.read_text())


def _write_cache(query_string: str, payload: dict[str, Any]) -> None:
    path = _cache_path(query_string)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2))
    logger.debug("openfda cache write path=%s", path)


def fetch(
    endpoint: str,
    search: str | None = None,
    count: str | None = None,
    limit: int | None = None,
    settings: Settings | None = None,
) -> dict[str, Any]:
    """Fetch an openFDA response, transparently cached on disk by query string.

    Aggregation queries (count=...) MUST use the ``.exact`` suffix on the field
    name -- openFDA returns SERVER_ERROR/illegal_argument_exception otherwise
    (BUILD_PLAN.md Sec 2). ``endpoint`` is one of VALID_ENDPOINTS.
    """
    if endpoint not in VALID_ENDPOINTS:
        raise ValueError(f"unknown endpoint {endpoint!r}, expected one of {VALID_ENDPOINTS}")

    query_string = _query_string(endpoint, search, count, limit)
    cached = _read_cache(query_string)
    if cached is not None:
        return cached

    settings = settings or Settings()
    raw_params = (
        search and f"search={search}",
        count and f"count={count}",
        limit and f"limit={limit}",
    )
    params = [p for p in raw_params if p]
    if settings.openfda_api_key:
        params.append(f"api_key={settings.openfda_api_key}")
    url = f"{BASE_URL}/{endpoint}.json?{'&'.join(params)}"

    logger.info("openfda request endpoint=%s search=%s count=%s", endpoint, search, count)
    response = None
    for attempt in range(1, MAX_RETRIES + 1):
        response = httpx.get(url, timeout=TIMEOUT_SECONDS)
        if response.status_code == 200:
            break
        logger.warning(
            "openfda request failed attempt=%d/%d status=%d",
            attempt,
            MAX_RETRIES,
            response.status_code,
        )
        if attempt < MAX_RETRIES:
            time.sleep(RETRY_BACKOFF_SECONDS * attempt)

    if response is None or response.status_code != 200:
        raise OpenFDAError(
            f"openFDA {endpoint} request failed after {MAX_RETRIES} attempts: "
            f"{response.status_code if response else 'no response'} "
            f"{response.text[:200] if response else ''}"
        )

    payload = response.json()
    _write_cache(query_string, payload)
    return payload


class PrecedentCounts(TypedDict):
    """Event-type distribution for one failure mode, from live openFDA history."""

    failure_mode: str
    malfunction: int
    injury: int
    death: int
    injury_share: float  # injury / (malfunction + injury + death)


@tool
def search_precedent(model_number: str, failure_mode: str) -> PrecedentCounts:
    """Look up the historical event-type distribution for a device failure mode.

    Use this to resolve the recurrence-severity element: grounds the "would
    this be likely to cause serious injury if it recurred" judgment in real
    historical event counts rather than model intuition. Caveat: these counts
    are themselves conditioned on prior reportability decisions under Sec 803.50,
    so treat as evidence, not proof (see BUILD_PLAN.md Sec 6 circularity note).

    Takes ``model_number``, not a product code -- the code is resolved from the
    device record so it can never be a KB document id or other wrong value
    passed by mistake (a real failure mode observed in testing: the model
    passed "DEV-001", a document id, where the code "QFG" belonged).

    ``failure_mode`` must be an exact product_problems.exact term (e.g.
    "Obstruction of Flow") -- the coded taxonomy, not narrative free text. The
    DEV profiles are built from this same coded vocabulary; using mdr_text.text
    free-text search here would let the live tool and the KB disagree about
    the same failure mode (mdr_text.text:occlusion vs.
    product_problems.exact:"Obstruction of Flow" diverge by ~4 points of
    injury share -- see data/aggregates/FINDINGS.md). Quoted phrase search on
    mdr_text.text 404s; that is not a concern here since this field does
    support quoted exact-match search.

    Raises OpenFDAError on a failed lookup rather than returning zero counts --
    "no precedent found" and "the lookup failed" are different facts, and
    silently converting the latter into the former let a failed call be cited
    as reinforcing evidence for a decision (see README design notes).
    """
    product_code = get_device_profile(model_number)["product_code"]
    search = (
        f"device.device_report_product_code:{product_code}"
        f'+AND+product_problems.exact:"{failure_mode}"'
    )
    payload = fetch("event", search=search, count="event_type.exact")
    counts = {row["term"]: row["count"] for row in payload.get("results", [])}
    malfunction = counts.get("Malfunction", 0)
    injury = counts.get("Injury", 0)
    death = counts.get("Death", 0)
    total = malfunction + injury + death
    injury_share = injury / total if total else 0.0
    logger.debug(
        "search_precedent model_number=%s product_code=%s failure_mode=%s injury_share=%.4f",
        model_number,
        product_code,
        failure_mode,
        injury_share,
    )
    return PrecedentCounts(
        failure_mode=failure_mode,
        malfunction=malfunction,
        injury=injury,
        death=death,
        injury_share=injury_share,
    )
