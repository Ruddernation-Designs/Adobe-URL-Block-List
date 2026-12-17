# Reusable Software Engineering Copilot Profile

A tool-neutral engineering profile with small adapter files for Codex, GitHub Copilot, Cursor, Claude Code, Windsurf and Gemini CLI.

## Install in a project

From the repository root, run:

```bash
python engineering-profile/install.py /path/to/your/project
```

Preview first:

```bash
python engineering-profile/install.py /path/to/your/project --dry-run
```

By default the installer creates only missing instruction files and never overwrites existing project guidance. Use `--force` only when you intentionally want to replace existing files.

## Included adapters

| Environment | Installed file |
|---|---|
| Codex and compatible agents | `AGENTS.md` |
| GitHub Copilot | `.github/copilot-instructions.md` |
| Cursor | `.cursor/rules/software-engineering.mdc` |
| Claude Code | `CLAUDE.md` |
| Windsurf | `.windsurf/rules/software-engineering.md` |
| Gemini CLI | `GEMINI.md` |

The profile is deliberately generic. Keep domain-specific architecture, commands, data rules and compatibility requirements in each project's own instructions. The Adobe repository's root `AGENTS.md` remains project-specific.

## Recommended workflow

1. Install the profile in a new or existing project.
2. Add a short project-specific section to its instructions: purpose, stack, architecture, source of truth, important commands and compatibility constraints.
3. Ask the coding agent to inspect the repository before making changes.
4. Review diffs and run the project's checks before committing.

## Important limitation

This kit does not change editor-wide settings or install itself globally. It supplies consistent, portable instruction files that you can copy into each repository. Most coding tools discover instructions from the project they open.
