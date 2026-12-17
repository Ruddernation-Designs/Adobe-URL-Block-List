# Canonical blocklist data

`domains.json` is the source of truth for the generated blocklists.

Each item in `records` has:

- `value`: a DNS hostname or IP address.
- `type`: `domain` or `ip`.
- `category`: currently `legacy`; categories will be refined in a later migration.
- `enabled`: whether the record should be emitted.
- `formats`: one or more of `hosts`, `dnsmasq`, and `pihole`.
- `source`: migration provenance or the command that added it.

Standalone IP addresses are only emitted to Pi-hole, because they cannot be
represented as hostname-to-address mappings in a hosts file or dnsmasq domain
block. Domain format membership is preserved from the original files.

`migration-report.json` records the initial import counts and any legacy
entries that could not be parsed. `hosts-header.txt` preserves the original
hosts-file explanatory header for generated hosts output.

Edit this JSON file (or use `python lists.py --add ...`) and run
`python generate.py` to refresh the generated outputs. Use
`python generate.py --write-legacy` to also refresh the root-level files used
by the existing installers.
