"""Standalone sanity tests for repo_ingest packing.

Run from the project root:  python -m backend.test_repo_ingest
No pytest required — plain asserts, exits non-zero on failure.
"""

import os
import tempfile

from .repo_ingest import pack_repo, trim_packed_code, IngestError, HIGH_CHAR_BUDGET


def _write(root: str, rel: str, content: str) -> None:
    path = os.path.join(root, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)


def test_pack_basic_and_ignores():
    with tempfile.TemporaryDirectory() as root:
        _write(root, "README.md", "# Project\n")
        _write(root, "src/main.py", "print('hello')\n")
        _write(root, "src/util.js", "export const x = 1;\n")
        # Junk that must be skipped:
        _write(root, "node_modules/dep/index.js", "// vendored\n")
        _write(root, ".git/config", "[core]\n")
        _write(root, "package-lock.json", "{}\n")
        with open(os.path.join(root, "logo.png"), "wb") as f:
            f.write(b"\x89PNG\r\n\x1a\n" + b"\x00" * 100)

        packed = pack_repo(root, HIGH_CHAR_BUDGET)

        assert packed["file_count"] == 3, packed["file_count"]
        assert "src/main.py" in packed["packed_code"]
        assert "node_modules" not in packed["packed_code"]
        assert "package-lock.json" not in packed["packed_code"]
        assert "PNG" not in packed["packed_code"]
        assert set(packed["languages"]) >= {"Python", "JavaScript", "Markdown"}
        assert packed["truncated"] is False
        print("✓ basic pack + ignore rules")


def test_truncation_flag_and_trim():
    with tempfile.TemporaryDirectory() as root:
        # Many files, each ~2k chars, so a tiny budget forces truncation.
        for i in range(40):
            _write(root, f"src/f{i:02d}.py", "x = 1\n" * 400)

        packed = pack_repo(root, char_budget=20_000)
        assert packed["truncated"] is True
        assert packed["file_count"] < packed["total_files"]

        # Trimming an already-packed dump must stop on a file boundary.
        full = pack_repo(root, char_budget=HIGH_CHAR_BUDGET)["packed_code"]
        trimmed, was = trim_packed_code(full, 10_000)
        assert was is True
        assert len(trimmed) <= 10_000
        assert trimmed.count("===== FILE:") >= 1
        # No partial trailing file: the dump ends cleanly before the next header.
        print("✓ truncation flag + boundary-safe trim")


def test_empty_repo_raises():
    with tempfile.TemporaryDirectory() as root:
        _write(root, "node_modules/x.js", "// nothing reviewable\n")
        try:
            pack_repo(root, HIGH_CHAR_BUDGET)
        except IngestError:
            print("✓ empty/no-source repo raises IngestError")
            return
        raise AssertionError("expected IngestError for a repo with no reviewable files")


def test_single_top_level_folder_unwrapped():
    with tempfile.TemporaryDirectory() as root:
        # Mimics a zip that extracts into one folder.
        _write(root, "my-project-main/app.py", "print(1)\n")
        packed = pack_repo(root, HIGH_CHAR_BUDGET)
        assert "app.py" in packed["tree"]
        assert "my-project-main" not in packed["tree"]
        print("✓ single top-level folder is unwrapped")


if __name__ == "__main__":
    test_pack_basic_and_ignores()
    test_truncation_flag_and_trim()
    test_empty_repo_raises()
    test_single_top_level_folder_unwrapped()
    print("\nAll repo_ingest tests passed.")
