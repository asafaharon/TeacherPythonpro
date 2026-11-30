"""static/js/py-errors.js through Node: Hebrew messages for the browser Python runner."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
NODE = shutil.which("node")
pytestmark = pytest.mark.skipif(NODE is None, reason="node is not installed")

TRACEBACKS = {
    "zero": 'Traceback (most recent call last):\n  File "/lib/python312.zip/_pyodide/_base.py", line 574, in eval_code\n'
            '  File "<exec>", line 18, in __tp_run\n  File "<code>", line 3, in <module>\nZeroDivisionError: division by zero',
    "syntax": '  File "<code>", line 2\n    print("x"\n         ^\nSyntaxError: \'(\' was never closed',
    "name_in_func": '  File "<code>", line 5, in <module>\n  File "<code>", line 2, in f\nNameError: name \'x\' is not defined',
    "no_input": '  File "<code>", line 1, in <module>\n  File "<exec>", line 11, in _input\nEOFError: __TP_NO_INPUT__',
    "unknown": 'Traceback\nmymodule.CustomError: boom',
    "empty": "",
}


def _node(expr):
    script = (
        f"const E = require({json.dumps(str(ROOT / 'static' / 'js' / 'py-errors.js'))});"
        f"process.stdout.write(JSON.stringify({expr}));"
    )
    res = subprocess.run([NODE, "-e", script], capture_output=True, text=True, encoding="utf-8", timeout=30)
    assert res.returncode == 0, res.stderr
    return json.loads(res.stdout)


@pytest.fixture(scope="module")
def formatted():
    return _node(f"Object.fromEntries(Object.entries({json.dumps(TRACEBACKS)}).map(([k, v]) => [k, E.formatPythonError(v)]))")


def test_zero_division(formatted):
    msg = formatted["zero"]
    assert msg.startswith("❌ חלוקה באפס בשורה 3 (ZeroDivisionError)")
    assert "division by zero" in msg and "💡" in msg


def test_syntax_error_line(formatted):
    assert formatted["syntax"].startswith("❌ שגיאת תחביר בשורה 2 (SyntaxError)")


def test_reports_innermost_student_line(formatted):
    assert "בשורה 2 (NameError)" in formatted["name_in_func"]


def test_no_input_message(formatted):
    assert formatted["no_input"].startswith("⌨️") and "קלט לתוכנית" in formatted["no_input"]


def test_unknown_and_empty(formatted):
    assert formatted["unknown"] == "❌ שגיאה בזמן ריצה (CustomError)\nboom"
    assert formatted["empty"].startswith("❌")


def test_messages_are_hebrew_and_mention_timeout():
    m = _node("E.MESSAGES")
    assert "10 שניות" in m["timeout"] and "לולאה אינסופית" in m["timeout"]
    assert set(m) == {"timeout", "noInput", "stopped", "loadError", "loading"}


@pytest.mark.parametrize("text, lines", [
    ("", []),
    ("דנה", ["דנה"]),
    ("a\nb\n", ["a", "b"]),
    ("a\r\n\r\nb", ["a", "", "b"]),  # an empty line is a valid (empty) answer
])
def test_split_input_lines(text, lines):
    assert _node(f"E.splitInputLines({json.dumps(text)})") == lines
