# Vocabulary Builder

## Run the Windows executable

1. Keep `VocabularyServer.exe`, the three `level*_words.db` files, and the
   `media` folder together in a writable folder.
2. Double-click `VocabularyServer.exe`. A console window opens and the app
   starts a local server; your browser should open automatically. If it does
   not, visit <http://localhost:8000>.
3. Keep the console window open while using the app. Press Ctrl+C in the
   console or close the window to stop it.

Python is not required on the computer running the executable. Copy the
**entire output folder**, not just the executable, when moving the app. The
server listens only on this computer.

## Build the executable on Windows

You need Windows, [uv](https://docs.astral.sh/uv/getting-started/installation/),
and Python 3.14 or newer. From PowerShell in the project folder:

```powershell
uv sync --locked
.\.venv\Scripts\python.exe .\build_windows.py
```

The script uses `vocabulary.spec` and PyInstaller to create a one-file
executable. It creates a new timestamped folder under `dist` and prints the
executable's path. It will not overwrite an existing output folder. If a
build fails, an incomplete output folder may remain; inspect it before
removing it or running a new build.

Before building, make sure `level1_words.db`, `level2_words.db`,
`level3_words.db`, and the `media` folder exist in the project folder. If
using Git LFS, obtain the actual files with `git lfs pull` first. The script
copies the media and snapshots the three SQLite databases, plus any existing
optional vocabulary, learned, mailed, and level JSON data files it recognizes.
The databases are copied individually, so stop the app during the build if a
consistent set of changes across files is important.

## Data and privacy

The executable keeps writable data beside itself, not inside the executable.
Changes made in the packaged app affect its copies, not the original project
files. Back up the entire output folder regularly; rebuilding creates another
separate copy and does not merge changes.

The output can contain private words and media. Treat it as private before
sharing or uploading it. The build does **not** copy `subscribers.db`, `.env`,
or `.env.*` files, including those in the media folder. Subscriber data and
SMTP credentials must be configured separately if email features are needed.
The build and distribution folders are ignored by Git.

## Troubleshooting

- **Port 8000 is in use:** start the executable from PowerShell with a different
  port, for example:

  ```powershell
  $env:VOCAB_API_PORT = "8001"
  .\VocabularyServer.exe
  ```

  Open <http://localhost:8001> if the browser does not open automatically.
- **Database or media missing:** keep the copied databases and `media` folder
  alongside the executable, and check that the folder is writable.
- **Build fails:** check the console error, confirm `uv sync --locked` succeeded,
  and verify that the required source files exist. The build script refuses
  linked data paths rather than following them outside the project.