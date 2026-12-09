"""Tests for anvil/lib/reports.py — Technical Notes PDF generation."""

from pathlib import Path

from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate

from anvil.lib import config
from anvil.lib.reports import ReportCollector, ReportType


def test_generate_report_creates_output_dir_renders_biomes_and_skips_unused(
    tmp_path, monkeypatch
):
    monkeypatch.chdir(tmp_path)
    built_flowables: list = []
    original_build = SimpleDocTemplate.build

    def _spy_build(self, flowables, *args, **kwargs):
        built_flowables.extend(flowables)
        return original_build(self, flowables, *args, **kwargs)

    monkeypatch.setattr(SimpleDocTemplate, "build", _spy_build)

    with config.override(
        DISPLAY_NAME="Dungeons & <Dragons>",
        COMPANY="Stark & Co <Dev>",
        PROJECT_NAME="dd_pack",
    ) as cfg:
        cfg.Report.add_report(
            ReportType.BIOME,
            col0="Crystal & Cavern <1>",
            col1="test:crystal_cavern",
            vanilla=False,
        )
        cfg.Report.generate_report()

        pdf_path = tmp_path / "output" / "technical_notes.pdf"
        assert pdf_path.exists()
        assert pdf_path.stat().st_size > 0

        # Only the Biome section should trigger a PageBreak (unused sections omitted)
        page_breaks = [el for el in built_flowables if isinstance(el, PageBreak)]
        assert len(page_breaks) == 1

        headings = [
            el.text
            for el in built_flowables
            if isinstance(el, Paragraph) and el.style is cfg.Report.title_style
        ]
        assert "Biomes:" in headings
        assert "Entities:" not in headings
        assert "Blocks:" not in headings


def test_report_column_alignment_escaping_and_vanilla_preservation():
    collector = ReportCollector().add_headers()

    # Repeated calls: first vanilla=True with col2 before col1; second vanilla=False adds col3
    collector.add_report(
        ReportType.ENTITY,
        col0="Orc & Goblin <Boss>",
        vanilla=True,
        col2=["on_spawn", "on_death"],
        col1="minecraft:zombie",
    )
    collector.add_report(
        ReportType.ENTITY,
        col0="Orc & Goblin <Boss>",
        vanilla=False,
        col3=["test:rage"],
    )

    row = collector.dict[ReportType.ENTITY]["Orc & Goblin <Boss>"]
    assert row.vanilla is True

    # Build table and capture cell texts passed to _make_table
    captured: dict[str, object] = {}
    original_make_table = collector._make_table

    def _spy(rows, doc_width, doc_height, highlight_rows=frozenset()):
        captured["rows"] = rows
        captured["highlight_rows"] = highlight_rows
        return original_make_table(rows, doc_width, doc_height, highlight_rows)

    collector._make_table = _spy
    elements = collector.add_table(
        500.0,
        700.0,
        "Entities:",
        collector.dict[ReportType.ENTITY],
        {"col3": "Property count"},
    )
    assert elements
    assert captured["highlight_rows"] == frozenset({1})

    header, data = captured["rows"]
    assert header == [
        "Entity Name",
        "Entity identifier",
        "Entity Events",
        "Entity Properties",
    ]
    assert data[0] == "Orc &amp; Goblin &lt;Boss&gt;"
    assert data[1] == "minecraft:zombie"
    assert data[2] == "on_death<br/>on_spawn"
    assert data[3] == "Property count (1):<br/>test:rage"

    # Empty (header-only) section produces no flowables
    assert (
        collector.add_table(500.0, 700.0, "Items:", collector.dict[ReportType.ITEM])
        == []
    )
