"""
Every ${...} interpolated into innerHTML must be escaped (escapeHtml / formatAIAnswer)
unless it is on an explicit allowlist of trusted sources (our own static content,
numbers, or HTML we built a few lines earlier from escaped parts).
Also checks escapeHtml itself through Node.
"""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
FILES = sorted((ROOT / "templates").glob("*.html")) + sorted((ROOT / "static" / "js").glob("*.js"))
SAFE_CALLS = ("escapeHtml(", "formatAIAnswer(")

# expression -> why it is safe
TRUSTED = {
    # numbers / indices
    "idx": "loop index", "i": "loop index", "j": "loop index", "i+1": "loop index", "m.id": "content id (int)",
    "correctCount": "number",
    # our own static course content (static/content/*.json), not model output
    "moduleData.theoryHTML": "course content", "ex": "course content", "q.question": "course content",
    "opt": "course content", "quizData.title": "course content", "m.title": "course content",
    "m.level": "course content", "level": "fixed list", "getLevelClass(m.level)": "fixed class name",
    "typeof ex === 'string' ? ex : ex.question": "course content",
    'q.title || "שאלון " + (i+1)': "course content", "selectorHtml": "built from course content",
    "progressBadge(m.id)": "built from numbers",
    "renderExample(ex)": "course content, ### headings escaped inside",
    "items.map(automataItem).join('')": "automataItem escapes every string field",
    # markup assembled earlier from escaped parts
    "html": "assembled markup",
}


def _interpolations_in_innerhtml(text):
    """
    Yield (line_no, expr) for each top-level ${expr} in any template literal that is
    part of an innerHTML assignment's right-hand side (including templates returned
    from callbacks such as list.map(x => { ...; return `...${x}...`; })).
    Nested ${...} inside an interpolation are left to _is_safe.
    """
    for m in re.finditer(r"innerHTML\s*=", text):
        i = m.end()
        # stack frames: ["code", bracket_depth] | ["tpl"] | ["expr", brace_depth, start]
        stack = [["code", 0]]
        while i < len(text) and stack:
            c, top = text[i], stack[-1]
            if top[0] == "tpl":
                if c == "\\":
                    i += 2
                    continue
                if c == "`":
                    stack.pop()
                elif text.startswith("${", i):
                    stack.append(["expr", 0, i + 2])
                    i += 2
                    continue
            else:  # code or expr
                if c in "'\"":
                    j = i + 1
                    while j < len(text) and text[j] != c:
                        j += 2 if text[j] == "\\" else 1
                    i = j + 1
                    continue
                if c == "`":
                    stack.append(["tpl"])
                elif c in "([{":
                    top[1] += 1
                elif c in ")]}":
                    if top[0] == "expr" and c == "}" and top[1] == 0:
                        stack.pop()
                        if not any(f[0] == "expr" for f in stack):
                            yield text.count("\n", 0, top[2]) + 1, text[top[2]:i].strip()
                    else:
                        top[1] -= 1
                elif c == ";" and len(stack) == 1 and top[1] == 0:
                    break
            i += 1


# identifiers allowed outside string literals when they only pick between literals (cond ? 'a' : 'b')
CONDITION_ONLY = {"isAccept"}
_STRINGS = re.compile(r"'(?:\\.|[^'\\])*'|\"(?:\\.|[^\"\\])*\"")


def _nested_interpolations(expr):
    """${...} found inside template literals nested in expr."""
    out, i = [], 0
    while (k := expr.find("${", i)) != -1:
        depth, j = 1, k + 2
        while j < len(expr) and depth:
            depth += {"{": 1, "}": -1}.get(expr[j], 0)
            j += 1
        out.append(expr[k + 2:j - 1].strip())
        i = j
    return out


