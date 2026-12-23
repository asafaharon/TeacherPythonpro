from pathlib import Path
import copy
import re
import json
import warnings
from unittest.mock import AsyncMock

import pytest

from services import automaton_service
from services.tm_language_library import get_language


# ================= pages =================

@pytest.mark.parametrize("path", ["/", "/modules", "/module/1", "/module/19", "/automaton", "/pda", "/tm"])
def test_pages_return_200(client, path):
    r = client.get(path)
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/html")


def test_dashboard_is_hidden_until_there_is_real_data(client):
    assert client.get("/dashboard").status_code == 404


def test_module_page_passes_module_id(client):
    assert client.get("/module/7").status_code == 200


def test_module_page_rejects_non_int(client):
    assert client.get("/module/abc").status_code == 404  # the not-found page (tests/test_not_found.py)


@pytest.mark.parametrize("path", ["/pda", "/tm"])
def test_pages_use_current_template_response_signature(client, path):
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        client.get(path)
    deprecated = [w for w in caught if issubclass(w.category, DeprecationWarning) and "name" in str(w.message)]
    assert not deprecated, [str(w.message) for w in deprecated]


def test_static_content_served(client):
    r = client.get("/static/content/index.json")
    assert r.status_code == 200 and len(r.json()) == 19


# ================= /ask_ai =================

def test_ask_ai_ok(client, fake_openai):
    fake = fake_openai["ai_service"].queue("  print מדפיס למסך  ")
    r = client.post("/ask_ai", json={"question": "מה עושה print?", "module_id": 1})
    assert r.status_code == 200 and r.json() == {"answer": "print מדפיס למסך"}
    user_msg = fake.calls[0]["messages"][1]["content"]
    assert "מה עושה print?" in user_msg and "Module:" in user_msg


def test_ask_ai_uses_chat_model(client, fake_openai):
    from services.models_config import DEFAULT_MODELS
    fake = fake_openai["ai_service"].queue("x")
    client.post("/ask_ai", json={"question": "q", "module_id": 1})
    call = fake.calls[0]
    assert call["model"] == DEFAULT_MODELS["ai_chat"] and call["max_tokens"] == 400


def test_ask_ai_empty_question_400(client):
    r = client.post("/ask_ai", json={"question": "   "})
    assert r.status_code == 400


def test_ask_ai_rate_limit(client, fake_openai):
    fake_openai["ai_service"].queue(*["ok"] * 10)
    for _ in range(10):
        assert client.post("/ask_ai", json={"question": "q"}).status_code == 200
    r = client.post("/ask_ai", json={"question": "q"})
    assert r.status_code == 429 and "10" in r.json()["detail"]


def test_ask_ai_rate_limit_counts_empty_questions(client):
    """Documents ACTUAL behaviour: the limit is checked before validation."""
    for _ in range(10):
        assert client.post("/ask_ai", json={"question": ""}).status_code == 400
    assert client.post("/ask_ai", json={"question": ""}).status_code == 429


def test_ask_ai_api_error_500(client, fake_openai):
    fake_openai["ai_service"].queue(RuntimeError("quota"))
    r = client.post("/ask_ai", json={"question": "q"})
    assert r.status_code == 500 and "quota" in r.json()["detail"]


@pytest.mark.parametrize("body", [b"{not json", b"", b"\xff\xfe"])
def test_ask_ai_malformed_json_is_400(client, body):
    r = client.post("/ask_ai", content=body, headers={"Content-Type": "application/json"})
    assert r.status_code == 400 and "JSON" in r.json()["detail"]


@pytest.mark.parametrize("payload", [["q"], "q", 5])
def test_ask_ai_non_object_body_is_400(client, payload):
    assert client.post("/ask_ai", json=payload).status_code == 400


def test_ask_ai_bad_module_id_is_400(client):
    assert client.post("/ask_ai", json={"question": "q", "module_id": "abc"}).status_code == 400


# ================= /generate_automaton =================

@pytest.fixture
def dfa_pipeline(monkeypatch, ends_with_1_dfa):
    monkeypatch.setattr(automaton_service, "check_language_regularity", AsyncMock(return_value={"is_regular": True}))
    monkeypatch.setattr(automaton_service, "build_language_spec", AsyncMock(return_value={"accepted_examples": ["1"], "rejected_examples": ["0"]}))
    monkeypatch.setattr(automaton_service, "build_dfa_from_spec", AsyncMock(return_value=dict(ends_with_1_dfa)))


def test_generate_automaton_ok(client, dfa_pipeline):
    r = client.post("/generate_automaton", data={"description": "מסתיימות ב-1"})
    assert r.status_code == 200
    body = r.json()
    assert body["type"] == "DFA" and body["status"] == "high_confidence"


