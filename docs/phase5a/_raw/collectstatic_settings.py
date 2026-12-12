"""Isolated STATIC_ROOT for Phase 5A collectstatic verification only."""
from config.settings import *  # noqa: F403
from pathlib import Path

STATIC_ROOT = Path(__file__).resolve().parent / "staticfiles_isolated"
