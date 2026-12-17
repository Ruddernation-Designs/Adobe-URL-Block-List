"""Tests for canonical blocklist generation."""

import json

import pytest

import generate


def test_load_records_separates_domains_and_ips(tmp_path):
    source = tmp_path / "domains.json"
    source.write_text(json.dumps({
        "schema_version": 1,
        "records": [
            {"value": "Example.COM", "type": "domain", "enabled": True},
            {"value": "2001:db8::1", "type": "ip", "enabled": True},
            {"value": "disabled.example", "type": "domain", "enabled": False},
        ],
    }))
    domains, addresses = generate.load_records(source)
    assert domains == ["example.com"]
    assert addresses == ["2001:db8::1"]


def test_duplicate_enabled_records_are_rejected(tmp_path):
    source = tmp_path / "domains.json"
    source.write_text(json.dumps({
        "schema_version": 1,
        "records": [
            {"value": "example.com", "type": "domain", "enabled": True},
            {"value": "EXAMPLE.com", "type": "domain", "enabled": True},
        ],
    }))
    with pytest.raises(generate.GenerationError, match="Duplicate"):
        generate.load_records(source)


def test_type_mismatch_is_rejected(tmp_path):
    source = tmp_path / "domains.json"
    source.write_text(json.dumps({
        "schema_version": 1,
        "records": [{"value": "example.com", "type": "ip", "enabled": True}],
    }))
    with pytest.raises(generate.GenerationError, match="expected"):
        generate.load_records(source)


def test_render_outputs_produces_all_three_formats():
    outputs = generate.render_outputs(["example.com"], ["192.0.2.1"], "# hosts header")
    assert "0.0.0.0 example.com" in outputs["hosts"]
    assert "option name 'example.com'" in outputs["dnsmasq"]
    assert "192.0.2.1" in outputs["pihole.txt"]
    assert "example.com" in outputs["pihole.txt"]


def test_generate_writes_outputs_and_check_detects_stale(tmp_path):
    source = tmp_path / "domains.json"
    source.write_text(json.dumps({
        "schema_version": 1,
        "records": [{"value": "example.com", "type": "domain", "enabled": True}],
    }))
    output = tmp_path / "generated"
    assert generate.main(["--source", str(source), "--header", str(tmp_path / "missing"), "--output-dir", str(output)]) == 0
    assert generate.main(["--source", str(source), "--header", str(tmp_path / "missing"), "--output-dir", str(output), "--check"]) == 0
    (output / "hosts").write_text("stale")
    assert generate.main(["--source", str(source), "--header", str(tmp_path / "missing"), "--output-dir", str(output), "--check"]) == 1
