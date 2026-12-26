from __future__ import annotations

import functools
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
            page.goto(f"http://127.0.0.1:{server.server_port}/frontend/pen_review.html")
            page.locator("#subtitle").wait_for()
            page.wait_for_function("document.querySelector('#subtitle').textContent.includes('600000')")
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
