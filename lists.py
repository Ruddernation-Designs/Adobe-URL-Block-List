#!/usr/bin/env python3
"""Manage the Adobe URL/IP blocklist and its supported output formats.

The legacy -a, -c/--check-duplicates and -rd/--remove-duplicates options are
retained. Domain additions are synchronised to hosts, dnsmasq and pihole.txt.
Standalone IP records are retained in pihole.txt, which is the only supplied
format that supports standalone IP entries.
"""
from __future__ import annotations

import argparse
import ipaddress
import json
import os
import re
import sys
import tempfile
from collections import Counter
from pathlib import Path
from typing import Iterable, Optional, Sequence

import generate

TRACKED_FILES = [
    ("hosts", True),
    ("dnsmasq", True),
    ("pihole.txt", False),
]
_INDENT = " " * 4
DNSMASQ_BLOCK_RE = re.compile(
    r"(?ms)^config\s+domain\s*\n(?P<body>.*?)(?=^config\s+domain\s*$|\Z)"
)
DNSMASQ_NAME_RE = re.compile(r"""(?m)^\s*option\s+name\s+['"]([^'"]+)['"]\s*$""")
DNSMASQ_IP_RE = re.compile(
    r"""(?m)^\s*option\s+ip\s+(?:'(?P<single>[^']+)'|"(?P<double>[^"]+)"|(?P<bare>[^\s#]+))\s*$"""
)


def _dnsmasq_ip_value(match: re.Match[str]) -> str:
    return match.group("single") or match.group("double") or match.group("bare")
DOMAIN_LABEL_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?$")


class BlocklistError(Exception):
    """Raised when a blocklist cannot be safely read, parsed or written."""


def normalise_record(record: str) -> str:
    """Return a canonical IPv4, IPv6 or DNS hostname, or raise ValueError."""
    value = record.strip()
    if not value or value.startswith("#"):
        raise ValueError("record is empty or a comment")

    try:
        return str(ipaddress.ip_address(value))
    except ValueError:
        pass

    # A final dot is valid in an absolute DNS name; omit it in list files.
    value = value.rstrip(".")
    if not value or len(value) > 253:
        raise ValueError("invalid DNS name length")
    labels = value.split(".")
    if len(labels) < 2 or any(
        len(label) > 63 or not DOMAIN_LABEL_RE.fullmatch(label)
        for label in labels
    ):
        raise ValueError("invalid DNS hostname")
    return value.lower()


def record_kind(record: str) -> str:
    try:
        ipaddress.ip_address(record)
        return "ip"
    except ValueError:
        return "domain"


def omit_ln(lines: Sequence[tuple[int, str]]) -> list[str]:
    """Compatibility helper: remove line numbers from read_stripped output."""
    return [line for _, line in lines]


def read_stripped(file: str, strip_comments: bool = True) -> list[tuple[int, str]]:
    """Read non-empty lines, optionally excluding full-line comments."""
    path = Path(file)
    try:
        lines = path.read_text(encoding="utf-8-sig").splitlines()
    except FileNotFoundError:
        raise
    except OSError as exc:
        raise BlocklistError(f"Cannot read {path}: {exc}") from exc

    result = []
    for number, raw in enumerate(lines, start=1):
        value = raw.strip()
        if not value or (strip_comments and value.startswith("#")):
            continue
        result.append((number, value))
    return result


def _host_records(path: Path) -> list[tuple[str, str]]:
    """Return (hostname, address) entries from a hosts-format file."""
    result: list[tuple[str, str]] = []
    for _, line in read_stripped(str(path)):
        content = line.split("#", 1)[0].strip()
        fields = content.split()
        if len(fields) < 2:
            continue
        try:
            address = str(ipaddress.ip_address(fields[0]))
        except ValueError:
            continue
        for hostname in fields[1:]:
            try:
                result.append((normalise_record(hostname), address))
            except ValueError:
                continue
    return result


def _dnsmasq_records(path: Path) -> list[tuple[str, str]]:
    """Return (hostname, address) entries from dnsmasq UCI-style blocks."""
    try:
        content = path.read_text(encoding="utf-8-sig")
    except OSError as exc:
        raise BlocklistError(f"Cannot read {path}: {exc}") from exc
    result = []
    for match in DNSMASQ_BLOCK_RE.finditer(content):
        name_match = DNSMASQ_NAME_RE.search(match.group("body"))
        if not name_match:
            continue
        ip_match = DNSMASQ_IP_RE.search(match.group("body"))
        address = _dnsmasq_ip_value(ip_match) if ip_match else "0.0.0.0"
        try:
            address = str(ipaddress.ip_address(address))
            name = normalise_record(name_match.group(1))
        except ValueError:
            continue
        if record_kind(name) == "domain":
            result.append((name, address))
    return result


