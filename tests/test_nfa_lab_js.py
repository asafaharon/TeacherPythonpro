"""Pure helpers of static/js/nfa-lab.js through Node."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

JS = Path(__file__).resolve().parent.parent / "static" / "js" / "nfa-lab.js"
NODE = shutil.which("node")
pytestmark = pytest.mark.skipif(NODE is None, reason="node is not installed")


def run(body):
    script = f"const L = require({json.dumps(str(JS))}); process.stdout.write(JSON.stringify((() => {{ {body} }})()));"
    res = subprocess.run([NODE, "-e", script], capture_output=True, text=True, encoding="utf-8", timeout=30)
    assert res.returncode == 0, res.stderr
    return json.loads(res.stdout)


RUN = json.dumps({"word": "ab", "start": ["x", "y"], "accepted": True, "steps": [
    {"symbol": "a", "moved": ["x"], "after": ["x", "y"], "edges": [["x", "a", "x"]]},
    {"symbol": "b", "moved": ["y"], "after": ["y"], "edges": [["y", "b", "y"]]}]})
STUCK = json.dumps({"word": "ba", "start": ["x", "y"], "accepted": False, "steps": [
    {"symbol": "b", "moved": ["y"], "after": ["y"], "edges": [["y", "b", "y"]]},
    {"symbol": "a", "moved": [], "after": [], "edges": []}]})


def test_parse_alphabet():
    assert run("return [L.parseAlphabet('0, 1'), L.parseAlphabet(' a b  a '), L.parseAlphabet('')];") == [
        ["0", "1"], ["a", "b"], []]


def test_set_text_matches_the_server_names():
    assert run("return [L.setText(['p', 'q']), L.setText([]), L.setText(['p'])];") == ["{p, q}", "∅", "{p}"]


def test_run_view_start_middle_and_end():
    views = run(f"const r = {RUN}; return [0, 1, 2, 9].map(k => L.runView(r, k));")
    assert views[0]["states"] == ["x", "y"] and views[0]["edges"] == [] and "התחלה" in views[0]["text"]
    assert views[1]["states"] == ["x", "y"] and views[1]["edges"] == ["x_x_a"]
    assert "סגור ε: {x, y}" in views[1]["text"] and not views[1]["done"]
    assert views[2]["done"] and "מתקבלת ✔" in views[2]["text"] and "סגור" not in views[2]["text"]
    assert views[3] == views[2]  # clamped to the end


def test_run_view_stuck():
    view = run(f"return L.runView({STUCK}, 2);")
    assert view["states"] == [] and view["done"] and "נתקעו" in view["text"] and "נדחית" in view["text"]


def test_subset_summary_and_errors():
    out = run("return [L.subsetSummary({rows: [1, 2, 3], max_states: 8}, 3), "
              "L.errorText({message: 'שגיאה'}), L.errorText(null, 'גיבוי'), L.errorText(null)];")
    assert "3 מצבים" in out[0] and "2³ = 8" in out[0]
    assert out[1:3] == ["שגיאה", "גיבוי"] and out[3]


def test_ai_message_lists_warnings():
    out = run("return [L.aiMessage({explanation: 'הסבר.', warnings: []}), "
              "L.aiMessage({explanation: '', warnings: ['המילה 01 נדחית.']})];")
    assert out[0].startswith("✔ נוצר NFA") and "הסבר." in out[0] and "⚠️" not in out[0]
    assert "⚠️ שימו לב: המילה 01 נדחית." in out[1] and "  " not in out[1]
