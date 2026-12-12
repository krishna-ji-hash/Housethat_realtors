"""Isolated STATIC_ROOT for local packaging verification only."""
from pathlib import Path

from config.settings import *  # noqa: F403

STATIC_ROOT = str(Path(__file__).resolve().parent / "staticfiles_isolated")
