"""
Tests for static/js/ai-format.js (sanitizer for AI chat answers), run through Node.
Skipped when node is not installed.
"""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
JS = ROOT / "static" / "js" / "ai-format.js"
NODE = shutil.which("node")
pytestmark = pytest.mark.skipif(NODE is None, reason="node is not installed")

CASES = {
    "plain": "שלום עולם",
    "newlines": "line1\nline2",
    "script": "<script>alert(1)</script>",
    "img_onerror": '<img src=x onerror="alert(1)">',
    "html_in_code": "```html\n<b onclick='x()'>hi</b>\n```",
    "lang_tag_stripped": "```python\nprint(1 < 2)\n```",
    "no_lang": "```\nx = 1\n```",
    "mixed": "before\n```py\nif a < b:\n    pass\n```\nafter & done",
    "unclosed_fence": "start ```py\n<i>x</i>",
    "two_blocks": "```a\n1\n``` mid ```b\n2\n```",
    "quotes": "\"double\" 'single'",
    "null": None,
}


@pytest.fixture(scope="module")
def rendered():
    script = (
        f"const {{formatAIAnswer}} = require({json.dumps(str(JS))});"
        f"const cases = {json.dumps(CASES)};"
        "const out = {}; for (const [k, v] of Object.entries(cases)) out[k] = formatAIAnswer(v);"
        "process.stdout.write(JSON.stringify(out));"
    )
    res = subprocess.run([NODE, "-e", script], capture_output=True, text=True, encoding="utf-8", timeout=30)
    assert res.returncode == 0, res.stderr
    return json.loads(res.stdout)


ALLOWED_TAGS = {"<br>", "<pre dir=\"ltr\">", "<code>", "</code>", "</pre>"}


@pytest.mark.parametrize("name", CASES)
def test_only_allowed_tags_are_emitted(rendered, name):
    import re
    tags = set(re.findall(r"<[^>]*>", rendered[name]))
    assert tags <= ALLOWED_TAGS, tags - ALLOWED_TAGS


def test_plain_and_newlines(rendered):
    assert rendered["plain"] == "שלום עולם"
    assert rendered["newlines"] == "line1<br>line2"


@pytest.mark.parametrize("name", ["script", "img_onerror"])
def test_html_is_escaped(rendered, name):
    assert "<script" not in rendered[name] and "<img" not in rendered[name]
    assert "&lt;" in rendered[name]


def test_code_block_escaped_and_lang_stripped(rendered):
    assert rendered["html_in_code"] == '<pre dir="ltr"><code>&lt;b onclick=&#39;x()&#39;&gt;hi&lt;/b&gt;</code></pre>'
    assert rendered["lang_tag_stripped"] == '<pre dir="ltr"><code>print(1 &lt; 2)</code></pre>'
    assert rendered["no_lang"] == '<pre dir="ltr"><code>x = 1</code></pre>'


def test_mixed_text_and_code(rendered):
    assert rendered["mixed"] == (
        'before<br><pre dir="ltr"><code>if a &lt; b:\n    pass</code></pre><br>after &amp; done'
    )


def test_unclosed_fence_is_literal_text(rendered):
    assert "<pre" not in rendered["unclosed_fence"]
    assert rendered["unclosed_fence"] == "start ```py<br>&lt;i&gt;x&lt;/i&gt;"


def test_two_blocks(rendered):
    assert rendered["two_blocks"].count("<pre") == 2 and " mid " in rendered["two_blocks"]


def test_quotes_and_null(rendered):
    assert rendered["quotes"] == "&quot;double&quot; &#39;single&#39;"
    assert rendered["null"] == ""


def test_module_js_uses_sanitizer():
    module_js = (ROOT / "static" / "js" / "module.js").read_text(encoding="utf-8")
    assert "formatAIAnswer(text)" in module_js
    html = (ROOT / "templates" / "module.html").read_text(encoding="utf-8")
    assert html.index("/static/js/ai-format.js") < html.index("/static/js/module.js")