def _is_safe(expr):
    if expr.startswith(SAFE_CALLS) or expr in TRUSTED:
        return True
    if "`" in expr:
        # markup built inline: safe iff every nested interpolation is safe
        nested = _nested_interpolations(expr)
        return bool(nested) and all(_is_safe(e) for e in nested)
    leftover = set(re.findall(r"[A-Za-z_]\w*", _STRINGS.sub("", expr)))
    return bool(leftover) and leftover <= CONDITION_ONLY


def _violations(path):
    return [
        f"{path.name}:{line}: ${{{expr}}}"
        for line, expr in _interpolations_in_innerhtml(path.read_text(encoding="utf-8"))
        if not _is_safe(expr)
    ]


@pytest.mark.parametrize("path", FILES, ids=lambda p: p.name)
def test_innerhtml_interpolations_are_escaped(path):
    assert not _violations(path)


def test_checker_catches_raw_model_text(tmp_path):
    bad = tmp_path / "bad.js"
    bad.write_text("el.innerHTML = `<p>${data.explanation}</p>`;\nok.innerHTML = `${escapeHtml(x)}`;", encoding="utf-8")
    assert _violations(bad) == ["bad.js:1: ${data.explanation}"]


@pytest.mark.parametrize("page", ["module.html", "modules.html"])
def test_pages_load_escaper_before_use(page):
    html = (ROOT / "templates" / page).read_text(encoding="utf-8")
    assert "/static/js/ai-format.js" in html


NODE = shutil.which("node")


@pytest.mark.skipif(NODE is None, reason="node is not installed")
def test_escape_html_in_node():
    cases = ['<img src=x onerror="alert(1)">', "a & b", "q0'", None, 5]
    script = (
        f"const {{escapeHtml}} = require({json.dumps(str(ROOT / 'static' / 'js' / 'ai-format.js'))});"
        f"process.stdout.write(JSON.stringify({json.dumps(cases)}.map(escapeHtml)));"
    )
    res = subprocess.run([NODE, "-e", script], capture_output=True, text=True, encoding="utf-8", timeout=30)
    assert res.returncode == 0, res.stderr
    assert json.loads(res.stdout) == [
        "&lt;img src=x onerror=&quot;alert(1)&quot;&gt;", "a &amp; b", "q0&#39;", "null", "5",
    ]


def test_checker_handles_nested_and_ternaries(tmp_path):
    f = tmp_path / "n.js"
    f.write_text(
        "a.innerHTML = `${xs.map(x => `<li>${escapeHtml(x)}</li>`).join('')}`;\n"
        "b.innerHTML = `${isAccept ? 'yes' : 'no'}`;\n"
        "c.innerHTML = `${xs.map(x => `<li>${x}</li>`).join('')}`;\n",
        encoding="utf-8",
    )
    assert _violations(f) == ["n.js:3: ${xs.map(x => `<li>${x}</li>`).join('')}"]


def test_checker_follows_callbacks_with_statements(tmp_path):
    f = tmp_path / "cb.js"
    f.write_text(
        "body.innerHTML = rows.map((t, idx) => {\n"
        "  const read = t.read === '' ? 'ε' : t.read;\n"
        "  return `<tr><td>${idx}</td><td>${read}</td></tr>`;\n"
        "}).join('');\n",
        encoding="utf-8",
    )
    assert _violations(f) == ["cb.js:3: ${read}"]


@pytest.mark.parametrize("name", ["lab-kit.js", "lab-dfa.js", "nfa-lab.js", "lab-pda.js", "lab-tm.js"])
def test_lab_scripts_never_use_innerhtml(name):
    # model text, state names and words typed by the student reach the page through textContent only
    assert "innerHTML" not in (ROOT / "static" / "js" / name).read_text(encoding="utf-8")


@pytest.mark.parametrize("name", ["automaton.html", "nfa.html", "pda.html", "tm.html"])
def test_lab_pages_have_no_alert(name):
    assert "alert(" not in (ROOT / "templates" / name).read_text(encoding="utf-8")
