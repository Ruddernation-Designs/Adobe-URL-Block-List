"""Regression tests for the Adobe blocklist manager."""

from pathlib import Path
import json

import pytest

import lists


def make_files(tmp_path: Path):
    (tmp_path / "hosts").write_text("# hosts\n0.0.0.0 existing.adobe.com\n")
    (tmp_path / "dnsmasq").write_text(
        "config domain\n"
        "    option name 'existing.adobe.com'\n"
        "    option ip '0.0.0.0'\n"
    )
    (tmp_path / "pihole.txt").write_text("existing.adobe.com\n")
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "domains.json").write_text(json.dumps({
        "schema_version": 1,
        "records": [{
            "value": "existing.adobe.com",
            "type": "domain",
            "category": "unclassified",
            "enabled": True,
            "formats": ["hosts", "dnsmasq", "pihole"],
        }],
    }))
    (tmp_path / "data" / "hosts-header.txt").write_text("# hosts\n")
    return tmp_path


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("Example.COM", "example.com"),
        ("sub.example.co.uk", "sub.example.co.uk"),
        ("192.168.1.1", "192.168.1.1"),
        ("2001:db8::1", "2001:db8::1"),
        ("example.com.", "example.com"),
    ],
)
def test_normalise_record(value, expected):
    assert lists.normalise_record(value) == expected


@pytest.mark.parametrize("value", ["", "localhost", "-bad.example", "bad..example", "bad name.example"])
def test_reject_invalid_records(value):
    with pytest.raises(ValueError):
        lists.normalise_record(value)


def test_add_updates_each_format_and_is_idempotent(tmp_path):
    make_files(tmp_path)

    assert lists.main(["--directory", str(tmp_path), "--add", "NEW.Adobe.com", "203.0.113.7"]) == 0

    hosts = (tmp_path / "hosts").read_text()
    dnsmasq = (tmp_path / "dnsmasq").read_text()
    pihole = (tmp_path / "pihole.txt").read_text()

    assert "0.0.0.0 new.adobe.com" in hosts
    assert "option name 'new.adobe.com'" in dnsmasq
    assert "new.adobe.com" in pihole
    assert "203.0.113.7" in pihole
    assert lists.main(["--directory", str(tmp_path), "--add", "new.adobe.com", "203.0.113.7"]) == 0
    assert hosts == (tmp_path / "hosts").read_text()


def test_add_repairs_missing_output_entry(tmp_path):
    make_files(tmp_path)
    (tmp_path / "dnsmasq").write_text("# intentionally missing domain\n")

    assert lists.main(["--directory", str(tmp_path), "--add", "existing.adobe.com"]) == 0
    assert "option name 'existing.adobe.com'" in (tmp_path / "dnsmasq").read_text()


def test_dry_run_does_not_modify_files(tmp_path):
    make_files(tmp_path)
    before = {str(p.relative_to(tmp_path)): p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()}

    assert lists.main(["--directory", str(tmp_path), "--add", "new.adobe.com", "--dry-run"]) == 0
    after = {str(p.relative_to(tmp_path)): p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()}
    assert before == after


def test_duplicate_check_and_removal(tmp_path):
    make_files(tmp_path)
    hosts = tmp_path / "hosts"
    hosts.write_text(hosts.read_text() + "0.0.0.0 EXISTING.adobe.com\n")

    assert lists.main(["--directory", str(tmp_path), "--check"]) == 1
    assert lists.main(["--directory", str(tmp_path), "--remove-duplicates"]) == 0
    assert hosts.read_text().lower().count("existing.adobe.com") == 1


def test_validate_reports_bad_hosts_entry(tmp_path):
    make_files(tmp_path)
    (tmp_path / "hosts").write_text("not-an-ip bad.example.com\n")
    assert lists.main(["--directory", str(tmp_path), "--validate"]) == 1


def test_stats_runs(tmp_path, capsys):
    make_files(tmp_path)
    assert lists.main(["--directory", str(tmp_path), "--stats"]) == 0
    assert "hosts: 1 record(s)" in capsys.readouterr().out


def test_duplicate_removal_deduplicates_canonical_source_and_regenerates(tmp_path):
    make_files(tmp_path)
    source = tmp_path / "data" / "domains.json"
    payload = json.loads(source.read_text())
    payload["records"].append(dict(payload["records"][0]))
    source.write_text(json.dumps(payload))
    (tmp_path / "hosts").write_text("# stale output\\n0.0.0.0 stale.example.com\\n")

    assert lists.main(["--directory", str(tmp_path), "--remove-duplicates"]) == 0

    updated = json.loads(source.read_text())
    assert len(updated["records"]) == 1
    assert "0.0.0.0 existing.adobe.com" in (tmp_path / "hosts").read_text()
    assert "stale.example.com" not in (tmp_path / "hosts").read_text()


def test_duplicate_removal_dry_run_preserves_canonical_and_outputs(tmp_path):
    make_files(tmp_path)
    source = tmp_path / "data" / "domains.json"
    payload = json.loads(source.read_text())
    payload["records"].append(dict(payload["records"][0]))
    source.write_text(json.dumps(payload))
    before = {str(p.relative_to(tmp_path)): p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()}

    assert lists.main(["--directory", str(tmp_path), "--remove-duplicates", "--dry-run"]) == 0

    after = {str(p.relative_to(tmp_path)): p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()}
    assert before == after
