import json
from pathlib import Path

import pytest
from playwright.sync_api import expect

pytestmark = pytest.mark.e2e

ROOT = Path(__file__).resolve().parents[2]
INDEX = json.loads((ROOT / "static" / "content" / "index.json").read_text(encoding="utf-8"))


def test_lists_all_19_modules_grouped_by_level(page, server, console_errors):
    page.goto(server + "/modules")
    items = page.locator("#modules-list .tp-list-item")
    expect(items).to_have_count(19)
    expect(page.locator("#modules-list h3.tp-section-title")).to_have_text(["מתחילים", "בינוני", "מתקדם"])
    # every entry links to its module page
    hrefs = items.locator("a").evaluate_all("els => els.map(a => a.getAttribute('href'))")
    assert sorted(hrefs, key=lambda h: int(h.rsplit("/", 1)[1])) == [f"/module/{i}" for i in range(1, 20)]
    assert console_errors == []


def test_search_by_title_and_id(page, server, console_errors):
    page.goto(server + "/modules")
    search = page.locator("#search")

    search.fill("רקורסיה")
    expect(page.locator("#modules-list .tp-list-item")).to_have_count(1)
    expect(page.locator("#modules-list .tp-list-item a")).to_have_attribute("href", "/module/15")

    search.fill("11")
    expect(page.locator("#modules-list .tp-list-item")).to_have_count(1)
    expect(page.locator("#modules-list .tp-list-item a")).to_have_attribute("href", "/module/11")

    search.fill("zzz-not-there")
    expect(page.locator("#modules-list")).to_contain_text("לא נמצאו מודולים")

    search.fill("")
    expect(page.locator("#modules-list .tp-list-item")).to_have_count(19)
    assert console_errors == []


@pytest.mark.parametrize("level", ["מתחילים", "בינוני", "מתקדם"])
def test_filter_by_level(page, server, level):
    page.goto(server + "/modules")
    page.locator(f'#filters button[data-level="{level}"]').click()
    expected = [m["id"] for m in INDEX if m["level"] == level]
    items = page.locator("#modules-list .tp-list-item")
    expect(items).to_have_count(len(expected))
    expect(items.locator(".tp-level-badge")).to_have_text([level] * len(expected))
    page.locator('#filters button[data-level="all"]').click()
    expect(items).to_have_count(19)


def test_home_links_to_labs(page, server):
    page.goto(server + "/modules")
    for href in ("/automaton", "/pda", "/tm"):
        expect(page.locator(f'header a[href="{href}"]')).to_be_visible()
