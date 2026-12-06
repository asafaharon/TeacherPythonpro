"""NFA lab routes: the page, /nfa/simulate and /nfa/subset (no AI involved)."""
import json
import re

import pytest

from services.nfa_lab import PRESETS

ENDS_01 = {"alphabet": ["0", "1"], "states": ["p", "q", "r"], "start_state": "p", "accept_states": ["r"],
           "transitions": {"p": {"0": ["p", "q"], "1": ["p"]}, "q": {"1": ["r"]}}}


def test_page_is_rtl_light_only_and_lists_the_presets(client):
    r = client.get("/nfa")
    assert r.status_code == 200
    html = r.text
    assert '<html lang="he" dir="rtl" data-theme="light">' in html  # labs stay light
    assert "cdn.tailwindcss.com" not in html
    presets = json.loads(re.search(r'<script type="application/json" id="nfaPresets">(.*?)</script>', html, re.S).group(1))
    assert [p["id"] for p in presets] == [p["id"] for p in PRESETS]
    assert "regex" not in presets[0]
    for needle in ('id="nfaEditor"', 'id="nfaGraph"', 'id="stepsBody"', 'id="subsetTable"', 'aria-live="polite"'):
        assert needle in html


def test_simulate(client):
    r = client.post("/nfa/simulate", json={"automaton": ENDS_01, "word": "1101"})
    assert r.status_code == 200
    data = r.json()
    assert data["ok"] and data["accepted"] and data["final"] == ["p", "r"]
    assert [s["after"] for s in data["steps"]] == [["p"], ["p"], ["p", "q"], ["p", "r"]]
    assert data["automaton"]["type"] == "NFA"


def test_subset(client):
    data = client.post("/nfa/subset", json={"automaton": ENDS_01}).json()
    assert data["ok"] and [r["name"] for r in data["rows"]] == ["{p}", "{p, q}", "{p, r}"]
    assert data["dfa"]["accept_states"] == ["{p, r}"]


@pytest.mark.parametrize("url, body, message", [
    ("/nfa/simulate", {"automaton": ENDS_01, "word": "0a"}, "התו a"),
    ("/nfa/simulate", {"automaton": {**ENDS_01, "start_state": "z"}, "word": ""}, "מצב התחלה"),
    ("/nfa/subset", {"automaton": {**ENDS_01, "transitions": {"p": {"0": ["zz"]}}}}, "zz"),
    ("/nfa/subset", {"automaton": {**ENDS_01, "alphabet": []}}, "אלפבית"),
])
def test_invalid_input_is_400_with_hebrew(client, url, body, message):
    r = client.post(url, json=body)
    assert r.status_code == 400
    assert r.json()["ok"] is False and message in r.json()["message"]


@pytest.mark.parametrize("url, body", [
    ("/nfa/simulate", {"word": "0"}),
    ("/nfa/simulate", {"automaton": ENDS_01, "word": "0" * 201}),
    ("/nfa/subset", {}),
    ("/nfa/subset", {"automaton": "x"}),
])
def test_malformed_body_is_422(client, url, body):
    assert client.post(url, json=body).status_code == 422


def test_routes_need_no_ai(client, fake_openai):
    client.post("/nfa/simulate", json={"automaton": ENDS_01, "word": "01"})
    client.post("/nfa/subset", json={"automaton": ENDS_01})
    assert all(not f.calls for f in fake_openai.values())


@pytest.mark.parametrize("page", ["/", "/automata", "/automaton", "/pda", "/tm", "/nfa"])
def test_nfa_lab_is_linked(client, page):
    assert 'href="/nfa"' in client.get(page).text
