"""Engine features and mobile devices.

Run in every engine:  pytest -m e2e tests/e2e --browser chromium --browser firefox --browser webkit
- CSS color-mix() and the self-hosted Heebo font are really used (not only declared).
- The Pyodide states: slow loading, a failed download, a worker that does not start.
  The worker script is replaced through page.route, so the tests need no network.
- Phones and tablets (Playwright device emulation: iPhone on WebKit, Pixel on Chromium,
  portrait and landscape): no horizontal overflow, the graph, the DFA editor by touch.
"""
import pytest
from playwright.sync_api import expect

pytestmark = pytest.mark.e2e

LOAD_ERROR = "⚠️ לא הצלחנו לטעון את פייתון בדפדפן. בדקו את החיבור לאינטרנט ונסו שוב."
LOADING = "⏳ טוען פייתון בדפדפן (בפעם הראשונה זה לוקח כמה שניות)…"


# ---------------- CSS and fonts in this engine ----------------

def test_color_mix_and_heebo_are_used(page, server, console_errors):
    page.goto(server + "/automata/module/1")
    page.locator('.tp-tab[data-tab="exercises"]').click()
    assert page.evaluate("CSS.supports('color', 'color-mix(in srgb, red 50%, blue)')")
    # a color-mix() border really resolves (the solved/started chips use it)
    border = page.locator(".tp-ext-badge").first.evaluate("el => getComputedStyle(el).borderTopColor")
    assert border not in ("", "rgba(0, 0, 0, 0)") and "color-mix" not in border
    # Heebo: the Hebrew and Latin subsets are downloaded and used for the text
    page.evaluate("document.fonts.ready")
    page.wait_for_function("() => [...document.fonts].filter(f => f.family.replace(/\"/g, '') === 'Heebo' && f.status === 'loaded').length >= 2")
    assert page.evaluate("document.fonts.check('16px Heebo', 'שלום abc')")
    family = page.locator("body").evaluate("el => getComputedStyle(el).fontFamily")
    assert family.replace('"', "").startswith("Heebo")
    assert console_errors == []


def test_graphs_draw_in_this_engine(page, server, console_errors):
    page.goto(server + "/")
    page.wait_for_function("() => document.getElementById('home-graph').tpGraph")
    assert page.locator("#home-graph").evaluate("el => el.tpGraph.counts()") == {"states": 2, "transitions": 4}
    page.goto(server + "/automata/module/2")
    page.locator('.tp-tab[data-tab="examples"]').click()
    graph = page.locator("#graph-a2-x3 .tp-graph")
    expect(graph.locator("canvas").first).to_be_attached()
    size = graph.evaluate("el => { const c = el.querySelector('canvas'); return [c.width, c.height]; }")
    assert size[0] > 100 and size[1] > 100  # the canvas has a real size
    assert console_errors == []


# ---------------- Pyodide: slow, failing, not starting ----------------

FAKE_WORKER = """
self.onmessage = () => {
  postMessage({type: 'loading'});
  setTimeout(() => {
    %s
  }, %d);
};
"""


def open_playground(page, server):
    page.goto(server + "/module/3")
    page.locator('.tp-tab[data-tab="exercises"]').click()
    expect(page.locator("#run-code")).to_be_visible()


def fake_worker(page, body, delay_ms):
    page.route("**/static/js/py-worker.js", lambda route: route.fulfill(
        status=200, content_type="text/javascript", body=FAKE_WORKER % (body, delay_ms)))


def test_pyodide_slow_loading_shows_the_loading_state(page, server, console_errors):
    fake_worker(page, "postMessage({type: 'started'}); postMessage({type: 'stdout', text: 'hi\\n'}); postMessage({type: 'done'});", 2500)
    open_playground(page, server)
    page.locator("#run-code").click()
    status = page.locator("#run-status")
    expect(status).to_have_text(LOADING)
    expect(status).to_have_class("tp-run-status is-loading")
    expect(page.locator("#run-code")).to_be_disabled()
    expect(page.locator("#stop-code")).to_be_enabled()
    expect(page.locator("#output")).to_have_text("hi", timeout=10_000)
    expect(status).to_have_class("tp-run-status")
    expect(page.locator("#run-code")).to_be_enabled()
    assert console_errors == []


