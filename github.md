# Git and Git LFS repair

## What happened

GitHub rejected the push because two committed files exceeded its 100 MiB
regular Git file limit:

- `master_word.pdf`: about 110.3 MiB.
- `media\1119.mp4`: about 103.6 MiB.

The Git repository was also rooted at the Desktop, so its history included
unrelated projects. Renaming a cloned folder does not itself require
reinitializing Git; the issue was the repository root.

## How it was repaired

1. Checked the repository root, working-tree changes, commit history, and
   large files. The project had one commit in the Desktop repository.
2. With approval, migrated the two files to Git LFS in an isolated local
   copy. The migration was limited to the commit containing the files.
3. Created a new, project-only initial commit from the existing project
   snapshot, including LFS pointers and `.gitattributes`. Unrelated Desktop
   history was not included.
4. Initialized a separate repository in the project folder, configured its
   existing GitHub remote, and installed Git LFS locally. Copied and verified
   the two LFS objects. The Desktop repository's history and index were left
   intact, and the uncommitted widget change was preserved.
5. Verified the new repository and LFS cache locally. The repository was
   subsequently uploaded.

The project now has a **new history**; it is not a continuation of the
Desktop-wide history. Its `.gitattributes` tracks the two large filenames
with LFS. The `1119.mp4` pattern applies to that filename in any directory.

## Useful checks

Run these commands from the project directory:

```powershell
git rev-parse --show-toplevel
git status --short --branch
git lfs ls-files --size
git lfs fsck --objects HEAD
git check-ignore -v .env
```

The first command should show the project folder, not its parent. The LFS
commands list the tracked files and check their local objects. The last
command confirms that `.env` is ignored.

## Before repeating this repair

- Back up the repository and inspect both staged and unstaged changes.
  Migration can overwrite a dirty working tree.
- `git lfs track` or adding `.gitignore` rules **does not remove large blobs
  from existing commits**. Converting committed files requires rewriting
  history, preferably in an isolated copy, and verifying the result.
- Never force-push rewritten history without checking the remote and getting
  approval from anyone who relies on it. A new project-only history may not
  be compatible with an existing remote branch.
- Review tracked databases, media, and other potentially private files before
  publishing. Ignoring a file does not remove copies already in Git history.
- LFS objects must be available locally and uploaded as well as the Git
  commits. Check the repository's LFS storage and bandwidth allowances.