def test_generate_automaton_non_regular(client, monkeypatch):
    monkeypatch.setattr(automaton_service, "check_language_regularity", AsyncMock(return_value={"is_regular": False, "reason": "r"}))
    body = client.post("/generate_automaton", data={"description": "a^n b^n"}).json()
    assert body["status"] == "non_regular_language" and body["type"] == "none"


def test_generate_automaton_full_pipeline_with_fake_openai(client, fake_openai, ends_with_1_dfa):
    fake_openai["language_spec_service"].queue(
        {"is_regular": True, "reason": ""},
        {"alphabet": ["0", "1"], "accepted_examples": ["1"], "rejected_examples": ["0"]},
    )
    fake_openai["automaton_service"].queue(ends_with_1_dfa)
    body = client.post("/generate_automaton", data={"description": "x"}).json()
    assert body["accuracy"] == 100


def test_generate_automaton_missing_form_422(client):
    assert client.post("/generate_automaton", data={}).status_code == 422


# ================= /pda/* =================

def test_pda_generate(client, fake_openai, anbn_pda):
    fake_openai["pda_service"].queue(anbn_pda)
    r = client.post("/pda/generate", data={"description": "a^n b^n"})
    assert r.status_code == 200 and r.json()["type"] == "PDA"


def test_pda_generate_model_failure_returns_none(client, fake_openai):
    fake_openai["pda_service"].queue("not json at all")
    assert client.post("/pda/generate", data={"description": "x"}).json()["type"] == "none"


def test_pda_generate_missing_form_422(client):
    assert client.post("/pda/generate", data={}).status_code == 422


def test_pda_simulate(client, anbn_pda):
    body = client.post("/pda/simulate", json={"pda": anbn_pda, "word": "aabb"}).json()
    assert body["accepted"] is True and body["trace"][-1]["state"] == "q2"


def test_pda_simulate_missing_word_422(client, anbn_pda):
    assert client.post("/pda/simulate", json={"pda": anbn_pda}).status_code == 422


def test_pda_simulate_tree(client, anbn_pda):
    body = client.post("/pda/simulate/tree", json={"pda": anbn_pda, "word": "ab"}).json()
    assert body["accepted"] is True and body["accepting_path"]


def test_pda_simulate_tree_bad_pda_500(client):
    bad = {"type": "PDA", "states": ["q0"], "start_state": "q0", "accept_states": [], "initial_stack_symbol": "Z",
           "transitions": [{"from": "q0"}]}
    r = client.post("/pda/simulate/tree", json={"pda": bad, "word": ""})
    assert r.status_code == 500 and r.json()["accepted"] is False


def test_pda_generate_and_simulate_tree(client, fake_openai, anbn_pda):
    fake_openai["pda_service"].queue(anbn_pda)
    body = client.post("/pda/generate_and_simulate/tree", json={"description": "x", "word": "ab"}).json()
    assert body["pda"]["type"] == "PDA" and body["result"]["accepted"] is True


def test_pda_generate_and_simulate_tree_none(client, fake_openai):
    fake_openai["pda_service"].queue({"type": "none", "explanation": "not CFL"})
    body = client.post("/pda/generate_and_simulate/tree", json={"description": "x", "word": "ab"}).json()
    assert body["accepted"] is False and "error" in body


# ================= /tm/* =================

@pytest.fixture
def astar_spec():
    return copy.deepcopy(get_language("astar").spec)


def test_tm_generate_ok(client, fake_openai, astar_spec):
    fake_openai["tm_service"].queue({**astar_spec, "explanation_he": "רק a", "examples": {"accepted": ["a"]}})
    body = client.post("/tm/generate", json={"language_description": "only a's"}).json()
    assert body["ok"] is True and body["spec"]["start_state"] == "q0" and body["explanation_he"] == "רק a"


def test_tm_generate_none(client, fake_openai):
    fake_openai["tm_service"].queue({"type": "none", "explanation_he": "לא כריעה"})
    body = client.post("/tm/generate", json={"language_description": "halting problem"}).json()
    assert body["ok"] is False and body["message"] == "לא כריעה"


def test_tm_generate_repairs_once(client, fake_openai, astar_spec):
    fake = fake_openai["tm_service"].queue("```json\n{\"type\": \"TM\", \"states\": []}\n```", astar_spec)
    body = client.post("/tm/generate", json={"language_description": "only a's"}).json()
    assert body["ok"] is True and len(fake.calls) == 2


def test_tm_generate_repair_sends_original_output(client, fake_openai, astar_spec):
    bad_output = '{"type": "TM", "states": []}'
    fake = fake_openai["tm_service"].queue(bad_output, astar_spec)
    client.post("/tm/generate", json={"language_description": "only a's"})
    repair_messages = fake.calls[1]["messages"]
    assistant = [m for m in repair_messages if m["role"] == "assistant"]
    assert assistant and assistant[0]["content"] == bad_output


