"""Tests for canonical blocklist generation."""

import json

import pytest

import generate


def test_load_records_respects_output_membership(tmp_path):
    source = tmp_path / "domains.json"
    source.write_text(json.dumps({
        "schema_version": 1,
        "records": [
            {"value": "Example.COM", "type": "domain", "formats": ["hosts", "dnsmasq"]},
            {"value": "2001:db8::1", "type": "ip", "formats": ["pihole"]},
            {"value": "disabled.example", "type": "domain", "formats": ["hosts"], "enabled": False},
        ],
    }))
    records = generate.load_records(source)
    assert records["hosts"] == (["example.com"], [])
    assert records["dnsmasq"] == (["example.com"], [])
    assert records["pihole"] == ([], ["2001:db8::1"])


def test_duplicate_enabled_records_are_rejected(tmp_path):
    source = tmp_path / "domains.json"
    source.write_text(json.dumps({
        "schema_version": 1,
        "records": [
            {"value": "example.com", "type": "domain", "formats": ["hosts"]},
            {"value": "EXAMPLE.com", "type": "domain", "formats": ["pihole"]},
        ],
    }))
    with pytest.raises(generate.GenerationError, match="Duplicate"):
        generate.load_records(source)


def test_type_mismatch_is_rejected(tmp_path):
    source = tmp_path / "domains.json"
    source.write_text(json.dumps({
        "schema_version": 1,
        "records": [{"value": "example.com", "type": "ip", "formats": ["hosts"]}],
    }))
    with pytest.raises(generate.GenerationError, match="incorrect type"):
        generate.load_records(source)


def test_render_outputs_produces_all_three_formats():
    records = {
        "hosts": (["example.com"], []),
        "dnsmasq": (["example.com"], []),
        "pihole": (["example.com"], ["192.0.2.1"]),
    }
    outputs = generate.render_outputs(records, "# hosts header")
    assert "0.0.0.0 example.com" in outputs["hosts"]
    assert "option name 'example.com'" in outputs["dnsmasq"]
    assert "192.0.2.1" in outputs["pihole.txt"]
    assert "example.com" in outputs["pihole.txt"]


def test_generate_writes_outputs_and_check_detects_stale(tmp_path):
    source = tmp_path / "domains.json"
    source.write_text(json.dumps({
        "schema_version": 1,
        "records": [{"value": "example.com", "type": "domain", "formats": ["hosts"]}],
    }))
    output = tmp_path / "generated"
    args = ["--source", str(source), "--header", str(tmp_path / "missing"), "--output-dir", str(output)]
    assert generate.main(args) == 0
    assert generate.main(args + ["--check"]) == 0
    (output / "hosts").write_text("stale")
    assert generate.main(args + ["--check"]) == 1


def test_category_filtering_keeps_protected_services_by_default(tmp_path):
    source = tmp_path / "domains.json"
    source.write_text(json.dumps({
        "schema_version": 1,
        "records": [
            {"value": "telemetry.example", "type": "domain", "category": "telemetry", "formats": ["hosts"]},
            {"value": "license.example", "type": "domain", "category": "licensing", "protected": True, "formats": ["hosts"]},
            {"value": "ads.example", "type": "domain", "category": "advertising", "formats": ["hosts"]},
        ],
    }))
    records = generate.load_records(source, exclude_categories=["telemetry", "advertising"])
    assert records["hosts"][0] == ["license.example"]


def test_protected_service_exclusion_requires_explicit_override(tmp_path):
    source = tmp_path / "domains.json"
    source.write_text(json.dumps({
        "schema_version": 1,
        "records": [
            {"value": "license.example", "type": "domain", "category": "licensing", "protected": True, "formats": ["hosts"]},
        ],
    }))
    safe = generate.load_records(source, exclude_categories=["licensing"])
    overridden = generate.load_records(source, exclude_categories=["licensing"], allow_protected_exclusions=True)
    assert safe["hosts"][0] == ["license.example"]
    assert overridden["hosts"][0] == []


def test_unknown_category_is_rejected(tmp_path):
    source = tmp_path / "domains.json"
    source.write_text(json.dumps({
        "schema_version": 1,
        "records": [{"value": "example.com", "type": "domain", "category": "made-up", "formats": ["hosts"]}],
    }))
    with pytest.raises(generate.GenerationError, match="unknown category"):
        generate.load_records(source)


def test_cli_category_filter_creates_filtered_output_without_touching_default(tmp_path):
    source = tmp_path / "domains.json"
    source.write_text(json.dumps({
        "schema_version": 1,
        "records": [
            {"value": "telemetry.example", "type": "domain", "category": "telemetry", "formats": ["hosts"]},
            {"value": "ads.example", "type": "domain", "category": "advertising", "formats": ["hosts"]},
        ],
    }))
    output = tmp_path / "custom"
    args = [
        "--source", str(source), "--header", str(tmp_path / "missing"),
        "--output-dir", str(output), "--exclude-category", "advertising",
    ]
    assert generate.main(args) == 0
    assert "telemetry.example" in (output / "hosts").read_text()
    assert "ads.example" not in (output / "hosts").read_text()
