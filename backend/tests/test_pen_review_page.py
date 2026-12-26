from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
from html.parser import HTMLParser
from pathlib import Path

import pytest


REPO_ROOT = Path(__file__).resolve().parents[2]
PAGE = REPO_ROOT / "frontend" / "pen_review.html"


class PageParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = []
        self.scripts = 0

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if "id" in attrs:
            self.ids.append(attrs["id"])
        if tag == "script":
            self.scripts += 1


def test_pen_review_page_has_unique_ids_and_required_controls():
    source = PAGE.read_text(encoding="utf-8")
    parser = PageParser()
    parser.feed(source)

    assert len(parser.ids) == len(set(parser.ids)), "HTML element IDs must be unique"
    required = {
        "chart", "showPens", "showFractals", "fractalMode", "showVolume",
        "rangeStart", "rangeEnd", "applyRange", "resetRange", "windowSize",
        "traceEvents", "detailTitle", "detailBody", "penList", "auditFile", "auditPen", "auditSummary", "auditTimeline",
    }
    assert required.issubset(set(parser.ids))
    assert parser.scripts == 1


def test_pen_review_data_url_resolves_to_saved_replay_output():
    source = PAGE.read_text(encoding="utf-8")
    match = re.search(r'const DATA_URL="([^"]+)"', source)
    assert match, "review page must declare its data URL"
    data_path = (PAGE.parent / match.group(1)).resolve()
    assert data_path.is_relative_to(REPO_ROOT)
    assert data_path.name == "chan_600000_2024-01-01_2026-12-25_replayed.json"
    assert data_path.parent == (REPO_ROOT / "backend" / "results").resolve()


@pytest.mark.skipif(shutil.which("node") is None, reason="Node.js is not installed")
def test_pen_review_inline_javascript_passes_node_syntax_check():
    source = PAGE.read_text(encoding="utf-8")
    scripts = re.findall(r"<script>(.*?)</script>", source, flags=re.DOTALL)
    assert len(scripts) == 1

    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".js", encoding="utf-8", delete=False
    ) as handle:
        handle.write(scripts[0])
        script_path = Path(handle.name)

    try:
        result = subprocess.run(
            ["node", "--check", str(script_path)],
            capture_output=True,
            text=True,
            check=False,
        )
        assert result.returncode == 0, result.stderr
    finally:
        script_path.unlink(missing_ok=True)


def test_fractal_markers_take_click_priority_over_pen_lines():
    source = PAGE.read_text(encoding="utf-8")
    handler_start = source.index('canvas.addEventListener("click",e=>{')
    fractal_hit = source.index("hitFractals.forEach", handler_start)
    segment_hit = source.index("hitSegments.forEach", handler_start)
    fractal_select = source.index("showFractal(fractalBest)", fractal_hit)
    pen_select = source.index("showPen(best)", segment_hit)

    assert handler_start < fractal_hit < segment_hit
    assert fractal_select < segment_hit
    assert pen_select > segment_hit



def test_chart_drag_suppresses_followup_click_selection():
    source = PAGE.read_text(encoding="utf-8")
    assert "dragMoved=false,suppressClick=false" in source
    assert "if(dragging&&dragMoved)suppressClick=true" in source
    assert "if(Math.abs(dx)>3)dragMoved=true" in source
    assert 'if(suppressClick){suppressClick=false;return}if(dragging)return' in source



def test_trace_related_fractals_are_rendered_as_safe_navigation_links():
    source = PAGE.read_text(encoding="utf-8")
    assert 'data-fractal-index="' in source
    assert 'class="trace-link"' in source
    assert 'showFractal(i)' in source
    assert 'addEventListener("click",e=>{const b=e.target.closest("button[data-fractal-index]")' in source
    assert 'esc(e.reason)' in source



def test_trace_navigation_brings_offscreen_fractal_into_view():
    source = PAGE.read_text(encoding="utf-8")
    assert "rawIndex=Math.round(fractalRaw(f))" in source
    assert "if(rawIndex<start||rawIndex>end)" in source
    assert "suppressClick=false;dragging=true" in source



def test_trace_review_exposes_all_state_transition_relationship_links():
    source = PAGE.read_text(encoding="utf-8")
    for label, field in (
        ("当前锚点", "anchor_fractal_index"),
        ("配对分型", "paired_fractal_index"),
        ("保留分型", "kept_fractal_index"),
        ("被替换分型", "replaced_fractal_index"),
        ("替代分型", "replacement_fractal_index"),
        ("暂存分型", "pending_fractal_index"),
        ("解决分型", "resolver_fractal_index"),
        ("笔起点", "start_fractal_index"),
    ):
        assert f'["{label}",e.{field}]' in source
