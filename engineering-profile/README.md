# Software Engineering Copilot 2.0

A portable, tool-neutral engineering profile for Codex and compatible agents, GitHub Copilot, Cursor, Claude Code, Windsurf and Gemini CLI. It combines shared project instructions with a read-only project detector and engineering health report.

## Install in a project

From this repository, preview the changes first:

```bash
python engineering-profile/install.py /path/to/your/project --dry-run
```

Then install:

```bash
python engineering-profile/install.py /path/to/your/project
```

The installer creates missing files only. It does not overwrite existing instructions unless you deliberately pass `--force`.

## Run the project health check

After installation, run this from the target project:

```bash
python .engineering-profile/doctor.py .
```

For machine-readable output:

```bash
python .engineering-profile/doctor.py . --json
```

The checker detects common language and framework markers, gives language-specific engineering guidance, finds test configuration, AI-agent instruction files, CI configuration and dependency lockfiles, and recommends relevant test and dependency-security checks for detected stacks.

### Safety and limitations

- The checker is read-only and uses Python's standard library. It does not execute project code, install dependencies, invoke shell commands, make network requests or modify files.
- It reads a limited set of known metadata files (such as `package.json`, `pyproject.toml` and requirements files) to identify project tooling.
- It never reads `.env` file contents. If an environment file is present, it asks you to review whether real secrets are excluded from version control.
- Detection is heuristic and root-directory focused. Monorepos, unusual layouts and generated projects may need manual review.
- This is an engineering health aid, not a complete security audit, dependency scanner or proof that a repository is free of secrets.
- Recommended checks are suggestions; the checker does not run them.

## Installed instruction files

| Environment | Installed file |
|---|---|
| Codex and compatible agents | `AGENTS.md` |
| GitHub Copilot | `.github/copilot-instructions.md` |
| Cursor | `.cursor/rules/software-engineering.mdc` |
| Claude Code | `CLAUDE.md` |
| Windsurf | `.windsurf/rules/software-engineering.md` |
| Gemini CLI | `GEMINI.md` |
| Shared project health checker | `.engineering-profile/doctor.py` |

The tool-specific adapters refer back to `AGENTS.md` as the common standard. Keep domain-specific architecture, commands, source-of-truth rules and compatibility constraints in each project's own instructions.

## Development and tests

Run the profile's standalone tests with:

```bash
python -m unittest discover -s engineering-profile/tests -v
```

The profile is deliberately project-scoped. It does not change editor-wide settings or install itself globally. Most coding tools discover instructions from the project they open.
