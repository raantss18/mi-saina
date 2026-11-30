"""Chemins des fichiers de configuration, selon la plateforme.

Les variantes Windows vivent à côté des fichiers Linux :
  config/system_prompt.txt          ↔ config/system_prompt_windows.txt
  config/skills/*.json              ↔ config/skills_windows/*.json
Si la variante Windows n'existe pas, on retombe sur les fichiers d'origine.
"""

from __future__ import annotations

import sys
from pathlib import Path

CONFIG_DIR = Path(__file__).resolve().parent.parent.parent / "config"

IS_WINDOWS = sys.platform == "win32"


def system_prompt_file() -> Path:
    windows = CONFIG_DIR / "system_prompt_windows.txt"
    if IS_WINDOWS and windows.exists():
        return windows
    return CONFIG_DIR / "system_prompt.txt"


def skills_dir() -> Path:
    windows = CONFIG_DIR / "skills_windows"
    if IS_WINDOWS and windows.is_dir():
        return windows
    return CONFIG_DIR / "skills"
