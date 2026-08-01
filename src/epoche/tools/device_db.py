"""Stubbed device profile lookup, backed by data/devices.json.

Feeds the recurrence prong (SOP-001 Sec 4.5): documented failure modes and their
severity classification for a given Kettleborough model number. Mirrors the
DEV-00x KB profiles the agent retrieves, including narrative synonyms, so the
live tool and the retrieved document never disagree about the same failure mode.
"""

import json
import logging
from typing import TypedDict

from langchain_core.tools import tool

from epoche.config import DEVICES_DB_PATH

logger = logging.getLogger(__name__)


class FailureMode(TypedDict):
    """One documented failure mode row from a DEV-xxx profile."""

    name: str  # FDA product_problems.exact coded term, e.g. "Obstruction of Flow"
    synonyms: list[str]  # narrative language reporters use for this coded term
    reports: int
    injury_share: float  # fraction of reports coded event_type=Injury, from openFDA
    # per SOP-001 Sec 4.5.1: "Likely" / "Indeterminate" / "Not likely"
    severity_classification: str


class DeviceProfile(TypedDict):
    """A Kettleborough device's profile as stored in devices.json."""

    model_number: str
    device_name: str
    product_code: str
    kb_doc_id: str  # e.g. "DEV-001", cited by the decide node
    failure_modes: list[FailureMode]


class DeviceNotFoundError(KeyError):
    """Raised when a model number has no entry in the device database."""


def _load_all() -> dict[str, DeviceProfile]:
    if not DEVICES_DB_PATH.exists():
        logger.warning("device database missing path=%s", DEVICES_DB_PATH)
        return {}
    return json.loads(DEVICES_DB_PATH.read_text())


def get_device_profile(model_number: str) -> DeviceProfile:
    """Look up a device profile by model number. Plain function, not a tool --
    used internally by other tools (e.g. search_precedent resolving product_code)
    so a model_number typo raises DeviceNotFoundError instead of silently
    producing a wrong openFDA query.
    """
    devices = _load_all()
    profile = devices.get(model_number)
    if profile is None:
        logger.error("device not found model_number=%s", model_number)
        raise DeviceNotFoundError(model_number)
    return profile


@tool
def lookup_device(model_number: str) -> DeviceProfile:
    """Look up a Kettleborough device's documented failure modes and severity profile.

    Use this to resolve the recurrence-severity element: it returns the
    per-failure-mode injury share and SOP-001 Sec 4.5.1 severity classification.
    """
    profile = get_device_profile(model_number)
    logger.debug("device lookup model_number=%s kb_doc_id=%s", model_number, profile["kb_doc_id"])
    return profile