def test_tm_generate_repair_fails(client, fake_openai):
    fake_openai["tm_service"].queue("garbage", "still garbage")
    body = client.post("/tm/generate", json={"language_description": "only a's"}).json()
    assert body["ok"] is False and body["type"] == "none"


def test_tm_generate_short_description_422(client):
    assert client.post("/tm/generate", json={"language_description": "ab"}).status_code == 422


def test_tm_init_step_run(client, astar_spec):
    init = client.post("/tm/init", json={"spec": astar_spec, "input_str": "a", "window_radius": 3}).json()
    assert init["ok"] and len(init["window"]) == 7
    # config travels as JSON, so tape keys become strings
    assert init["config"]["tape"] == {"0": "a"}

    step = client.post("/tm/step", json={"spec": astar_spec, "config": init["config"]}).json()
    assert step["ok"] and step["config"]["head"] == 1 and step["halted"] is False

    run = client.post("/tm/run", json={"spec": astar_spec, "input_str": "aab"}).json()
    assert run["ok"] and run["accepted"] is False and run["halted"] is True


def test_tm_step_invalid_spec_reports_message(client, astar_spec):
    astar_spec["states"] = []
    body = client.post("/tm/step", json={"spec": astar_spec, "config": {"state": "q0"}}).json()
    assert body["ok"] is False and body["message"] == "צריך להגדיר לפחות מצב אחד."  # Hebrew (tm_checks)


@pytest.mark.parametrize("payload", [
    {"spec": {}, "input_str": "a", "window_radius": 100},
    {"spec": {}, "input_str": "a", "window_radius": 1},
    {"input_str": "a"},
])
def test_tm_init_validation_422(client, payload):
    assert client.post("/tm/init", json=payload).status_code == 422


def test_tm_run_max_steps_bounds_422(client, astar_spec):
    assert client.post("/tm/run", json={"spec": astar_spec, "max_steps": 10_000}).status_code == 422


def test_pda_first_choice_endpoint(client, anbn_pda):
    body = client.post("/pda/simulate/first-choice", json={"pda": anbn_pda, "word": "ab"}).json()
    assert body["accepted"] is True and body["stop_reason"] == "accepted"


def test_pda_first_choice_endpoint_422(client):
    assert client.post("/pda/simulate/first-choice", json={"word": "ab"}).status_code == 422


def test_pda_page_uses_first_choice_demo_and_boolean_selectors(client):
    assert "/static/js/lab-pda.js" in client.get("/pda").text
    html = (Path(__file__).resolve().parent.parent / "static" / "js" / "lab-pda.js").read_text(encoding="utf-8")
    assert "/pda/simulate/first-choice" in html
    # cytoscape [attr] matches false too; [?attr] matches only truthy values
    assert 'node[?accepting]' in html and 'node[?dead]' in html
    assert 'node[accepting]' not in html and 'node[dead]' not in html


# ================= /tm/languages (ready-made machines) =================

def test_tm_languages_list(client):
    body = client.get("/tm/languages").json()
    assert body["ok"] is True
    assert [l["id"] for l in body["languages"]] == ["astar", "even_a", "anbn", "anbncn"]
    assert all("spec" not in l for l in body["languages"])


def test_tm_language_detail(client):
    body = client.get("/tm/languages/anbn").json()
    assert body["ok"] and body["type"] == "TM" and body["spec"]["start_state"] == "qS"
    assert "abab" in body["examples"]["rejected"]


def test_tm_language_unknown_404(client):
    r = client.get("/tm/languages/nope")
    assert r.status_code == 404 and r.json()["ok"] is False


def test_tm_language_spec_is_a_copy(client):
    first = client.get("/tm/languages/astar").json()["spec"]
    first["states"].append("mutated")
    from services.tm_language_library import get_language
    assert "mutated" not in get_language("astar").spec["states"]


@pytest.mark.parametrize("lang_id", ["astar", "even_a", "anbn", "anbncn"])
def test_loaded_example_runs_through_api(client, lang_id):
    """The 'load example' flow end to end: fetch spec, then run every example word via /tm/run."""
    lang = client.get(f"/tm/languages/{lang_id}").json()
    for word, expected in [(w, True) for w in lang["examples"]["accepted"]] + [(w, False) for w in lang["examples"]["rejected"]]:
        run = client.post("/tm/run", json={"spec": lang["spec"], "input_str": word, "max_steps": 5000}).json()
        assert run["ok"] and run["halted"] and run["accepted"] is expected, word


