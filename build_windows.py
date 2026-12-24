"""Build a Windows executable and copy vocabulary data into a new folder."""

import shutil
import sqlite3
import subprocess
import sys
import tempfile
from contextlib import closing
from datetime import datetime
from pathlib import Path


REQUIRED_DATABASES = ("level1_words.db", "level2_words.db", "level3_words.db")
OPTIONAL_DATABASES = ("vocabulary.db", "learned_words.db", "mailed_words.db")
OPTIONAL_FILES = (
    "vocabulary.txt", "word_pools.json", "mailed.json", "learned.json",
    "level1.json", "level2.json", "level3.json",
)


def _check_source(path: Path) -> None:
    if path.is_symlink() or path.is_junction():
        raise ValueError(f"Refusing to copy a linked data path: {path}")


def _snapshot_database(source: Path, destination: Path) -> None:
    with closing(sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True)) as original:
        with closing(sqlite3.connect(destination)) as copied:
            original.backup(copied)


def _ignore_private_media(directory: str, names: list[str]) -> set[str]:
    return {
        name for name in names
        if name.lower() == ".env"
        or name.lower().startswith(".env.")
        or name.lower() == "subscribers.db"
        or name.lower().startswith("subscribers.db-")
    }


def build_distribution(project_root: Path, output: Path) -> None:
    if sys.platform != "win32":
        raise RuntimeError("The Windows executable must be built on Windows.")

    media = project_root / "media"
    if not media.is_dir():
        raise FileNotFoundError(f"Media directory not found: {media}")
    _check_source(media)
    for path in media.rglob("*"):
        _check_source(path)
    for name in REQUIRED_DATABASES:
        path = project_root / name
        if not path.is_file():
            raise FileNotFoundError(f"Vocabulary database not found: {path}")
        _check_source(path)
    for name in (*OPTIONAL_DATABASES, *OPTIONAL_FILES):
        path = project_root / name
        if path.exists():
            _check_source(path)

    output.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory(prefix="vocabulary-pyinstaller-") as work:
        subprocess.run(
            [
                sys.executable, "-m", "PyInstaller", "--noconfirm",
                "--distpath", str(output), "--workpath", work,
                str(project_root / "vocabulary.spec"),
            ],
            cwd=project_root,
            check=True,
        )

    if not (output / "VocabularyServer.exe").is_file():
        raise FileNotFoundError("PyInstaller did not create VocabularyServer.exe")
    for name in (*REQUIRED_DATABASES, *OPTIONAL_DATABASES):
        source = project_root / name
        if source.is_file():
            _snapshot_database(source, output / name)
    for name in OPTIONAL_FILES:
        source = project_root / name
        if source.is_file():
            shutil.copy2(source, output / name)
    shutil.copytree(media, output / "media", ignore=_ignore_private_media)


def main() -> None:
    project_root = Path(__file__).resolve().parent
    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    output = project_root / "dist" / f"VocabularyBuilder-{timestamp}"
    build_distribution(project_root, output)
    print(f"Executable: {output / 'VocabularyServer.exe'}")
    print("The output contains copies of vocabulary data and media; keep it private.")


if __name__ == "__main__":
    main()