def _pihole_records(path: Path) -> list[str]:
    records = []
    for _, line in read_stripped(str(path)):
        value = line.split("#", 1)[0].strip()
        if not value:
            continue
        try:
            records.append(normalise_record(value))
        except ValueError:
            continue
    return records


def _dnsmasq_block(domain: str, address: str = "0.0.0.0") -> str:
    return (
        "config domain\n"
        f"{_INDENT}option name '{domain}'\n"
        f"{_INDENT}option ip '{address}'\n"
    )


class dnsmasq_parser:
    """Compatibility wrapper for the original dnsmasq parser."""

    @staticmethod
    def strip(file: str) -> list[tuple[int, str]]:
        records = _dnsmasq_records(Path(file))
        return [(index, domain) for index, (domain, _) in enumerate(records)]

    @staticmethod
    def format(*domains: str) -> str:
        return "\n".join(_dnsmasq_block(normalise_record(d)) for d in domains)


def _duplicate_values(values: Iterable[str]) -> list[str]:
    seen: set[str] = set()
    duplicates: list[str] = []
    for value in values:
        try:
            key = normalise_record(value)
        except ValueError:
            key = value.strip().casefold()
        if key in seen:
            duplicates.append(value)
        else:
            seen.add(key)
    return duplicates


def check_dups(file_str: str, input_list: list[tuple[int, str]]) -> tuple[list[str], list[str]]:
    """Compatibility helper retaining the original return shape."""
    values = omit_ln(input_list)
    duplicates = _duplicate_values(values)
    if not duplicates:
        print(f"From {file_str}: no duplicates are found")
        return values, []
    print(
        f"From {file_str}: found {len(duplicates)} duplicate(s)\n\n"
        + "\n".join(f"{_INDENT}{value}" for value in duplicates)
        + "\n"
    )
    duplicate_counts = Counter(duplicates)
    clean: list[str] = []
    seen: set[str] = set()
    for value in values:
        try:
            key = normalise_record(value)
        except ValueError:
            key = value.strip().casefold()
        if key not in seen:
            clean.append(value)
            seen.add(key)
    return clean, duplicates


def _render_hosts(original: str, additions: Sequence[str]) -> str:
    existing = {domain for domain, _ in _host_records_from_text(original)}
    lines = [original.rstrip("\r\n")] if original.strip() else []
    new_lines = [f"0.0.0.0 {domain}" for domain in additions if domain not in existing]
    if new_lines:
        if lines:
            lines.append("")
        lines.extend(new_lines)
    return "\n".join(lines).rstrip() + ("\n" if lines or original.endswith("\n") else "")


def _host_records_from_text(content: str) -> list[tuple[str, str]]:
    result = []
    for raw in content.splitlines():
        fields = raw.split("#", 1)[0].split()
        if len(fields) < 2:
            continue
        try:
            address = str(ipaddress.ip_address(fields[0]))
        except ValueError:
            continue
        for field in fields[1:]:
            try:
                result.append((normalise_record(field), address))
            except ValueError:
                continue
    return result


def _render_dnsmasq(original: str, additions: Sequence[str]) -> str:
    existing = {domain for domain, _ in _dnsmasq_records_from_text(original)}
    blocks = [_dnsmasq_block(domain) for domain in additions if domain not in existing]
    if not blocks:
        return original
    prefix = original.rstrip()
    return (prefix + "\n\n" if prefix else "") + "\n".join(blocks)


def _dnsmasq_records_from_text(content: str) -> list[tuple[str, str]]:
    result = []
    for match in DNSMASQ_BLOCK_RE.finditer(content):
        name_match = DNSMASQ_NAME_RE.search(match.group("body"))
        if not name_match:
            continue
        ip_match = DNSMASQ_IP_RE.search(match.group("body"))
        try:
            name = normalise_record(name_match.group(1))
            address = str(ipaddress.ip_address(_dnsmasq_ip_value(ip_match))) if ip_match else "0.0.0.0"
        except ValueError:
            continue
        if record_kind(name) == "domain":
            result.append((name, address))
    return result


