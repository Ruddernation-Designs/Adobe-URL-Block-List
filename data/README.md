# Canonical blocklist data

`domains.json` is the source of truth for generated blocklists.

Each record contains:

- `value`: a DNS hostname or IP address.
- `type`: `domain` or `ip`.
- `category`: telemetry, analytics, advertising, licensing, activation, authentication, updates, or unclassified.
- `enabled`: whether the record is emitted.
- `protected`: whether category filters must retain this record by default.
- `formats`: one or more of `hosts`, `dnsmasq`, and `pihole`.
- `source`: migration provenance or the command that added it.

## Category policy

Categories are descriptive groups, not guarantees about every function a hostname
may serve. Classification uses conservative domain-pattern matches. Records
whose role is unclear remain `unclassified`; do not infer a service's purpose
from a random hostname or remove it based only on its name.

Licensing, activation and authentication endpoints are marked
`protected: true`. They remain in generated output even when category filters
are used. This protection can only be overridden with the explicit
`--allow-protected-exclusions` option. The `updates` category is reserved for
future reviewed entries; no endpoint is assigned to it automatically.

## Optional category builds

The default generation command preserves the full list:

```console
python generate.py
```

Generate only a category (protected services are retained):

```console
python generate.py --include-category telemetry --output-dir generated/telemetry
```

Exclude a category:

```console
python generate.py --exclude-category advertising --output-dir generated/no-advertising
```

To intentionally exclude protected services as well, add
`--allow-protected-exclusions`. Use that override carefully: blocking licensing,
activation or sign-in services can prevent Adobe applications from working.

Standalone IP addresses are only emitted to Pi-hole, because they cannot be
represented as hostname-to-address mappings in hosts or dnsmasq domain records.
The original format membership of each migrated record is preserved.

`migration-report.json` records the initial import counts and any legacy
entries that could not be parsed. `hosts-header.txt` preserves the original
hosts-file explanatory header.

Use `python generate.py --write-legacy` to refresh the root-level compatibility
files used by the existing installers.
