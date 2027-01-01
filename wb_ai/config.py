"""Project layout, paths, and constants."""
from __future__ import annotations

import os
import sys
from pathlib import Path

# Root data directory (next to exe or cwd)
def base_dir() -> Path:
    env = os.environ.get("WB_AI_DATA")
    if env:
        return Path(env)
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[1]

BASE = base_dir()
MODELS_DIR = BASE / "models"
SKILLS_DIR = BASE / "skills"
PLUGINS_DIR = BASE / "plugins"
LIBRARY_DIR = BASE / "library"
DATA_DIR = BASE / "data"
CONFIG_PATH = DATA_DIR / "config.yaml"
DB_PATH = DATA_DIR / "wbai.db"
LOG_DIR = DATA_DIR / "logs"

DEFAULT_PORT = 11435  # avoid colliding with ollama's 11434
APP_NAME = "WB AI"
VERSION = "0.1.0"

# Media subfolders
MEDIA_SUBFOLDERS = ["images", "videos", "audio", "documents", "generated"]

def ensure_dirs() -> None:
    for d in (MODELS_DIR, SKILLS_DIR, PLUGINS_DIR, LIBRARY_DIR, DATA_DIR, LOG_DIR):
        d.mkdir(parents=True, exist_ok=True)
    for sub in MEDIA_SUBFOLDERS:
        (LIBRARY_DIR / sub).mkdir(parents=True, exist_ok=True)
    (SKILLS_DIR / "installed").mkdir(parents=True, exist_ok=True)
    (PLUGINS_DIR / "installed").mkdir(parents=True, exist_ok=True)
    (MODELS_DIR / "manifests").mkdir(parents=True, exist_ok=True)
    (MODELS_DIR / "blobs").mkdir(parents=True, exist_ok=True)
