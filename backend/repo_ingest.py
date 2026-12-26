"""Repository ingestion + packing for the Code Review feature.

Two entry points produce a working directory of source files:
- `clone_repo(git_url)` — shallow `git clone --depth 1` of a PUBLIC repo. The
  URL host is allowlisted (github/gitlab/bitbucket) and credential prompts are
  disabled, which keeps this from being a general-purpose SSRF fetcher.
- `extract_zip(data)` — unzip an uploaded archive (zip-slip safe).

`pack_repo(root, char_budget)` then walks the tree, skips junk/binaries, and
concatenates the most important files (shallowest first) into a single string
under a character budget — the "long-context whole-repo dump" the council
reviews. It returns the packed code, an ASCII file tree, and ingest stats.

Everything here is provider-agnostic plumbing; the council prompting lives in
`code_review.py`.
"""

from __future__ import annotations

import asyncio
import os
import shutil
import tempfile
import zipfile
from io import BytesIO
from urllib.parse import urlsplit

# ─── Limits ──────────────────────────────────────────────────────────────────
MAX_UPLOAD_BYTES = 50 * 1024 * 1024   # 50 MB zip cap (pre-extract safety net)
MAX_EXTRACTED_BYTES = 300 * 1024 * 1024  # refuse zip bombs
MAX_FILE_BYTES = 400 * 1024           # skip individual files > 400 KB (usually generated/minified)
CLONE_TIMEOUT_SECONDS = 90

# Char budgets per capability level. Ingest always packs at the HIGH budget; the
# run step trims down to the selected level (see code_review.CAPABILITY_LEVELS),
# so a repo is only fetched/packed once.
HIGH_CHAR_BUDGET = 600_000   # ~150k tokens — fits 200k+ context models
MEDIUM_CHAR_BUDGET = 300_000
LOW_CHAR_BUDGET = 120_000

# Hosts we'll clone from. Keeps server-side clone from reaching internal/metadata
# endpoints (basic SSRF guard) while covering the mainstream public forges.
ALLOWED_GIT_HOSTS = {
    "github.com", "www.github.com",
    "gitlab.com", "www.gitlab.com",
    "bitbucket.org", "www.bitbucket.org",
}

# Directories never worth reviewing — dependencies, VCS internals, build output.
IGNORE_DIRS = {
    ".git", ".hg", ".svn", "node_modules", "bower_components", "vendor",
    "dist", "build", "out", "target", ".next", ".nuxt", ".output",
    "__pycache__", ".venv", "venv", "env", ".env", ".mypy_cache",
    ".pytest_cache", ".gradle", ".idea", ".vscode", "coverage",
    ".terraform", "Pods", ".dart_tool", "DerivedData", ".cache",
}

# Skip lockfiles and other high-noise / low-signal files.
IGNORE_FILENAMES = {
    "package-lock.json", "yarn.lock", "pnpm-lock.yaml", "poetry.lock",
    "Cargo.lock", "composer.lock", "Gemfile.lock", "go.sum",
    "Pipfile.lock", "bun.lockb", ".ds_store",
}

# Binary / non-source extensions to skip entirely.
BINARY_EXTS = {
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".ico", ".svg",
    ".pdf", ".zip", ".gz", ".tar", ".rar", ".7z", ".mp4", ".mov", ".avi",
    ".mp3", ".wav", ".flac", ".ttf", ".otf", ".woff", ".woff2", ".eot",
    ".exe", ".dll", ".so", ".dylib", ".bin", ".class", ".jar", ".wasm",
    ".pyc", ".pyo", ".o", ".a", ".lib", ".obj", ".pdb", ".db", ".sqlite",
}

# Extension → human language name (for the ingest summary).
LANGUAGE_BY_EXT = {
    ".py": "Python", ".js": "JavaScript", ".jsx": "JavaScript", ".mjs": "JavaScript",
    ".ts": "TypeScript", ".tsx": "TypeScript", ".java": "Java", ".kt": "Kotlin",
    ".go": "Go", ".rs": "Rust", ".rb": "Ruby", ".php": "PHP", ".c": "C",
    ".h": "C/C++", ".cpp": "C++", ".cc": "C++", ".hpp": "C++", ".cs": "C#",
    ".swift": "Swift", ".m": "Objective-C", ".scala": "Scala", ".dart": "Dart",
    ".sh": "Shell", ".bash": "Shell", ".sql": "SQL", ".html": "HTML",
    ".css": "CSS", ".scss": "SCSS", ".vue": "Vue", ".svelte": "Svelte",
    ".yml": "YAML", ".yaml": "YAML", ".json": "JSON", ".toml": "TOML",
    ".md": "Markdown", ".tf": "Terraform", ".ex": "Elixir", ".exs": "Elixir",
    ".clj": "Clojure", ".r": "R", ".lua": "Lua", ".pl": "Perl",
}


