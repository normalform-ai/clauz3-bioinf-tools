"""The manifest export, over a mock command-line library and the real ones."""

from __future__ import annotations

import importlib
import json
from pathlib import Path
from types import ModuleType

import pytest
from typer.testing import CliRunner

from clauz3_bioinf.cli import app
from clauz3_bioinf.manifest import describe, module_effects

ROOT = Path(__file__).parent.parent


@pytest.fixture
def effects(monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    """The mock command-line library's effects."""
    monkeypatch.syspath_prepend(ROOT / "tests" / "layers")
    return importlib.import_module("cz3tools.clidemo.trusted.effects")


def test_describes_a_command_line_effect(effects: ModuleType) -> None:
    entry = describe(effects.demo_sort, [effects.DemoOrder])
    edam = "http://edamontology.org/"
    bam = {"data": edam + "data_1383", "format": edam + "format_2572"}
    assert entry["operations"] == [{"name": "Sorting", "edam": edam + "operation_3802"}]
    assert entry["inputs"] == [{"parameter": "input_bam", **bam}]
    assert entry["outputs"] == [{"parameter": "output_bam", **bam}]
    assert entry["footprint"] == [
        {"access": "read", "event": "Read", "parameter": "input_bam"},
        {"access": "write", "event": "Write", "parameter": "output_bam"},
    ]
    assert entry["image"]["version"] == "1.0"
    assert entry["events"][2]["fields"] == {"threads": "threads"}
    assert entry["events"][2]["constants"] == {"tool": "demo"}
    assert [r["expression"] for r in entry["requires"]] == [
        "input_bam != output_bam",
        "1 <= threads and threads <= 4",
    ]
    assert entry["requires"][1]["message"] == "threads must be 1-4"
    assert entry["ensures"] == [{"expression": "result >= 0", "message": None}]
    assert entry["state"] == [
        {
            "fluent": "demo_order",
            "key": {"parameter": "output_bam"},
            "value": {"parameter": "by"},
        }
    ]


def test_one_line_contract_with_a_message(effects: ModuleType) -> None:
    """The message is not part of the exported expression."""
    entry = describe(effects.one_line_contracts, [])
    assert entry["requires"] == [
        {"expression": "count > 0", "message": "count must be > 0, (one line)"}
    ]
    assert entry["ensures"] == [
        {"expression": "result <= count", "message": "at most count"}
    ]


def test_ports_must_match_filesystem_events(effects: ModuleType) -> None:
    with pytest.raises(ValueError, match="undeclared_write: write events cover"):
        describe(effects.undeclared_write, [])


def test_an_effect_without_events_is_not_skipped() -> None:
    with pytest.raises(ValueError, match="no @performs on"):
        module_effects("clauz3_bioinf.manifest")


def test_cli_exports_every_library() -> None:
    result = CliRunner().invoke(app, ["manifest", "--root", str(ROOT)])
    assert result.exit_code == 0, result.output
    entries = {entry["name"]: entry for entry in json.loads(result.output)["effects"]}
    assert {"esearch", "esearch_count", "esummary", "efetch", "elink"} <= set(entries)
    elink = entries["elink"]
    assert [event["fields"] for event in elink["events"]] == [
        {"db": "dbfrom"},
        {"db": "db"},
    ]
    assert elink["ensures"][0]["expression"] == "len(result) <= retmax"


def test_samtools_is_described_without_reading_python() -> None:
    result = CliRunner().invoke(app, ["manifest", "--root", str(ROOT)])
    manifest = json.loads(result.output)
    entries = {entry["name"]: entry for entry in manifest["effects"]}
    index = entries["samtools_index"]
    assert index["operations"][0]["name"] == "Indexing"
    assert index["outputs"][0]["format"].endswith("format_3327")
    assert index["state"] == [
        {
            "fluent": "bam_indexed",
            "key": {"parameter": "input_bam"},
            "value": {"constant": "yes"},
        }
    ]
    assert index["requires"][0]["expression"] == "is_tool_path(input_bam)"
    assert manifest["predicates"]["is_tool_path"]["parameters"] == ["path"]
    assert "'..' not in path" in manifest["predicates"]["is_tool_path"]["expression"]