def test_tm_page_has_example_loader(client):
    html = client.get("/tm").text
    for marker in ('id="presetSelect"', 'id="loadPreset"', 'id="tmPresets"', "/static/js/lab-tm.js"):
        assert marker in html
    assert "/tm/languages/" in (Path(__file__).resolve().parent.parent / "static" / "js" / "lab-tm.js").read_text(encoding="utf-8")


# ================= lab pages: shared navigation and DFA quality box =================

@pytest.mark.parametrize("path,name", [("/automaton", "מעבדת DFA"), ("/nfa", "מעבדת NFA"), ("/pda", "מעבדת PDA"),
                                       ("/tm", "מעבדת מכונת טיורינג")])
def test_lab_pages_have_site_shell_and_lab_switcher(client, path, name):
    # the site header + breadcrumbs + a switcher between the labs (templates/_lab_nav.html)
    html = client.get(path).text
    assert 'class="tp-header tp-site-header"' in html
    assert 'id="main"' in html and "/static/css/style.css" in html and 'class="tp-lab-page"' in html
    switch = html[html.index('aria-label="מעבר בין מעבדות"'):]
    switch = switch[:switch.index("</nav>")]
    assert re.findall(r'<a href="([^"]+)" aria-current="page"', switch) == [path]
    for other in {"/automaton", "/nfa", "/pda", "/tm"}:
        assert f'href="{other}"' in switch
    trail = html[html.index('aria-label="פירורי לחם"'):]
    trail = trail[:trail.index("</nav>")]
    assert re.findall(r'<a href="[^"]+">([^<]+)</a>', trail) == ["דף הבית", "מסלול האוטומטים"]
    assert f'<span aria-current="page">{name}</span>' in trail
    # the site nav marks the current lab as well
    site = html[html.index('aria-label="ניווט באתר"'):]
    site = site[:site.index("</nav>")]
    assert re.findall(r'<a href="([^"]+)" aria-current="page"', site) == [path]
    assert html.count("<h1") == 1


def test_automaton_page_shows_warnings_and_note(client):
    # the SPEC check of an AI DFA goes to the shared AI box (lab-kit.js aiCheck)
    assert 'id="aiCheck"' in client.get("/automaton").text
    js = (Path(__file__).resolve().parent.parent / "static" / "js" / "lab-dfa.js").read_text(encoding="utf-8")
    for marker in ("false_accept", "false_reject", "data.note", "K.aiCheck("):
        assert marker in js


def test_favicon_is_204(client):
    assert client.get("/favicon.ico").status_code == 204


# ================= site header + breadcrumbs (templates/_site_header.html, _breadcrumbs.html) =================

@pytest.mark.parametrize("path,current,crumbs", [
    ("/", None, []),  # the landing page: the brand is the current link, no breadcrumbs
    ("/modules", "/modules", ["דף הבית"]),
    ("/module/1", "/modules", ["דף הבית", "מודולי פייתון"]),
    ("/about", "/about", ["דף הבית"]),
    ("/automata", "/automata", ["דף הבית"]),
    ("/automata/module/1", "/automata", ["דף הבית", "מסלול האוטומטים"]),
    ("/automata/exercises", "/automata/exercises", ["דף הבית", "מסלול האוטומטים"]),
])
def test_site_header_and_breadcrumbs(client, path, current, crumbs):
    html = client.get(path).text
    assert 'class="tp-skip" href="#main"' in html and 'id="main"' in html
    brand = html[html.index('class="tp-brand"'):html.index(">", html.index('class="tp-brand"'))]
    assert ('aria-current="page"' in brand) == (path == "/")
    nav = html[html.index('aria-label="ניווט באתר"'):html.index("</nav>", html.index('aria-label="ניווט באתר"'))]
    assert re.findall(r'<a href="([^"]+)" aria-current="page"', nav) == ([current] if current else [])
    for href in ("/modules", "/automata", "/automata/exercises", "/automaton", "/pda", "/tm", "/about"):
        assert f'href="{href}"' in nav
    assert html.count("<h1") == 1  # exactly one page title
    if crumbs:
        trail = html[html.index('aria-label="פירורי לחם"'):]
        trail = trail[:trail.index("</nav>")]
        assert re.findall(r'<a href="[^"]+">([^<]+)</a>', trail) == crumbs
        assert 'aria-current="page"' in trail
    else:
        assert 'aria-label="פירורי לחם"' not in html


@pytest.mark.parametrize("path", ["/", "/modules", "/module/1", "/about", "/automata", "/automata/module/1",
                                  "/automata/exercises", "/automaton", "/pda", "/tm"])
def test_every_page_has_a_mobile_viewport(client, path):
    # without it a phone lays the page out 980px wide and zooms out (found on /automaton)
    assert '<meta name="viewport" content="width=device-width' in client.get(path).text
