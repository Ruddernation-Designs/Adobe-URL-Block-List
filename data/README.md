# Editing the canonical blocklist data (beginner guide)

The file `domains.json` in this folder is the **master list**. It is the source of truth used to generate the root-level `hosts`, `dnsmasq` and `pihole.txt` files, plus the copies in `generated/`.

**Important:** Make your changes in `domains.json`, not in the generated output files. Generated files are overwritten whenever the list is rebuilt.

## Recommended: add a record with the list manager

For most users, adding a record with the command line is easier and safer than editing JSON by hand.

From the repository folder:

- Windows: `py -3 lists.py --add domain-to-block.example`
- macOS/Linux: `python3 lists.py --add domain-to-block.example`

Replace the example with a domain you have checked. The command validates it, avoids adding an existing record twice, updates `domains.json` and regenerates the supported output files.

## Edit an existing record

1. Make a backup copy of `domains.json`.
2. Open it in a plain-text editor.
3. Search for the hostname or IP address in the `value` field.
4. Change only the field you intend to change.
5. Save the file as UTF-8, keeping the JSON structure valid.
6. From the repository's top-level folder, regenerate the output files:

```console
python generate.py --write-legacy
```

On Windows, use `py -3 generate.py --write-legacy` if required. On macOS/Linux, use `python3 generate.py --write-legacy`.

To temporarily stop blocking a record, set `"enabled": false`. To enable it again, set `"enabled": true`. The record remains in the master list while disabled.

## Record fields

Each record is a JSON object. A typical domain record looks like this:

```json
{
  "value": "telemetry.example.com",
  "type": "domain",
  "category": "unclassified",
  "enabled": true,
  "formats": [
    "hosts",
    "dnsmasq",
    "pihole"
  ],
  "source": "manually reviewed",
  "protected": false
}
```

Use these fields:

| Field | Meaning |
|---|---|
| `value` | The DNS hostname or IP address. |
| `type` | Use `domain` for a hostname or `ip` for an IP address. |
| `category` | One of the categories listed below. If unsure, use `unclassified`. |
| `enabled` | `true` includes the record in generated output; `false` keeps it in the source but does not generate it. |
| `formats` | The output formats that should contain this record. |
| `source` | A short note explaining where the record came from or how it was verified. |
| `protected` | Keep `true` for reviewed licensing, activation or authentication endpoints that must remain in category-filtered builds by default. Do not change this flag casually. |

Allowed categories are:

- `telemetry`
- `analytics`
- `advertising`
- `licensing`
- `activation`
- `authentication`
- `updates`
- `unclassified`

Allowed output format names are `hosts`, `dnsmasq` and `pihole`. Domain records can be emitted to all three formats. Standalone IP records are supported in the Pi-hole format; hosts and dnsmasq require a hostname-to-address mapping.

## Add a record by hand

If you need to add a record manually:

1. Copy an existing record object in `domains.json`.
2. Paste it as a new item inside the `records` array.
3. Change `value`, `type`, `category` and `source` to the correct values.
4. Check commas between objects. Do not put a comma after the final object.
5. Ensure the record is not already present.
6. Regenerate the files with `python generate.py --write-legacy` (or the platform-specific Python command above).

Do not invent a category for an endpoint whose purpose you cannot confirm. Leave it as `unclassified` until it has been reviewed.

## Remove a record

For a reversible change, set `"enabled": false` and regenerate the files. To remove it permanently, delete the complete object from the `records` array, taking care not to remove the comma needed between the neighbouring objects.

## Validate after editing

Run these commands from the repository's top-level folder:

```console
python lists.py --validate --check --stats
python generate.py --check
```

Use `py -3` instead of `python` on Windows if needed, or `python3` on macOS/Linux.

If you manually edited `domains.json`, the expected order is:

1. `python generate.py --write-legacy`
2. `python lists.py --validate --check --stats`
3. `python generate.py --check`

The final check should report that generated files are up to date.

## Category filtering and protected services

Categories describe the intended grouping; they are not a guarantee of every function a hostname may serve. Unknown-purpose records should remain `unclassified`.

Licensing, activation and authentication endpoints are protected during category-filtered builds by default. The explicit `--allow-protected-exclusions` option can override that protection; doing so may prevent Adobe applications from signing in, activating or checking a licence. Do not use that override unless you understand the consequences.

## Migration notes

`migration-report.json` records the initial import counts and any legacy entries that could not be parsed. `hosts-header.txt` preserves the original hosts-file explanatory header.
