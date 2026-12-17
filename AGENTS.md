# Software Engineering Copilot Instructions

## Project purpose

This repository maintains a cross-platform Adobe domain/IP blocklist. Preserve compatibility with the existing Windows, macOS and Linux installer/revert scripts while evolving the Adobe Blocklist 2.0 data and generation workflow.

## Source of truth and generated files

- Treat `data/domains.json` as the canonical source for managed records.
- Treat `generated/hosts`, `generated/dnsmasq` and `generated/pihole.txt` as generated outputs. Do not hand-edit them; update the canonical data or generator and regenerate.
- Root-level `hosts`, `dnsmasq` and `pihole.txt` are retained for backwards compatibility. Refresh them with `python generate.py --write-legacy` only when the change requires it.
- Preserve each record's `value`, `type`, `category`, `enabled`, `protected`, `formats` and provenance semantics.
- Keep unknown-purpose records in `unclassified`. Never guess a category or remove a record based only on its hostname.
- Licensing, activation and authentication endpoints are protected. Do not weaken protection or exclude them without an explicit, documented requirement and deliberate use of the existing override.

## Compatibility and safety

- Preserve the public CLI behavior and legacy command aliases in `lists.py`.
- Preserve the existing file formats, installer markers and apply/revert behavior unless a task explicitly changes them.
- Never run `apply.bat`, `apply.sh`, `revert.bat` or `revert.sh` as part of development verification. They modify the host operating system's hosts file and may require elevated privileges.
- Do not make live system, network, DNS, or privileged changes during tests.
- Avoid adding runtime dependencies unless necessary; explain the reason and compatibility impact first.
- Support Python 3.9 and newer. Keep platform-specific behavior explicit and testable.

## Development workflow

1. Inspect the relevant implementation, tests, generated-file conventions and recent history before changing code.
2. Make the smallest coherent change; preserve existing behavior unless the task explicitly requests otherwise.
3. Add or update regression tests for behavior changes, edge cases and compatibility guarantees.
4. Update documentation when CLI behavior, data schema, generation, or user-facing workflows change.
5. Do not reclassify or delete bulk domain records without evidence and a reviewable rationale.

## Verification

Run the relevant checks after changes, using the repository's Python environment:

```bash
python -m pytest -q
python lists.py --check-duplicates
python generate.py --check
```

For category-generation changes, also smoke-test an isolated output directory, for example:

```bash
python generate.py --exclude-category advertising --output-dir /tmp/adobe-blocklist-filtered
```

If a check cannot be run, state that clearly and explain why. Do not claim tests passed unless they were actually executed.

## Git and change management

- Work on the active feature branch unless the user requests another target. Do not push changes to `master` as part of routine implementation.
- Keep changes focused and reviewable. Do not rewrite unrelated history or force-push.
- Before committing or opening a pull request, summarize changed files, compatibility implications and verification results.
- Do not commit, push, merge, publish a release, or change repository settings unless the user explicitly asks.
