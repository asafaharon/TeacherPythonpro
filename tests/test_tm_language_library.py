import itertools
import re

import pytest

from services.tm_language_library import _LANGUAGES, get_language, list_languages
from services.tm_simulator import run_tm, validate_tm_spec

CASES = [
    (lang.id, word, True) for lang in _LANGUAGES for word in lang.examples_accept
] + [
    (lang.id, word, False) for lang in _LANGUAGES for word in lang.examples_reject
]


def _accepts(lang_id, word):
    res = run_tm(get_language(lang_id).spec, word, max_steps=5000)
    assert res["halted"], f"{lang_id} did not halt on {word!r}"
    return res["accepted"]


def test_there_are_four_languages():
    assert [l.id for l in _LANGUAGES] == ["astar", "even_a", "anbn", "anbncn"]


@pytest.mark.parametrize("lang", _LANGUAGES, ids=lambda l: l.id)
def test_every_spec_is_valid(lang):
    validate_tm_spec(lang.spec)


@pytest.mark.parametrize("lang_id, word, expected", CASES, ids=lambda v: repr(v) if isinstance(v, str) else None)
def test_examples_match_machine(lang_id, word, expected):
    assert _accepts(lang_id, word) is expected


# --- order must be enforced (regression for machines that only counted symbols) ---

@pytest.mark.parametrize("word, expected", [
    ("ab", True), ("aaabbb", True),
    ("abab", False), ("ba", False), ("aabbb", False), ("aaabb", False),
    ("bbaa", False), ("aabbab", False), ("abba", False), ("b", False), ("a", False),
])
def test_anbn_order(word, expected):
    assert _accepts("anbn", word) is expected


@pytest.mark.parametrize("word, expected", [
    ("abc", True), ("aabbcc", True),
    ("abcabc", False), ("acb", False), ("bac", False), ("cba", False), ("aabcbc", False),
    ("abbc", False), ("aabbccc", False), ("aabbcca", False), ("ab", False), ("c", False),
])
def test_anbncn_order(word, expected):
    assert _accepts("anbncn", word) is expected


# --- exhaustive: every word up to length 8 against a reference predicate ---

REFERENCE = {
    "astar": ("ab", lambda w: set(w) <= {"a"}),
    "even_a": ("ab", lambda w: set(w) <= {"a"} and len(w) % 2 == 0),
    "anbn": ("ab", lambda w: (m := re.fullmatch(r"(a+)(b+)", w)) is not None and len(m[1]) == len(m[2])),
    "anbncn": ("abc", lambda w: (m := re.fullmatch(r"(a+)(b+)(c+)", w)) is not None
               and len(m[1]) == len(m[2]) == len(m[3])),
}


@pytest.mark.parametrize("lang_id", REFERENCE)
def test_machine_matches_reference_exhaustively(lang_id):
    alphabet, predicate = REFERENCE[lang_id]
    max_len = 8 if len(alphabet) == 2 else 6
    wrong = [
        w for n in range(max_len + 1)
        for w in map("".join, itertools.product(alphabet, repeat=n))
        if _accepts(lang_id, w) != predicate(w)
    ]
    assert not wrong, wrong[:10]


def test_list_languages_matches_get_language():
    listed = list_languages()
    assert len(listed) == len(_LANGUAGES)
    for item in listed:
        lang = get_language(item["id"])
        assert item["title"] == lang.title
        assert item["examples_accept"] == lang.examples_accept
        assert item["examples_reject"] == lang.examples_reject
        assert "spec" not in item  # list view does not leak specs


def test_get_language_unknown():
    with pytest.raises(ValueError, match="Unknown language_id"):
        get_language("nope")
