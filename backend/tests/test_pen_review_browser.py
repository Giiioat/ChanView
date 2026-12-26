from __future__ import annotations

import functools
import json
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

playwright = pytest.importorskip("playwright.sync_api")
from playwright.sync_api import sync_playwright


REPO_ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def review_page():
    handler = functools.partial(SimpleHTTPRequestHandler, directory=str(REPO_ROOT))
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page(viewport={"width": 1440, "height": 1000})
            dataset = {}

            def add_mock_trace(route):
                response = route.fetch()
                payload = response.json()
                last_index = payload["pens"][-1]["end_fractal_index"]
                payload["pen_trace"] = [{
                    "fractal_index": last_index,
                    "center_index": payload["fractals"][last_index]["center_index"],
                    "kind": payload["fractals"][last_index]["kind"],
                    "date": payload["fractals"][last_index]["center_start_date"],
                    "price": str(payload["fractals"][last_index]["high"]),
                    "action": "pending",
                    "reason": "<img src=x onerror=alert(1)> mocked trace reason",
                    "anchor_fractal_index": 0,
                    "pending_fractal_index": 1,
                    "resolver_fractal_index": 2,
                    "replaced_fractal_index": 3,
                    "replacement_fractal_index": last_index,
                    "start_fractal_index": 4,
                    "center_gap": 5,
                }]
                dataset.update(payload)
                route.fulfill(response=response, body=json.dumps(payload, ensure_ascii=False))

            page.route("**/chan_600000_2024-01-01_2026-12-25_replayed.json", add_mock_trace)
            page.goto(f"http://127.0.0.1:{server.server_port}/frontend/pen_review.html")
            page.locator("#subtitle").wait_for()
            page.wait_for_function("document.querySelector('#subtitle').textContent.includes('600000')")
            # init() updates the subtitle before it finishes selecting the initial pen.
            page.wait_for_function(
                "() => document.querySelector('#detailTitle').textContent.startsWith('第 ') "
                "&& document.querySelectorAll('.pen-chip').length > 0"
            )
            page._chan_dataset = dataset
            yield page
            browser.close()
    finally:
        server.shutdown()
        thread.join(timeout=2)
        server.server_close()


def test_review_page_loads_real_dataset_and_draws_chart(review_page):
    page = review_page
    assert page.locator("#chart").evaluate("(el) => el.width > 0 && el.height > 0")
    assert "原始K线" in page.locator("#stats").inner_text()
    assert page.locator(".pen-chip").count() > 0


def test_date_range_volume_and_zoom_controls_work(review_page):
    page = review_page
    page.locator("#rangeStart").fill("2025-07-29")
    page.locator("#rangeEnd").fill("2025-09-15")
    page.locator("#applyRange").click()
    label = page.locator("#rangeLabel").inner_text()
    assert "2025-07-29" in label
    assert "2025-09-15" in label
    assert "35 根原始K线" in label

    volume = page.locator("#showVolume")
    volume.check()
    assert volume.is_checked()
    volume.uncheck()

    slider = page.locator("#windowSize")
    slider.evaluate("(el) => { el.value = '20'; el.dispatchEvent(new Event('input', {bubbles:true})); }")
    assert slider.input_value() == "20"


def test_dragging_chart_does_not_select_a_pen(review_page):
    page = review_page
    detail = page.locator("#detailTitle")
    before = detail.inner_text()
    canvas = page.locator("#chart")
    box = canvas.bounding_box()
    assert box is not None
    page.mouse.move(box["x"] + box["width"] * 0.45, box["y"] + box["height"] * 0.45)
    page.mouse.down()
    page.mouse.move(box["x"] + box["width"] * 0.60, box["y"] + box["height"] * 0.45, steps=5)
    page.mouse.up()
    assert detail.inner_text() == before



def test_trace_link_navigation_scrolls_to_related_fractal_and_escapes_text(review_page):
    page = review_page
    dataset = page._chan_dataset
    fractal_index = dataset["pens"][-1]["end_fractal_index"]
    fractal = dataset["fractals"][fractal_index]
    raw = dataset["raw_klines"]
    raw_index = fractal["center_start_raw_index"]
    field = "high" if fractal["kind"] == "top" else "low"
    target = float(fractal[field])
    raw_index = min(
        range(fractal["center_start_raw_index"], fractal["center_end_raw_index"] + 1),
        key=lambda i: abs(float(raw[i][field]) - target),
    )

    # The initial viewport is the latest 180 raw bars, matching the page defaults.
    end = len(raw) - 1
    visible = 180
    start = max(0, end - visible + 1)
    visible_bars = raw[start:end + 1]
    lo = min(float(item["low"]) for item in visible_bars)
    hi = max(float(item["high"]) for item in visible_bars)
    pad = (hi - lo) * 0.07 or 0.1
    lo -= pad
    hi += pad

    canvas = page.locator("#chart")
    box = canvas.bounding_box()
    assert box is not None
    width = box["width"]
    height = box["height"]
    left, right = 58, width - 68
    top, bottom = 24, height - 52
    x = left + (raw_index - start) / (end - start or 1) * (right - left)
    y = bottom - (target - lo) / (hi - lo) * (bottom - top)
    page.mouse.click(box["x"] + x, box["y"] + y)

    assert page.locator("#detailTitle").inner_text().startswith(f"分型 {fractal_index}")
    trace = page.locator("#traceEvents")
    assert "mocked trace reason" in trace.inner_text()
    for label, index in (
        ("当前锚点", 0), ("暂存分型", 1), ("解决分型", 2),
        ("被替换分型", 3), ("替代分型", fractal_index), ("笔起点", 4),
    ):
        assert trace.locator(f'button[data-fractal-index="{index}"]').filter(
            has_text=label
        ).count() == 1
    assert "<img" in trace.inner_text()
    assert trace.locator("img").count() == 0

    trace.locator('button[data-fractal-index="0"]').click()
    assert page.locator("#detailTitle").inner_text().startswith("分型 0")
    assert "2024-01-02" in page.locator("#rangeLabel").inner_text()



def test_audit_report_upload_renders_per_pen_revision_timeline(review_page):
    page = review_page
    report = {
        "raw_kline_count": 20,
        "summary": {
            "endpoint_revision_count": 1,
            "status_only_modifications": 1,
            "endpoint_revision_invariant_violations": [],
        },
        "change_snapshots": [{
            "raw_count": 12,
            "as_of_date": "2024-01-08",
            "changes": [{
                "type": "modified",
                "changed_fields": ["end_endpoint"],
                "identity": {"direction": "up", "start_date": "2024-01-01"},
                "before": {"end_date": "2024-01-05", "end_price": "12", "status": "confirmed"},
                "after": {"end_date": "2024-01-08", "end_price": "13", "status": "confirmed"},
            }],
        }],
    }
    page.locator("#auditFile").set_input_files({
        "name": "audit.json",
        "mimeType": "application/json",
        "buffer": json.dumps(report).encode(),
    })
    # FileReader.onload is asynchronous; wait for the import result before asserting.
    page.wait_for_function(
        "() => document.querySelector('#auditSummary').textContent.includes('已加载 audit.json')"
    )
    assert "端点替换 1 次" in page.locator("#auditSummary").inner_text()
    select = page.locator("#auditPen")
    assert not select.is_disabled()
    select.select_option("up|2024-01-01")
    assert "向上笔" in page.locator("#auditTitle").inner_text()
    assert "2024-01-05" in page.locator("#auditTimeline").inner_text()
    assert "2024-01-08" in page.locator("#auditTimeline").inner_text()