def _dedupe_hosts(content: str) -> tuple[str, int]:
    seen: set[str] = set()
    output: list[str] = []
    removed = 0
    for raw in content.splitlines():
        fields = raw.split("#", 1)[0].split()
        if len(fields) < 2:
            output.append(raw)
            continue
        try:
            ipaddress.ip_address(fields[0])
        except ValueError:
            output.append(raw)
            continue
        kept = []
        for hostname in fields[1:]:
            try:
                key = normalise_record(hostname)
            except ValueError:
                kept.append(hostname)
                continue
            if key in seen:
                removed += 1
            else:
                seen.add(key)
                kept.append(hostname)
        if kept:
            comment = (" #" + raw.split("#", 1)[1]) if "#" in raw else ""
            output.append(f"{fields[0]} {' '.join(kept)}{comment}")
        elif "#" in raw:
            output.append("#" + raw.split("#", 1)[1])
    return "\n".join(output).rstrip() + ("\n" if output else ""), removed


def _dedupe_dnsmasq(content: str) -> tuple[str, int]:
    seen: set[str] = set()
    removed = 0
    output = []
    cursor = 0
    for match in DNSMASQ_BLOCK_RE.finditer(content):
        output.append(content[cursor:match.start()])
        block = match.group(0)
        name_match = DNSMASQ_NAME_RE.search(match.group("body"))
        duplicate = False
        if name_match:
            try:
                key = normalise_record(name_match.group(1))
            except ValueError:
                key = ""
            if key:
                if key in seen:
                    duplicate = True
                    removed += 1
                else:
                    seen.add(key)
        if not duplicate:
            output.append(block)
        cursor = match.end()
    output.append(content[cursor:])
    return "".join(output), removed


def _dedupe_plain(content: str) -> tuple[str, int]:
    seen: set[str] = set()
    output = []
    removed = 0
    for raw in content.splitlines():
        value = raw.split("#", 1)[0].strip()
        if not value:
            output.append(raw)
            continue
        try:
            key = normalise_record(value)
        except ValueError:
            output.append(raw)
            continue
        if key in seen:
            removed += 1
        else:
            seen.add(key)
            output.append(raw)
    return "\n".join(output).rstrip() + ("\n" if output else ""), removed


def _atomic_write(path: Path, content: str) -> None:
    """Atomically replace a file while preserving its existing permission bits."""
    try:
        mode = path.stat().st_mode & 0o777 if path.exists() else 0o644
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, temporary = tempfile.mkstemp(prefix=f".{path.name}.", dir=str(path.parent))
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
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
    except OSError as exc:
        raise BlocklistError(f"Cannot safely update {path}: {exc}") from exc


def _read_file(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8-sig")
    except OSError as exc:
        raise BlocklistError(f"Cannot read {path}: {exc}") from exc


def _paths(directory: Path) -> dict[str, Path]:
    return {name: directory / name for name, _ in TRACKED_FILES}


def _validate_files(paths: dict[str, Path]) -> list[str]:
    errors: list[str] = []
    for name, path in paths.items():
        if not path.is_file():
            errors.append(f"{name}: file not found")
            continue
        if name == "hosts":
            for number, line in read_stripped(str(path)):
                fields = line.split("#", 1)[0].split()
                if len(fields) < 2:
                    errors.append(f"{name}:{number}: expected an IP address and hostname")
                    continue
                try:
                    ipaddress.ip_address(fields[0])
                except ValueError:
                    errors.append(f"{name}:{number}: invalid IP address {fields[0]!r}")
                for hostname in fields[1:]:
                    try:
                        normalise_record(hostname)
                    except ValueError:
                        errors.append(f"{name}:{number}: invalid hostname {hostname!r}")
        elif name == "dnsmasq":
            content = _read_file(path)
            for match in DNSMASQ_BLOCK_RE.finditer(content):
                name_match = DNSMASQ_NAME_RE.search(match.group("body"))
                ip_match = DNSMASQ_IP_RE.search(match.group("body"))
                if not name_match:
                    errors.append("dnsmasq: domain block is missing a valid option name")
                    continue
                if not ip_match:
                    errors.append(f"dnsmasq: missing or malformed option ip for {name_match.group(1)!r}")
                    continue
                try:
                    if record_kind(normalise_record(name_match.group(1))) != "domain":
                        raise ValueError
                    ipaddress.ip_address(_dnsmasq_ip_value(ip_match))
                except ValueError:
                    errors.append(f"dnsmasq: invalid domain or IP in block for {name_match.group(1)!r}")
            if re.search(r"(?m)^\s*option\s+name\b", content) and not DNSMASQ_BLOCK_RE.search(content):
                errors.append("dnsmasq: could not parse domain blocks")
        else:
            for number, line in read_stripped(str(path)):
                value = line.split("#", 1)[0].strip()
                if not value:
                    continue
                try:
                    normalise_record(value)
                except ValueError:
                    errors.append(f"{name}:{number}: invalid IP/domain {value!r}")
    return errors


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Validate and maintain the Adobe hosts/dnsmasq/Pi-hole blocklists."
    )
    parser.add_argument(
        "-a", "--add", nargs="+", metavar="RECORD",
        help="add IPv4/IPv6 addresses or DNS domains (domains sync to all formats)"
    )
    parser.add_argument(
        "-c", "-check", "--check", "--check-duplicates",
        dest="check_duplicates", action="store_true",
        help="check all supported files for duplicate records"
    )
    parser.add_argument(
        "-rd", "--remove-duplicates", action="store_true",
        help="remove duplicate records, keeping the first occurrence"
    )
    parser.add_argument("--validate", action="store_true", help="validate every record and output format")
    parser.add_argument("--stats", action="store_true", help="show record counts for each output file")
    parser.add_argument("--dry-run", action="store_true", help="show proposed changes without writing files")
    parser.add_argument(
        "--directory", type=Path, default=Path(__file__).resolve().parent,
        help="directory containing hosts, dnsmasq and pihole.txt (default: script directory)"
    )
    return parser


