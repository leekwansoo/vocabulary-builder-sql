"""Standard-library helpers for resolving and opening local or remote media."""

import logging
import os
import re
import subprocess
import sys
import webbrowser
from pathlib import Path
from typing import Callable

from utils.main_sql import DIFFICULTY_LEVELS

logger = logging.getLogger(__name__)

# Optional integration point for a desktop or custom media player.
external_play_video: Callable[[str], object] | None = None

def is_url(value: str | os.PathLike[str]) -> bool:
    """Return whether a media value is an HTTP(S) URL."""
    return str(value).strip().lower().startswith(("http://", "https://"))

def resolve_media_path(path: str | os.PathLike[str]) -> Path:
    """Resolve a relative local media path against this module's directory."""
    media_path = Path(path).expanduser()
    if not media_path.is_absolute():
        media_path = (Path(__file__).resolve().parent / media_path).resolve()
    return media_path


def get_difficulty(word: object) -> str:
    """Get a difficulty marker for a word."""
    if not isinstance(word, str):
        return "⭐⭐"

    key = word.lower().strip()
    try:
        if hasattr(DIFFICULTY_LEVELS, "get"):
            return DIFFICULTY_LEVELS.get(key, "⭐⭐")
        if isinstance(DIFFICULTY_LEVELS, (list, tuple)):
            for item in DIFFICULTY_LEVELS:
                if isinstance(item, dict) and item.get("word", "").lower() == key:
                    return item.get("difficulty", "⭐⭐")
    except Exception:
        logger.exception("Failed to resolve difficulty for %r", word)
    return "⭐⭐"


def _open_url(url: str) -> bool:
    try:
        return bool(webbrowser.open_new_tab(url))
    except Exception:
        logger.exception("Failed to open URL: %s", url)
        return False


def display_photo(path: str | os.PathLike[str]) -> bool:
    """Open a local image or image URL in the system viewer."""
    value = str(path).strip()
    if not value:
        return False
    if is_url(value):
        return _open_url(value)

    image_path = resolve_media_path(value)
    if not image_path.is_file():
        logger.error("Image file not found: %s", image_path)
        return False
    return _open_local_path(image_path)


def _open_local_path(path: Path) -> bool:
    try:
        if sys.platform.startswith("win"):
            os.startfile(str(path))  # type: ignore[attr-defined]
        elif sys.platform.startswith("darwin"):
            subprocess.Popen(["open", str(path)])
        else:
            subprocess.Popen(["xdg-open", str(path)])
        return True
    except Exception:
        logger.exception("Failed to open local media: %s", path)
        return False


def play_video(path_or_url: str | os.PathLike[str]) -> bool:
    """Open a video in a custom player, the system player, or the browser."""
    value = str(path_or_url).strip()
    if not value:
        return False

    if is_url(value):
        return _open_url(value)

    video_path = resolve_media_path(value)
    if not video_path.is_file():
        logger.error("Video file not found: %s", video_path)
        return False

    if external_play_video is not None:
        try:
            external_play_video(str(video_path))
            return True
        except Exception:
            logger.exception("External video player failed: %s", video_path)

    return _open_local_path(video_path)


def _drive_direct_link(url: str) -> str | None:
    """Convert a common Google Drive share URL to a direct-download URL."""
    match = re.search(r"/d/([a-zA-Z0-9_-]+)", url)
    if match:
        return f"https://drive.google.com/uc?export=download&id={match.group(1)}"

    match = re.search(r"(?:[?&]id=)([a-zA-Z0-9_-]+)", url)
    if match:
        return f"https://drive.google.com/uc?export=download&id={match.group(1)}"
    return None

