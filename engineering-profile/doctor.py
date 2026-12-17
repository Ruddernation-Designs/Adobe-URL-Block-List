#!/usr/bin/env python3
"""Read-only project detector and engineering health report (Python 3.9+)."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Set

LANGUAGE_MARKERS = {
    "Python": {"pyproject.toml", "setup.py", "setup.cfg", "requirements.txt"},
    "JavaScript": {"package.json", "jsconfig.json"},
    "TypeScript": {"tsconfig.json"},
    "Go": {"go.mod"},
    "Rust": {"Cargo.toml"},
    "Java": {"pom.xml", "build.gradle"},
    "C#/.NET": {"*.csproj", "*.sln"},
    "Ruby": {"Gemfile"},
    "PHP": {"composer.json"},
    "Swift": {"Package.swift"},
    "Kotlin": {"settings.gradle.kts", "build.gradle.kts", "*.kt", "*.kts"},
}

INSTRUCTION_PATHS = (
    "AGENTS.md", "CLAUDE.md", "GEMINI.md", ".github/copilot-instructions.md",
    ".cursor/rules", ".windsurf/rules", ".claude", ".github/instructions",
)
CI_PATHS = (
    ".github/workflows", ".gitlab-ci.yml", "Jenkinsfile",
    ".circleci/config.yml", "azure-pipelines.yml",
)


def _root_files(root: Path) -> Set[str]:
    try:
        return {p.name for p in root.iterdir() if p.is_file()}
    except OSError:
        return set()


def _has_glob(root: Path, pattern: str) -> bool:
    try:
        return any(p.is_file() for p in root.glob(pattern))
    except OSError:
        return False


def _exists(root: Path, relative: str) -> bool:
    return (root / relative).exists()


def _read_package_json(path: Path) -> Dict[str, object]:
    try:
        if path.stat().st_size > 1_000_000:
            return {}
        value = json.loads(path.read_text(encoding="utf-8"))
        return value if isinstance(value, dict) else {}
    except (OSError, UnicodeError, json.JSONDecodeError):
        return {}


def inspect_project(project: Path) -> Dict[str, object]:
    """Inspect known project metadata and paths; never execute project code."""
    root = project.expanduser().resolve()
    if not root.is_dir():
        raise ValueError("Project path must be an existing directory")

    files = _root_files(root)
    languages: List[str] = []
    for language, markers in LANGUAGE_MARKERS.items():
        if any(
            ("*" in marker and _has_glob(root, marker)) or marker in files
            for marker in markers
        ):
            languages.append(language)

    frameworks: List[str] = []
    package = _read_package_json(root / "package.json")
    package_names: Set[str] = set()
    for section in ("dependencies", "devDependencies", "peerDependencies"):
        values = package.get(section, {})
        if isinstance(values, dict):
            package_names.update(str(name) for name in values)
    js_frameworks = {
        "Next.js": "next", "React": "react", "Vue": "vue", "Nuxt": "nuxt",
        "Svelte": "svelte", "Angular": "@angular/core", "Express": "express",
        "Vite": "vite", "Vitest": "vitest", "Jest": "jest",
        "Playwright": "@playwright/test", "Cypress": "cypress",
    }
    frameworks.extend(
        name for name, package_name in js_frameworks.items()
        if package_name in package_names
    )

    python_metadata = ""
    for name in ("pyproject.toml", "requirements.txt", "requirements-dev.txt", "Pipfile"):
        path = root / name
        try:
            if path.is_file() and path.stat().st_size <= 1_000_000:
                python_metadata += "\n" + path.read_text(
                    encoding="utf-8", errors="replace"
                ).lower()
        except OSError:
            pass
    for package_name, label in (
        ("pytest", "pytest"), ("django", "Django"),
        ("fastapi", "FastAPI"), ("flask", "Flask"),
    ):
        if package_name in python_metadata and label not in frameworks:
            frameworks.append(label)

    tests_present = any(_exists(root, p) for p in ("tests", "test", "spec")) or any(
        _has_glob(root, pattern)
        for pattern in (
            "test_*.py", "*_test.py", "*.test.js", "*.test.ts",
            "*.spec.js", "*.spec.ts",
        )
    )
    test_configs = [
        p for p in (
            "pytest.ini", "tox.ini", "jest.config.js", "jest.config.ts",
            "vitest.config.js", "vitest.config.ts", "playwright.config.ts",
            "cypress.config.js",
        ) if _exists(root, p)
    ]
    scripts = package.get("scripts", {})
    if isinstance(scripts, dict) and "test" in scripts:
        test_configs.append("package.json:scripts.test")
    if "pyproject.toml" in files:
        try:
            if "[tool.pytest" in (root / "pyproject.toml").read_text(
                encoding="utf-8", errors="replace"
            ):
                test_configs.append("pyproject.toml:[tool.pytest]")
        except OSError:
            pass

    instructions = [p for p in INSTRUCTION_PATHS if _exists(root, p)]
    ci = [p for p in CI_PATHS if _exists(root, p)]
    lockfiles = [
        p for p in (
            "poetry.lock", "uv.lock", "Pipfile.lock", "package-lock.json",
            "pnpm-lock.yaml", "yarn.lock", "Cargo.lock", "go.sum",
            "Gemfile.lock", "composer.lock",
        ) if _exists(root, p)
    ]

    recommendations: List[str] = []
    if "Python" in languages:
        recommendations.extend((
            "python -m pytest -q (if pytest is configured)",
            "python -m compileall -q . (syntax smoke check)",
        ))
        if any(_exists(root, p) for p in (
            "pyproject.toml", "requirements.txt", "requirements-dev.txt"
        )):
            recommendations.append(
                "Consider a dependency vulnerability audit (for example, pip-audit)"
            )
    if "JavaScript" in languages or "TypeScript" in languages:
        if "package.json:scripts.test" in test_configs:
            recommendations.append("npm test (or the package manager's equivalent)")
        else:
            recommendations.append("Add or document a test script in package.json")
        if any(_exists(root, p) for p in (
            "package-lock.json", "pnpm-lock.yaml", "yarn.lock"
        )):
            recommendations.append(
                "Use the lockfile-aware install command in CI and review dependency audit output"
            )
    if "Go" in languages:
        recommendations.extend(("go test ./...", "go vet ./..."))
    if "Rust" in languages:
        recommendations.extend((
            "cargo test", "cargo clippy --all-targets --all-features"
        ))
    if "Java" in languages:
        recommendations.append("Run the repository's Maven or Gradle test task")
    if "C#/.NET" in languages:
        recommendations.append("dotnet test")
    if "Ruby" in languages:
        recommendations.append(
            "Run the project's configured Ruby test task (for example, bundle exec rspec)"
        )
    if "PHP" in languages:
        recommendations.append(
            "Run the project's configured Composer/PHPUnit test task"
        )
    if not tests_present and not test_configs:
        recommendations.append(
            "No test directory or common test configuration detected; add a focused test suite"
        )
    if not ci:
        recommendations.append(
            "No common CI configuration detected; consider running checks automatically on pull requests"
        )
    if not instructions:
        recommendations.append(
            "No common AI-agent instruction file detected; add AGENTS.md as the shared project guidance"
        )

    findings: List[Dict[str, str]] = []
    env_files = sorted(
        p.name for p in root.glob(".env*")
        if p.is_file() and p.name not in {
            ".env.example", ".env.sample", ".env.template"
        }
    )
    if env_files:
        findings.append({
            "severity": "review",
            "id": "environment-files-present",
            "message": (
                "Environment file(s) present: " + ", ".join(env_files)
                + ". Confirm real secrets are ignored by version control; "
                "file contents were not read."
            ),
        })
    private_key_files = sorted(
        p.name for pattern in ("*.pem", "*.key", "id_rsa", "id_ed25519")
        for p in root.glob(pattern) if p.is_file()
    )
    if private_key_files:
        findings.append({
            "severity": "review",
            "id": "private-key-files-present",
            "message": (
                "Potential private-key file(s) present: "
                + ", ".join(private_key_files)
                + ". Confirm these are test fixtures or excluded from version control; "
                "file contents were not read."
            ),
        })
    if not lockfiles and (
        "Python" in languages or "JavaScript" in languages or "TypeScript" in languages
    ):
        findings.append({
            "severity": "info",
            "id": "no-lockfile-detected",
            "message": (
                "No common dependency lockfile detected; reproducible dependency "
                "installs may need attention."
            ),
        })

    return {
        "project": root.name,
        "path": str(root),
        "languages": languages,
        "frameworks": frameworks,
        "test_signals": {
            "tests_present": tests_present,
            "configurations": test_configs,
        },
        "ai_instruction_files": instructions,
        "ci_configurations": ci,
        "dependency_lockfiles": lockfiles,
        "security_hygiene_findings": findings,
        "recommended_checks": recommendations,
        "limitations": [
            "Read-only metadata and path inspection; no project code or shell commands were executed.",
            "This is a lightweight heuristic report, not a complete security audit or proof that secrets are tracked.",
            "Recommended commands are suggestions and have not been run.",
        ],
    }


def render_report(report: Dict[str, object]) -> str:
    lines = ["Software Engineering Copilot — Project Health", "=" * 48]
    lines.append("Project: " + str(report["project"]))
    lines.append("Languages: " + (", ".join(report["languages"]) or "Not detected"))
    lines.append("Frameworks: " + (", ".join(report["frameworks"]) or "Not detected"))
    tests = report["test_signals"]
    has_tests = bool(tests["tests_present"] or tests["configurations"])
    lines.append("Tests: " + (
        "signals detected" if has_tests else "No common test signals detected"
    ))
    lines.append("AI instructions: " + (
        ", ".join(report["ai_instruction_files"]) or "None detected"
    ))
    lines.append("CI: " + (", ".join(report["ci_configurations"]) or "None detected"))
    lines.append("\nSecurity / hygiene review:")
    findings = report["security_hygiene_findings"]
    if findings:
        lines.extend(
            "- [" + item["severity"].upper() + "] " + item["message"]
            for item in findings
        )
    else:
        lines.append("- No heuristic findings from the checks performed.")
    lines.append("\nRecommended checks (not executed):")
    recommendations = report["recommended_checks"]
    if recommendations:
        lines.extend("- " + item for item in recommendations)
    else:
        lines.append("- No additional recommendations from detected markers.")
    lines.append("\nLimitations:")
    lines.extend("- " + item for item in report["limitations"])
    return "\n".join(lines)


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Inspect a project and recommend engineering checks without "
            "executing its code."
        )
    )
    parser.add_argument(
        "project", nargs="?", type=Path, default=Path.cwd(),
        help="Project directory (default: current directory)",
    )
    parser.add_argument("--json", action="store_true", help="Print the report as JSON")
    args = parser.parse_args(argv)
    try:
        report = inspect_project(args.project)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(report, indent=2) if args.json else render_report(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
