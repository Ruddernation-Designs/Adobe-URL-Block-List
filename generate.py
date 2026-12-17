#!/usr/bin/env python3
"""Generate Adobe blocklist formats from the canonical JSON source."""

from __future__ import annotations

import argparse
import ipaddress
import json
import os
import tempfile
from pathlib import Path
from typing import Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parent
DEFAULT_SOURCE = ROOT / "data" / "domains.json"
DEFAULT_HEADER = ROOT / "data" / "hosts-header.txt"
FORMATS = ("hosts", "dnsmasq", "pihole")
CATEGORIES = ("telemetry", "analytics", "advertising", "licensing", "activation", "authentication", "updates", "unclassified")


class GenerationError(Exception):
    """Raised for invalid source data or failed output operations."""


def _normalise(value: str) -> Tuple[str, str]:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("record must be a non-empty string")
    value = value.strip().rstrip(".")
    try:
        address = ipaddress.ip_address(value)
        return str(address), "ip"
    except ValueError:
        pass
    if len(value) > 253:
        raise ValueError("domain name exceeds 253 characters")
    labels = value.split(".")
    if len(labels) < 2:
        raise ValueError("domain must contain at least two labels")
    for label in labels:
        if (
            not label or len(label) > 63 or not label[0].isalnum()
            or not label[-1].isalnum()
            or any(not (char.isalnum() or char == "-") for char in label)
        ):
            raise ValueError("invalid DNS label")
    return value.lower(), "domain"


def load_records(source: Path, include_categories=None, exclude_categories=None, allow_protected_exclusions=False) -> Dict[str, Tuple[List[str], List[str]]]:
    """Load, validate and split records by output format."""
    try:
        payload = json.loads(source.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise GenerationError("Cannot read source JSON {}: {}".format(source, exc))
    if payload.get("schema_version") != 1:
        raise GenerationError("Unsupported or missing schema_version (expected 1)")
    entries = payload.get("records")
    if not isinstance(entries, list):
        raise GenerationError("Source field 'records' must be a list")

    result = {name: ([], []) for name in FORMATS}
    seen = set()
    for index, entry in enumerate(entries):
        if not isinstance(entry, dict):
            raise GenerationError("Record {} must be an object".format(index))
        if entry.get("enabled", True) is False:
            continue
        category = entry.get("category", "unclassified")
        if category not in CATEGORIES:
            raise GenerationError("Record {} has an unknown category: {}".format(index, category))
        protected = entry.get("protected", False)
        if not isinstance(protected, bool):
            raise GenerationError("Record {} protected flag must be a boolean".format(index))
        try:
            value, kind = _normalise(entry.get("value"))
        except (TypeError, ValueError) as exc:
            raise GenerationError("Invalid record {}: {}".format(index, exc))
        if entry.get("type") != kind:
            raise GenerationError("Record {} has an incorrect type".format(index))
        formats = entry.get("formats")
        if formats is None:
            formats = ["pihole"] if kind == "ip" else ["hosts", "dnsmasq", "pihole"]
        if not isinstance(formats, list) or not formats:
            raise GenerationError("Record {} must specify at least one output format".format(index))
        if any(name not in FORMATS for name in formats):
            raise GenerationError("Record {} contains an unknown output format".format(index))
        key = (kind, value)
        if key in seen:
            raise GenerationError("Duplicate enabled record: {}".format(value))
        seen.add(key)
        if include_categories and category not in include_categories and not (protected and not allow_protected_exclusions):
            continue
        if exclude_categories and category in exclude_categories and not (protected and not allow_protected_exclusions):
            continue
        for name in dict.fromkeys(formats):
            domains, addresses = result[name]
            (domains if kind == "domain" else addresses).append(value)
    return result


def render_outputs(records: Dict[str, Tuple[List[str], List[str]]], header: str = "") -> Dict[str, str]:
    hosts_domains, _ = records["hosts"]
    dns_domains, _ = records["dnsmasq"]
    pihole_domains, pihole_addresses = records["pihole"]

    hosts_lines = [header.rstrip("\r\n")] if header.strip() else []
    hosts_lines.extend("0.0.0.0 {}".format(domain) for domain in hosts_domains)
    hosts = "\n".join(hosts_lines).rstrip() + "\n"

    dnsmasq_blocks = [
        "config domain\n    option name '{}'\n    option ip '0.0.0.0'".format(domain)
        for domain in dns_domains
    ]
    dnsmasq = "\n\n".join(dnsmasq_blocks) + ("\n" if dnsmasq_blocks else "")

    pihole_lines = ["# IP addresses"]
    pihole_lines.extend(pihole_addresses)
    pihole_lines.extend(["", "# Domain names"])
    pihole_lines.extend(pihole_domains)
    pihole = "\n".join(pihole_lines).rstrip() + "\n"
    return {"hosts": hosts, "dnsmasq": dnsmasq, "pihole.txt": pihole}


def atomic_write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    mode = path.stat().st_mode & 0o777 if path.exists() else 0o644
    descriptor, temporary = tempfile.mkstemp(prefix="." + path.name + ".", dir=str(path.parent))
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(temporary, mode)
        os.replace(temporary, path)
    except Exception:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Generate legacy-compatible Adobe blocklist formats.")
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE, help="canonical JSON source")
    parser.add_argument("--header", type=Path, default=DEFAULT_HEADER, help="hosts-file header template")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "generated", help="generated output directory")
    parser.add_argument("--write-legacy", action="store_true", help="also refresh root-level compatibility files")
    parser.add_argument("--check", action="store_true", help="check whether generated files are up to date")
    parser.add_argument("--include-category", action="append", choices=CATEGORIES, help="include only these categories (repeatable); protected services remain included")
    parser.add_argument("--exclude-category", action="append", choices=CATEGORIES, help="exclude these categories (repeatable); protected services remain included")
    parser.add_argument("--allow-protected-exclusions", action="store_true", help="allow category filters to exclude protected licensing, activation and authentication services")
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.include_category and args.exclude_category:
            raise GenerationError("Use either --include-category or --exclude-category, not both")
        records = load_records(args.source, args.include_category, args.exclude_category, args.allow_protected_exclusions)
        header = args.header.read_text(encoding="utf-8") if args.header.exists() else ""
        outputs = render_outputs(records, header)
        destinations = [args.output_dir / name for name in ("hosts", "dnsmasq", "pihole.txt")]
        if args.write_legacy:
            destinations.extend(ROOT / name for name in ("hosts", "dnsmasq", "pihole.txt"))

        stale = []
        for path in destinations:
            content = outputs[path.name]
            if args.check:
                if not path.is_file() or path.read_text(encoding="utf-8-sig") != content:
                    try:
                        stale.append(str(path.relative_to(ROOT)))
                    except ValueError:
                        stale.append(str(path))
            else:
                atomic_write(path, content)
                print("Generated {}".format(path))
        if args.check:
            if stale:
                print("Generated files are missing or out of date:")
                for item in stale:
                    print("  - {}".format(item))
                return 1
            print("Generated files are up to date.")
        print("Generated records: hosts={}, dnsmasq={}, Pi-hole={} (domains + IPs).".format(
            len(records["hosts"][0]), len(records["dnsmasq"][0]),
            len(records["pihole"][0]) + len(records["pihole"][1])
        ))
        return 0
    except (GenerationError, OSError, ValueError) as exc:
        print("Error: {}".format(exc))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
