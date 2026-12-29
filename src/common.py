"""Shared helpers: project root and reading keys from .env."""
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")


def env(name):
    value = os.environ.get(name)
    if not value:
        raise SystemExit(f"Missing {name}. Put it in .env (see .env.example).")
    return value
