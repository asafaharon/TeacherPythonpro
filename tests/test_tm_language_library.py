import pytest

from services.tm_language_library import _LANGUAGES, get_language, list_languages
from services.tm_simulator import run_tm, validate_tm_spec

CASES = [
    (lang.id, word, True) for lang in _LANGUAGES for word in lang.examples_accept
] + [
    (lang.id, word, False) for lang in _LANGUAGES for word in lang.examples_reject
]


def test_there_are_four_languages():
    assert [l.id for l in _LANGUAGES] == ["astar", "even_a", "anbn", "anbncn"]


@pytest.mark.parametrize("lang", _LANGUAGES, ids=lambda l: l.id)
def test_every_spec_is_valid(lang):
    validate_tm_spec(lang.spec)


# Known bug: the a^n b^n c^n machine never checks that symbols are in order,
# so it accepts "abcabc". See the xfail test below and PROJECT_OVERVIEW.md.
KNOWN_WRONG = {("anbncn", "abcabc")}


@pytest.mark.parametrize(
    "lang_id, word, expected",
    [
        pytest.param(
            *c,
            marks=pytest.mark.xfail(strict=True, reason="anbncn TM accepts out-of-order input (abcabc)"),
        ) if (c[0], c[1]) in KNOWN_WRONG else c
        for c in CASES
    ],
    ids=lambda v: repr(v) if isinstance(v, str) else None,
)
def test_examples_match_machine(lang_id, word, expected):
    res = run_tm(get_language(lang_id).spec, word, max_steps=2000)
    assert res["halted"], f"did not halt on {word!r}"
    assert res["accepted"] is expected


@pytest.mark.xfail(strict=True, reason="anbn TM does not enforce order either: accepts 'abab'")
def test_anbn_rejects_interleaved():
    assert run_tm(get_language("anbn").spec, "abab")["accepted"] is False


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
