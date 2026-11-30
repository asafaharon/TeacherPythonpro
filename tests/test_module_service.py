import re

import pytest

from services import module_service
from services.module_service import build_module_summary, strip_html


def test_strip_html():
    assert strip_html("<p>a<script>x</script> <b>b</b><style>y</style></p>") == "a b"
    assert strip_html(None) == ""


@pytest.mark.parametrize("module_id", range(1, 20))
def test_summary_for_every_module(module_id):
    s = build_module_summary(module_id)
    assert s.startswith("Module: ")
    for part in ("Theory (short):", "Examples:", "Exercises:"):
        assert part in s
    assert not re.search(r"<[a-zA-Z/][^>]*>", s.split("Exercises:")[0])  # HTML tags stripped
    assert module_service.MODULE_SUMMARY_CACHE[module_id] == s


@pytest.mark.parametrize("module_id", range(1, 20))
def test_summary_examples_are_plain_text(module_id):
    examples_part = build_module_summary(module_id).split("Examples:")[1].split("Exercises:")[0]
    assert "{'" not in examples_part


def test_summary_missing_module_is_empty():
    assert build_module_summary(999) == ""
    assert module_service.MODULE_SUMMARY_CACHE[999] == ""


def test_summary_is_cached(monkeypatch):
    module_service.MODULE_SUMMARY_CACHE[1] = "cached"
    assert build_module_summary(1) == "cached"
