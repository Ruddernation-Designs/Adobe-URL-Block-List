#!/usr/bin/env python3
"""Install portable Software Engineering Copilot instructions into a project."""

from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path
from typing import Optional

PROFILE_DIR = Path(__file__).resolve().parent
def _symlink_in_path(target: Path, relative_destination: str) -> Optional[Path]:
    cursor = target
    for part in Path(relative_destination).parts:
        cursor = cursor / part
        if cursor.is_symlink():
            return cursor
    return None


MAPPINGS = {
    "templates/AGENTS.md": "AGENTS.md",
    "templates/CLAUDE.md": "CLAUDE.md",
    "templates/GEMINI.md": "GEMINI.md",
    "templates/copilot-instructions.md": ".github/copilot-instructions.md",
    "templates/software-engineering.mdc": ".cursor/rules/software-engineering.mdc",
    "templates/windsurf-engineering.md": ".windsurf/rules/software-engineering.md",
    "doctor.py": ".engineering-profile/doctor.py",
}


def install(target: Path, *, force: bool, dry_run: bool) -> int:
    target = target.expanduser().resolve()
    if not target.exists() or not target.is_dir():
        print(f"Target must be an existing directory: {target}", file=sys.stderr)
        return 2

    planned = []
    skipped = []
    for source_name, relative_destination in MAPPINGS.items():
        source = PROFILE_DIR / source_name
        destination = target / relative_destination
        symlink = _symlink_in_path(target, relative_destination)
        if symlink is not None:
            print(f"Refusing to write through symlink: {symlink}", file=sys.stderr)
            return 2
        if not source.is_file():
            print(f"Missing profile template: {source}", file=sys.stderr)
            return 2
        if destination.exists() and not force:
            skipped.append(relative_destination)
        else:
            planned.append((source, destination, relative_destination))

    for source, destination, relative_destination in planned:
        print(f"{'Would install' if dry_run else 'Installing'}: {relative_destination}")
        if not dry_run:
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, destination)

    for relative_destination in skipped:
        print(f"Keeping existing file: {relative_destination}")

    action = "Would install" if dry_run else "Installed"
    print(f"{action} {len(planned)} file(s); kept {len(skipped)} existing file(s).")
    if force and not dry_run and skipped:
        print("Existing profile files were replaced because --force was supplied.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Install the reusable engineering profile into a project."
    )
    parser.add_argument("target", type=Path, help="Existing target project directory")
    parser.add_argument(
        "--force",
        action="store_true",
        help="Replace existing instruction files (use with care)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Show what would be installed without writing files",
    )
    args = parser.parse_args()
    return install(args.target, force=args.force, dry_run=args.dry_run)


if __name__ == "__main__":
    raise SystemExit(main())