def _run_add(records: Sequence[str], paths: dict[str, Path], dry_run: bool) -> int:
    """Add records to canonical JSON, then regenerate every derived format."""
    domains: list[str] = []
    ips: list[str] = []
    invalid: list[str] = []
    for raw in records:
        try:
            value = normalise_record(raw)
            (ips if record_kind(value) == "ip" else domains).append(value)
        except ValueError as exc:
            invalid.append(f"{raw!r}: {exc}")
    if invalid:
        for item in invalid:
            print(f"Invalid record: {item}", file=sys.stderr)
        return 2

    root = paths["hosts"].parent
    source = root / "data" / "domains.json"
    if not source.is_file():
        raise BlocklistError(f"Canonical source not found: {source}")
    try:
        payload = json.loads(_read_file(source))
    except json.JSONDecodeError as exc:
        raise BlocklistError(f"Invalid canonical JSON in {source}: {exc}") from exc
    entries = payload.get("records")
    if payload.get("schema_version") != 1 or not isinstance(entries, list):
        raise BlocklistError("Canonical source has an unsupported schema")

    existing = set()
    for entry in entries:
        try:
            existing.add((record_kind(normalise_record(entry["value"])), normalise_record(entry["value"])))
        except (KeyError, TypeError, ValueError):
            continue

    additions = []
    for value in list(dict.fromkeys(domains + ips)):
        kind = record_kind(value)
        key = (kind, value)
        if key in existing:
            continue
        additions.append({
            "value": value,
            "type": kind,
            "category": "unclassified",
            "protected": False,
            "enabled": True,
            "formats": ["pihole"] if kind == "ip" else ["hosts", "dnsmasq", "pihole"],
            "source": "lists.py --add",
        })
        existing.add(key)

    if additions:
        payload["records"].extend(additions)
    updated_source = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
    if dry_run:
        print(f"Dry run: would add {len(additions)} record(s) and regenerate derived files.")
        return 0

    # Validate and render from a temporary source before changing repository files.
    descriptor, temporary = tempfile.mkstemp(prefix=".domains.", suffix=".json", dir=str(source.parent))
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            handle.write(updated_source)
        rendered_records = generate.load_records(Path(temporary))
        header_path = root / "data" / "hosts-header.txt"
        header = header_path.read_text(encoding="utf-8") if header_path.is_file() else ""
        outputs = generate.render_outputs(rendered_records, header)
    finally:
        try:
            os.unlink(temporary)
        except OSError:
            pass

    if additions:
        _atomic_write(source, updated_source)
    else:
        print("No new records; synchronising derived files from canonical data.")
    generated_dir = root / "generated"
    generated_dir.mkdir(parents=True, exist_ok=True)
    for name, content in outputs.items():
        _atomic_write(generated_dir / name, content)
        _atomic_write(paths[name], content)
        print(f"Updated {name}")
    if additions:
        print(f"Added {len(additions)} record(s) to the canonical source.")
    return 0

