"""
Schema checks for static/content. Known content defects are marked xfail(strict=True)
so the suite flips to XPASS (and fails) the moment the content is fixed, prompting
removal of the marker.
"""
import html
import json
import re
from pathlib import Path

import pytest

CONTENT = Path(__file__).resolve().parent.parent / "static" / "content"
LEVELS = {"מתחילים", "בינוני", "מתקדם"}
QUESTIONS_PER_QUIZ = 10
MIN_EXERCISES_PER_MODULE = 10  # some modules have extra exercises for added topics

# Known defects (see PROJECT_OVERVIEW.md). Empty these as content gets fixed.
KNOWN_ID_MISMATCH = set()
KNOWN_EXAMPLE_SHAPE = set()
KNOWN_SHORT_QUIZ = set()
KNOWN_TITLE_MISMATCH = set()


def _load(path):
    return json.loads(path.read_text(encoding="utf-8"))


INDEX = _load(CONTENT / "index.json")
IDS = [m["id"] for m in INDEX]


def _ids(known, reason):
    return [
        pytest.param(i, marks=pytest.mark.xfail(strict=True, reason=reason)) if i in known else i
        for i in IDS
    ]


def module(i):
    return _load(CONTENT / f"module-{i}" / "module.json")


# ---------------- index.json ----------------

def test_index_shape():
    assert isinstance(INDEX, list) and INDEX
    for m in INDEX:
        assert set(m) == {"id", "title", "level"}
        assert isinstance(m["id"], int) and m["title"].strip()
        assert m["level"] in LEVELS


def test_index_ids_are_contiguous():
    # module.js navigates prev/next with id±1 and uses len(index) as the last id
    assert IDS == list(range(1, len(IDS) + 1))


def test_every_index_entry_has_a_folder_and_vice_versa():
    folders = {int(p.name.split("-")[1]) for p in CONTENT.glob("module-*") if p.is_dir()}
    assert folders == set(IDS)


# ---------------- module.json ----------------

@pytest.mark.parametrize("i", IDS)
def test_module_top_level_keys(i):
    m = module(i)
    assert {"id", "title", "theoryHTML", "examples", "exercises", "quizzes"} <= set(m)
    assert m["theoryHTML"].strip()


@pytest.mark.parametrize("i", _ids(KNOWN_ID_MISMATCH, "module-19/module.json has id 15"))
def test_module_id_matches_folder(i):
    assert module(i)["id"] == i


@pytest.mark.parametrize("i", _ids(KNOWN_EXAMPLE_SHAPE, "module 19 examples are {title, code} objects; module.js renders [object Object]"))
def test_examples_are_html_strings(i):
    ex = module(i)["examples"]
    assert ex and all(isinstance(e, str) and e.strip() for e in ex)


@pytest.mark.parametrize("i", IDS)
def test_code_blocks_have_consistent_indentation(i):
    """Catches stray leading spaces (e.g. ' k = 3') that break copied code."""
    m = module(i)
    for blob in [m["theoryHTML"], *m["examples"]]:
        for code in re.findall(r"<code>(.*?)</code>", blob, re.S):
            for line in html.unescape(code).split("\n"):
                indent = len(line) - len(line.lstrip(" "))
                assert not line.strip() or indent % 4 == 0, line


@pytest.mark.parametrize("i", IDS)
def test_exercises_shape(i):
    ex = module(i)["exercises"]
    assert len(ex) >= MIN_EXERCISES_PER_MODULE
    for e in ex:
        assert set(e) == {"question", "solution"}
        assert e["question"].strip() and e["solution"].strip()


@pytest.mark.parametrize("i", IDS)
def test_quizzes_shape_and_answer_in_range(i):
    quizzes = module(i)["quizzes"]
    assert quizzes
    for q in quizzes:
        assert q["title"].strip() and q["questions"]
        for qq in q["questions"]:
            assert qq["question"].strip()
            assert len(qq["options"]) >= 2 and all(str(o).strip() for o in qq["options"])
            assert isinstance(qq["answer"], int) and 0 <= qq["answer"] < len(qq["options"])
            assert len(set(map(str, qq["options"]))) == len(qq["options"]), "duplicate options"
            # optional: the question's code, shown as a block under the question (multi-line Python)
            assert set(qq) <= {"question", "code", "options", "answer", "explanation"}, set(qq)
            if "code" in qq:
                assert qq["code"].strip() and "\n" in qq["code"]
                compile(qq["code"], f"module-{i} quiz", "exec")  # valid Python


@pytest.mark.parametrize("i", _ids(KNOWN_SHORT_QUIZ, "module 19 quizzes have 3 questions instead of 10"))
def test_quiz_question_count(i):
    assert [len(q["questions"]) for q in module(i)["quizzes"]] == [QUESTIONS_PER_QUIZ] * 2


@pytest.mark.parametrize("i", _ids(KNOWN_TITLE_MISMATCH, "title in index.json differs from module.json"))
def test_title_matches_index(i):
    expected = next(m["title"] for m in INDEX if m["id"] == i)
    assert module(i)["title"] == expected


# ---------------- the course's Python actually runs ----------------

def _blocks(i):
    m = module(i)
    sources = [m.get("theoryHTML", "")] + [e for e in m["examples"] if isinstance(e, str)]
    return [html.unescape(b) for src in sources for b in re.findall(r"<pre[^>]*><code>(.*?)</code></pre>", src, re.S)]


@pytest.mark.parametrize("i", IDS)
def test_code_blocks_and_solutions_compile(i):
    # every code block, solution and quiz snippet is valid Python (syntax only, nothing runs)
    for n, block in enumerate(_blocks(i)):
        compile(block, f"module-{i} block {n}", "exec")
    for n, ex in enumerate(module(i)["exercises"]):
        compile(ex["solution"], f"module-{i} solution {n + 1}", "exec")