class IngestError(Exception):
    """Raised for user-correctable ingest problems (bad URL, empty repo, etc.)."""


def _ext(name: str) -> str:
    i = name.rfind(".")
    return name[i:].lower() if i >= 0 else ""


# ─── Sources ─────────────────────────────────────────────────────────────────
async def clone_repo(git_url: str, token: str | None = None) -> str:
    """Shallow-clone a repo into a fresh temp dir; returns the path.

    When `token` is given it's injected as HTTP basic auth so PRIVATE repos can
    be cloned (used by the GitHub OAuth connect). The token is never logged: any
    git stderr is scrubbed before it reaches an error message.

    Caller owns the returned directory and must `cleanup(path)` it.
    """
    url = (git_url or "").strip()
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https"):
        raise IngestError("Repository URL must start with https://")
    host = (parts.hostname or "").lower()
    if host not in ALLOWED_GIT_HOSTS:
        raise IngestError(
            "For now we can only clone repos from GitHub, GitLab, or Bitbucket."
        )

    clone_url = url
    if token:
        # x-access-token is GitHub's convention; GitLab/Bitbucket accept it as
        # the username with the token as a throwaway too.
        clone_url = urlunsplit((parts.scheme, f"x-access-token:{token}@{parts.netloc}", parts.path, "", ""))

    tmp = tempfile.mkdtemp(prefix="llmc_repo_")
    # GIT_TERMINAL_PROMPT=0 makes auth failures fail fast instead of hanging on
    # a credential prompt.
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "never"}
    try:
        proc = await asyncio.create_subprocess_exec(
            "git", "clone", "--depth", "1", "--single-branch", clone_url, tmp,
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE, env=env,
        )
        try:
            _, stderr = await asyncio.wait_for(proc.communicate(), timeout=CLONE_TIMEOUT_SECONDS)
        except asyncio.TimeoutError:
            proc.kill()
            raise IngestError("Cloning the repository timed out. Is it very large?")
        if proc.returncode != 0:
            cleanup(tmp)
            raw = (stderr or b"").decode("utf-8", "replace")
            if token:
                raw = raw.replace(token, "***")
            detail = raw.strip().splitlines()
            hint = detail[-1] if detail else "clone failed"
            access = "Is it public?" if not token else "Check you still have access."
            raise IngestError(f"Could not clone the repository ({hint}). {access}")
        return tmp
    except FileNotFoundError:
        cleanup(tmp)
        raise IngestError("git is not available on the server.")


def extract_zip(data: bytes) -> str:
    """Extract an uploaded zip into a fresh temp dir (zip-slip safe)."""
    if len(data) > MAX_UPLOAD_BYTES:
        raise IngestError(f"Archive too large: {len(data) // (1024*1024)} MB (limit 50 MB).")

    tmp = tempfile.mkdtemp(prefix="llmc_repo_")
    try:
        with zipfile.ZipFile(BytesIO(data)) as zf:
            total = sum(i.file_size for i in zf.infolist())
            if total > MAX_EXTRACTED_BYTES:
                raise IngestError("Archive expands to too much data; please upload a smaller project.")
            root = os.path.realpath(tmp)
            for info in zf.infolist():
                if info.is_dir():
                    continue
                target = os.path.realpath(os.path.join(tmp, info.filename))
                # Reject any path that escapes the extraction root (zip-slip).
                if not target.startswith(root + os.sep):
                    continue
                os.makedirs(os.path.dirname(target), exist_ok=True)
                with zf.open(info) as src, open(target, "wb") as dst:
                    shutil.copyfileobj(src, dst)
        return tmp
    except zipfile.BadZipFile:
        cleanup(tmp)
        raise IngestError("That file isn't a valid .zip archive.")


def cleanup(path: str) -> None:
    shutil.rmtree(path, ignore_errors=True)


# ─── Packing ─────────────────────────────────────────────────────────────────
def _base_dir(root: str) -> str:
    """Resolve the effective project root.

    A zip often extracts into a single top-level folder (e.g. "my-project-main/");
    descend into it so the tree isn't rooted there. Never unwrap into an ignored
    directory (node_modules, .git, …).
    """
    try:
        entries = [e for e in os.listdir(root) if not e.startswith(".")]
    except OSError:
        return root
    if (
        len(entries) == 1
        and entries[0] not in IGNORE_DIRS
        and os.path.isdir(os.path.join(root, entries[0]))
    ):
        return os.path.join(root, entries[0])
    return root


