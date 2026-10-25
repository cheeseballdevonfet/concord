"""checkout_paths.py - where this checkout ends, and where its venv is.

WORKTREE-GATES-1 (2026-10-26). Claude Code puts a session's git worktree
INSIDE the main checkout, at `.claude/worktrees/<name>/`. Two gate failures
followed from that, and both were the harness's, not the change's:

1. From the MAIN checkout, the tree walks (preship's ASCII and syntax
   scans, the docs gate's dead-pointer and estate checks) went down into
   the worktree and judged its files as the main checkout's own: its copy
   of PROPOSAL.md (the one grandfathered non-ASCII file) read as a NEW
   violation under a path the baseline does not know, and its ledger's
   history paths read as dangling pointers. Every turn-end hook failed on a
   file nobody had touched. A directory that carries its own `.git` (a
   FILE for a linked worktree, a directory for a nested clone) is another
   checkout, and a walk stops there.

2. From a WORKTREE, the behaviour gate and the red proof looked for the
   venv only at `<worktree>/.venv`. The venv is gitignored, so a fresh
   worktree has none, and both gates reported HARNESS SICK. A linked
   worktree shares the main checkout's repository, so it uses the main
   checkout's venv - the interpreter and the packages, never the code: the
   suite still runs the worktree's own `backend/` (manage.py puts its own
   directory first on the path, and the venv installs no project code).

Pure file reads only - no git subprocess - so the tests in
backend/core/tests_harness.py can build both layouts in a temp directory.
"""
import os


def is_other_checkout(path):
    """True when `path` is the root of ANOTHER checkout: it carries its own
    `.git` (a linked worktree's `.git` is a file, a nested clone's is a
    directory). A tree walk prunes it; the walk's own root is never asked."""
    return os.path.exists(os.path.join(path, '.git'))


def main_checkout(root):
    """The main checkout's root when `root` is a linked git worktree, else
    None. A linked worktree's `.git` is a file - 'gitdir: <common>/worktrees/
    <name>' - and that directory's `commondir` names the shared git
    directory (normally '../..'); the main checkout is that directory's
    parent. A submodule's `.git` file points at a directory with no
    `commondir`, so it is not taken for a worktree."""
    dotgit = os.path.join(root, '.git')
    if not os.path.isfile(dotgit):
        return None
    try:
        with open(dotgit, encoding='utf-8') as fh:
            line = fh.read().strip()
    except OSError:
        return None
    if not line.startswith('gitdir:'):
        return None
    gitdir = line[len('gitdir:'):].strip()
    if not os.path.isabs(gitdir):
        gitdir = os.path.join(root, gitdir)
    try:
        with open(os.path.join(gitdir, 'commondir'), encoding='utf-8') as fh:
            common = fh.read().strip()
    except OSError:
        return None
    if not os.path.isabs(common):
        common = os.path.join(gitdir, common)
    common = os.path.normpath(common)
    if os.path.basename(common) != '.git':
        return None          # a bare repository has no checkout to share
    return os.path.dirname(common)


def venv_python(root):
    """The project venv's interpreter for the checkout at `root`.

    Tried in order: `root`'s own venv, then - for a linked worktree - the
    main checkout's. In each, the Windows layout first (local development
    is Windows-native), then the POSIX one (CI-1, s106: a checker must not
    be OS-locked). Returns `root`'s own Windows path when none exists, so
    the callers keep their HARNESS SICK message (a missing venv is a sick
    harness, exit 2 - never a silent pass)."""
    roots = [root]
    main = main_checkout(root)
    if main is not None:
        roots.append(main)
    for base in roots:
        for parts in (('Scripts', 'python.exe'), ('bin', 'python')):
            candidate = os.path.join(base, '.venv', *parts)
            if os.path.exists(candidate):
                return candidate
    return os.path.join(root, '.venv', 'Scripts', 'python.exe')
