"""Install the skill for Claude Code and Codex. Existing copies are only replaced with --force.

    python install.py                      # both, for the current user
    python install.py --target codex
    python install.py --project path/to/repo   # into that repository instead
"""
from __future__ import annotations

import argparse
import os
import shutil
from pathlib import Path

NAME = "media-automation-builder"
SOURCE = Path(__file__).resolve().parent / "skill" / NAME


def destinations(target: str, project: Path | None) -> list[Path]:
    claude_home = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")
    codex_home = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
    roots = {"claude": project / ".claude" / "skills" if project else claude_home / "skills",
             "codex": project / ".agents" / "skills" if project else codex_home / "skills"}
    return [roots[t] / NAME for t in (roots if target == "both" else [target])]


def install(dest: Path, force: bool) -> str:
    if dest.exists():
        if not force:
            return f"skipped   {dest} (exists; use --force to replace it)"
        if not (dest / "SKILL.md").is_file():
            return f"skipped   {dest} (not a copy of this skill)"
        shutil.rmtree(dest)
    shutil.copytree(SOURCE, dest, ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".pytest_cache"))
    return f"installed {dest}"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--target", choices=["both", "claude", "codex"], default="both")
    ap.add_argument("--project", type=Path)
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    for d in destinations(a.target, a.project):
        print(install(d, a.force))
    print("Start a new session, then describe the images or videos you need.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