def test_pyodide_download_failure_shows_the_error(page, server, console_errors):
    fake_worker(page, "postMessage({type: 'load_error', message: 'NetworkError: pyodide.js'});", 600)
    open_playground(page, server)
    page.locator("#run-code").click()
    expect(page.locator("#run-status")).to_have_class("tp-run-status is-loading")
    message = page.locator("#output .tp-run-message")
    expect(message).to_have_text(LOAD_ERROR)
    expect(message).to_have_class("tp-run-message is-error")
    expect(page.locator("#run-status")).to_have_text("")
    expect(page.locator("#run-code")).to_be_enabled()  # the student can try again
    assert console_errors == []


def test_pyodide_cdn_unreachable_with_the_real_worker(page, server, browser_name):
    # the real py-worker.js, with the CDN blocked: importScripts fails inside the worker
    if browser_name != "chromium":
        pytest.skip("Playwright intercepts requests made by a dedicated worker only in Chromium")
    page.route("https://cdn.jsdelivr.net/pyodide/**", lambda route: route.abort())
    open_playground(page, server)
    page.locator("#run-code").click()
    expect(page.locator("#output .tp-run-message")).to_have_text(LOAD_ERROR, timeout=20_000)
    expect(page.locator("#run-code")).to_be_enabled()


def test_worker_that_does_not_start_shows_the_error(page, server):
    page.route("**/static/js/py-worker.js", lambda route: route.fulfill(status=404, body="not found"))
    open_playground(page, server)
    page.locator("#run-code").click()
    expect(page.locator("#output .tp-run-message")).to_have_text(LOAD_ERROR, timeout=10_000)
    expect(page.locator("#run-code")).to_be_enabled()


# ---------------- phones and tablets ----------------

DEVICES = ["iPhone 13", "iPhone 13 landscape", "Pixel 7", "Pixel 7 landscape", "iPad (gen 7)"]
PAGES = ["/", "/modules", "/module/1", "/automata", "/automata/module/1", "/automata/exercises", "/about",
         "/automaton", "/nfa", "/pda", "/tm"]


@pytest.fixture
def device_page(playwright, browser_name, request):
    """A page on the emulated device, in the device's own engine (WebKit for Apple, Chromium for Android).
    Runs once per device, from the Chromium run of the suite."""
    if browser_name != "chromium":
        pytest.skip("device emulation runs once, from the Chromium run")
    spec = dict(playwright.devices[request.param])
    engine = getattr(playwright, spec.pop("default_browser_type"))
    browser = engine.launch()
    context = browser.new_context(**spec)
    page = context.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    yield page, errors
    context.close()
    browser.close()


@pytest.mark.parametrize("device_page", DEVICES, indirect=True)
def test_device_pages_fit_the_screen(device_page, server):
    page, errors = device_page
    width = page.viewport_size["width"]
    for path in PAGES:
        page.goto(server + path)
        page.wait_for_load_state("networkidle")
        if page.locator('script[src*="cdn.tailwindcss.com"]').count():
            page.wait_for_function("() => [...document.querySelectorAll('style')].some(s => s.textContent.includes('--tw-'))")
        assert page.evaluate("document.documentElement.scrollWidth") <= width, path
    assert errors == []


@pytest.mark.parametrize("device_page", DEVICES, indirect=True)
def test_device_graph_and_editor_by_touch(device_page, server):
    page, errors = device_page
    page.goto(server + "/")
    page.wait_for_function("() => document.getElementById('home-graph').tpGraph")
    page.goto(server + "/automata/exercises?q=a1-01")
    page.locator("#ex-a1-01 .open-editor").tap()
    editor = page.locator("#dfa-editor-a1-01")
    editor.locator(".dfa-states").fill("s, yes")
    editor.locator(".dfa-apply").tap()
    editor.get_by_label("מצב מקבל: yes").tap()
    editor.locator('select.dfa-target[data-from="s"][data-symbol="1"]').select_option("yes")
    editor.locator('select.dfa-target[data-from="yes"][data-symbol="0"]').select_option("yes")
    editor.locator('select.dfa-target[data-from="yes"][data-symbol="1"]').select_option("yes")
    preview = editor.locator(".tp-graph--preview")
    page.wait_for_function("() => document.querySelector('#dfa-editor-a1-01 .tp-graph--preview').tpGraph")
    assert preview.evaluate("el => el.tpGraph.counts()") == {"states": 2, "transitions": 3}
    editor.locator(".dfa-check").tap()
    expect(editor.locator(".tp-dfa-result")).to_have_class("tp-dfa-result is-correct")
    # the table scrolls inside its own box on narrow screens, the page does not
    assert page.evaluate("document.documentElement.scrollWidth") <= page.viewport_size["width"]
    assert errors == []