def _run_duplicates(paths: dict[str, Path], remove: bool, dry_run: bool) -> int:
    handlers = {
        "hosts": _dedupe_hosts,
        "dnsmasq": _dedupe_dnsmasq,
        "pihole.txt": _dedupe_plain,
    }
    duplicate_total = 0
    output_duplicates = {}
    for name, path in paths.items():
        _, count = handlers[name](_read_file(path))
        output_duplicates[name] = count
        duplicate_total += count
        print(f"{name}: {count} duplicate record(s)")

    # The canonical JSON is authoritative. When removing duplicates, repair
    # derived outputs from it rather than editing generated files independently.
    source = paths["hosts"].parent / "data" / "domains.json"
    if remove and source.is_file():
        try:
            payload = json.loads(_read_file(source))
        except json.JSONDecodeError as exc:
            raise BlocklistError(f"Invalid canonical JSON in {source}: {exc}") from exc
        entries = payload.get("records")
        if payload.get("schema_version") != 1 or not isinstance(entries, list):
            raise BlocklistError("Canonical source has an unsupported schema")
        seen = set()
        unique_entries = []
        source_duplicates = 0
        for entry in entries:
            if not isinstance(entry, dict):
                unique_entries.append(entry)
                continue
            try:
                value = normalise_record(entry["value"])
                key = (record_kind(value), value)
            except (KeyError, TypeError, ValueError):
                unique_entries.append(entry)
                continue
            if key in seen:
                source_duplicates += 1
                continue
            seen.add(key)
            unique_entries.append(entry)
        duplicate_total += source_duplicates
        print(f"data/domains.json: {source_duplicates} duplicate record(s)")
        if not duplicate_total:
            print("No duplicates found.")
            return 0

        payload["records"] = unique_entries
        updated_source = json.dumps(payload, indent=2, ensure_ascii=False) + "\\n"
        descriptor, temporary = tempfile.mkstemp(
            prefix=".domains-deduped.", suffix=".json", dir=str(source.parent)
        )
        try:
            with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
                handle.write(updated_source)
            rendered = generate.load_records(Path(temporary))
            header_path = source.parent / "hosts-header.txt"
            header = _read_file(header_path) if header_path.is_file() else ""
            outputs = generate.render_outputs(rendered, header)
        finally:
            try:
                os.unlink(temporary)
            except OSError:
                pass

        if dry_run:
            print(f"Dry run: would remove {duplicate_total} duplicate record(s) and regenerate all derived files.")
            return 0
        if source_duplicates:
            _atomic_write(source, updated_source)
        generated_dir = paths["hosts"].parent / "generated"
        for name, content in outputs.items():
            _atomic_write(paths[name], content)
            _atomic_write(generated_dir / name, content)
        print(f"Removed {duplicate_total} duplicate record(s); regenerated outputs from canonical data.")
        return 0

    if not duplicate_total:
        print("No duplicates found.")
        return 0
    if not remove:
        print(f"Found {duplicate_total} duplicate record(s).")
        return 1
    for name, count in output_duplicates.items():
        if count:
            cleaned, _ = handlers[name](_read_file(paths[name]))
            if dry_run:
                print(f"Would remove {count} duplicate(s) from {paths[name].name}")
            else:
                _atomic_write(paths[name], cleaned)
                print(f"Removed {count} duplicate(s) from {paths[name].name}")
    if dry_run:
        print(f"Dry run: {duplicate_total} duplicate(s) would be removed.")
    else:
        print(f"Removed {duplicate_total} duplicate record(s).")
    return 0


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not any((args.add, args.check_duplicates, args.remove_duplicates, args.validate, args.stats)):
        parser.print_help()
        return 0

    paths = _paths(args.directory)
    try:
        missing = [str(path) for path in paths.values() if not path.is_file()]
        if missing:
            raise BlocklistError("Required file(s) not found: " + ", ".join(missing))

        status = 0
        if args.validate:
            errors = _validate_files(paths)
            if errors:
                print("Validation failed:", file=sys.stderr)
                for error in errors:
                    print(f"  - {error}", file=sys.stderr)
                status = 1
            else:
                print("All blocklist files passed validation.")

        if args.check_duplicates or args.remove_duplicates:
            duplicate_status = _run_duplicates(paths, args.remove_duplicates, args.dry_run)
            status = max(status, duplicate_status)

        if args.add:
            add_status = _run_add(args.add, paths, args.dry_run)
            status = max(status, add_status)

        if args.stats:
            print("Blocklist statistics:")
            for name, path in paths.items():
                if name == "hosts":
                    count = len(_host_records(path))
                elif name == "dnsmasq":
                    count = len(_dnsmasq_records(path))
                else:
                    count = len(_pihole_records(path))
                print(f"  {name}: {count} record(s)")
        return status
    except (BlocklistError, OSError, FileNotFoundError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