def _collect_files(root: str) -> list[tuple[str, int]]:
    """Return [(relative_path, size_bytes)] of reviewable files, junk filtered out."""
    base = _base_dir(root)

    collected: list[tuple[str, int]] = []
    for dirpath, dirnames, filenames in os.walk(base):
        dirnames[:] = [d for d in dirnames if d not in IGNORE_DIRS and not d.startswith(".")]
        for fn in filenames:
            if fn.lower() in IGNORE_FILENAMES or fn.startswith("."):
                continue
            if _ext(fn) in BINARY_EXTS:
                continue
            full = os.path.join(dirpath, fn)
            try:
                size = os.path.getsize(full)
            except OSError:
                continue
            if size == 0 or size > MAX_FILE_BYTES:
                continue
            rel = os.path.relpath(full, base)
            collected.append((rel, size))
    return collected


def _render_tree(paths: list[str]) -> str:
    """Render a compact ASCII directory tree from a list of relative paths."""
    tree: dict = {}
    for p in sorted(paths):
        node = tree
        for part in p.split(os.sep):
            node = node.setdefault(part, {})

    lines: list[str] = []

    def walk(node: dict, prefix: str) -> None:
        items = sorted(node.items(), key=lambda kv: (not kv[1], kv[0]))  # dirs first
        for i, (name, child) in enumerate(items):
            last = i == len(items) - 1
            branch = "└── " if last else "├── "
            lines.append(f"{prefix}{branch}{name}")
            if child:
                walk(child, prefix + ("    " if last else "│   "))

    walk(tree, "")
    return "\n".join(lines)


def _read_text(path: str) -> str | None:
    try:
        with open(path, "rb") as f:
            raw = f.read()
    except OSError:
        return None
    if b"\x00" in raw[:4096]:  # crude binary sniff
        return None
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode("latin-1", errors="replace")


def pack_repo(root: str, char_budget: int = HIGH_CHAR_BUDGET) -> dict:
    """Walk `root` and pack source files into one string under `char_budget`.

    Files are included shallowest-first (root configs, top-level source) so the
    most architecturally telling files survive when the budget is tight.

    Returns a dict: tree, packed_code, file_count (packed), total_files,
    total_bytes, languages (top list), truncated (bool), packed_chars.
    """
    base = _base_dir(root)
    all_files = _collect_files(root)
    if not all_files:
        raise IngestError("No reviewable source files were found in the project.")

    total_files = len(all_files)
    total_bytes = sum(s for _, s in all_files)

    # Shallowest first, then alphabetical — keeps the dump readable and
    # front-loads high-signal files.
    ordered = sorted(all_files, key=lambda fs: (fs[0].count(os.sep), fs[0].lower()))

    parts: list[str] = []
    included: list[str] = []
    used = 0
    truncated = False
    for rel, _size in ordered:
        text = _read_text(os.path.join(base, rel))
        if text is None:
            continue
        block = f"\n\n===== FILE: {rel} =====\n{text}"
        if used + len(block) > char_budget:
            truncated = True
            break
        parts.append(block)
        included.append(rel)
        used += len(block)

    if not included:
        raise IngestError("The project's source files are too large to review.")

    # Language breakdown over the packed files.
    lang_counts: dict[str, int] = {}
    for rel in included:
        lang = LANGUAGE_BY_EXT.get(_ext(rel))
        if lang:
            lang_counts[lang] = lang_counts.get(lang, 0) + 1
    languages = [name for name, _ in sorted(lang_counts.items(), key=lambda kv: -kv[1])][:8]

    packed_code = "".join(parts)
    return {
        "tree": _render_tree(included),
        "packed_code": packed_code,
        "file_count": len(included),
        "total_files": total_files,
        "total_bytes": total_bytes,
        "languages": languages,
        "truncated": truncated or len(included) < total_files,
        "packed_chars": len(packed_code),
    }


def trim_packed_code(packed_code: str, char_budget: int) -> tuple[str, bool]:
    """Trim an already-packed dump to a smaller budget on whole-file boundaries.

    Used by the run step so a repo packed once at the HIGH budget can be served
    at Low/Medium without re-cloning. Returns (trimmed, was_trimmed).
    """
    if len(packed_code) <= char_budget:
        return packed_code, False
    marker = "\n\n===== FILE: "
    cut = packed_code.rfind(marker, 0, char_budget)
    if cut <= 0:
        return packed_code[:char_budget], True
    return packed_code[:cut], True
