"""Pure helpers of the automata track pages through Node: filtering, search, level filter, solved progress."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
JS = ROOT / "static" / "js"
NODE = shutil.which("node")
pytestmark = pytest.mark.skipif(NODE is None, reason="node is not installed")


def run(body):
    script = (
        f"const X = require({json.dumps(str(JS / 'automata-exercise.js'))});"
        f"const H = require({json.dumps(str(JS / 'automata-home.js'))});"
        f"const P = require({json.dumps(str(JS / 'progress.js'))});"
        f"const out = (() => {{ {body} }})();"
        "process.stdout.write(JSON.stringify(out));"
    )
    res = subprocess.run([NODE, "-e", script], capture_output=True, text=True, encoding="utf-8", timeout=30)
    assert res.returncode == 0, res.stderr
    return json.loads(res.stdout)


ITEMS = """[
  {unitId: 1, unitTitle: 'A1 · DFA', ex: {id: 'a1-01', kind: 'build', level: 'high_school', question: 'בנו DFA למילים שמתחילות ב-1'}},
  {unitId: 1, unitTitle: 'A1 · DFA', ex: {id: 'a1-09', kind: 'build', level: 'university', question: 'מספרים בינאריים <b>שמתחלקים</b> ב-3'}},
  {unitId: 2, unitTitle: 'A2 · NFA', ex: {id: 'a2-03', kind: 'proof', level: 'university', question: 'הוכיחו שבניית תת-הקבוצות נכונה'}},
  {unitId: 2, unitTitle: 'A2 · NFA', ex: {id: 'a2-01', kind: 'accept', level: 'high_school', question: 'האם המילה 0101 מתקבלת?'}},
]"""


def ids(filters):
    return run(f"return X.filterExercises({ITEMS}, {json.dumps(filters)}).map(i => i.ex.id);")


def test_filters():
    assert ids({}) == ["a1-01", "a1-09", "a2-03", "a2-01"]
    assert ids({"unit": "2"}) == ["a2-03", "a2-01"]
    assert ids({"level": "university"}) == ["a1-09", "a2-03"]
    assert ids({"kind": "build"}) == ["a1-01", "a1-09"]
    assert ids({"unit": "1", "level": "high_school", "kind": "build"}) == ["a1-01"]
    assert ids({"unit": "2", "kind": "build"}) == []


def test_search_text_unit_id_and_kind_label():
    assert ids({"query": "מתחלקים ב-3"}) == ["a1-09"]  # tags are ignored
    assert ids({"query": "  NFA  "}) == ["a2-03", "a2-01"]  # unit title, case-insensitive
    assert ids({"query": "a2-01"}) == ["a2-01"]
    assert ids({"query": "הוכחה"}) == ["a2-03"]  # kind label
    assert ids({"query": "0101 מתקבלת"}) == ["a2-01"]  # every word must match
    assert ids({"query": "zzz"}) == []


def test_kind_labels_cover_the_six_kinds():
    labels = run("return X.KIND_LABELS;")
    assert set(labels) == {"build", "accept", "find_language", "complete_table", "fix", "proof"}


def test_units_for_level():
    out = run("""
        const units = [
          {id: 1, levels: ['high_school', 'university'], exercises: {high_school: 8, university: 8}},
          {id: 2, levels: ['university'], exercises: {high_school: 0, university: 10}},
        ];
        return ['all', 'high_school', 'university'].map(l => H.unitsForLevel(units, l).map(u => u.id));
    """)
    assert out == [[1, 2], [1], [1, 2]]


def test_progress_text_and_solved_prefix():
    out = run("""
        const p = P.createProgress(P.memoryStorage());
        const unit = {id: 2};
        const empty = H.progressText(p, unit);
        p.markVisited('automata-2'); p.saveQuizScore('automata-2', 0, 7, 10);
        p.markSolved('a2-01'); p.markSolved('a2-04'); p.markSolved('a2-04'); p.markSolved('a1-01'); p.markSolved('a12-01');
        const p1 = P.createProgress(P.memoryStorage()); p1.markSolved('a2-02');
        return [empty, H.progressText(p, unit), H.progressText(p1, unit), p.isSolved('a2-04'), p.isSolved('a2-05'),
                p.solvedWithPrefix('a1-'), p.getLastTab('x'), p.setLastTab('x', 'lab'), p.getLastTab('x')];
    """)
    assert out == ["", "✓ נפתחה · שאלון 7/10 · 2 תרגילים נפתרו", "תרגיל אחד נפתר", True, False, 1, "theory", True, "lab"]


def test_split_formulas():
    script = (
        f"const F = require({json.dumps(str(JS / 'formula-dir.js'))});"
        "const cases = ['הקבוצה {p, q} מקבלת', 'δ(s,0) = dead   δ(s,1) = yes', 'ε (המילה הריקה)',"
        " 'תרגיל 1 – בנו DFA', 'L(A) = { w ∈ Σ* | δ*(q0, w) ∈ F }.',"
        " 'מ-{p,q} על 1: δ(p,1) ∪ δ(q,1) = {p,q}. הקבוצות', 'שימו לב (δ(q, a) = ∅) כאן', 'print(x)'];"
        "process.stdout.write(JSON.stringify(cases.map(c => F.splitFormulas(c))));"
    )
    res = subprocess.run([NODE, "-e", script], capture_output=True, text=True, encoding="utf-8", timeout=30)
    assert res.returncode == 0, res.stderr
    out = json.loads(res.stdout)
    math = [[p["text"] for p in parts if p["math"]] for parts in out]
    assert math == [
        ["{p, q}"], ["δ(s,0) = dead   δ(s,1) = yes"], ["ε"], [], ["L(A) = { w ∈ Σ* | δ*(q0, w) ∈ F }"],
        ["{p,q}", "δ(p,1) ∪ δ(q,1) = {p,q}"], ["(δ(q, a) = ∅)"], [],
    ]
    # nothing is lost or reordered, and no formula contains Hebrew
    cases = ["הקבוצה {p, q} מקבלת", "δ(s,0) = dead   δ(s,1) = yes", "ε (המילה הריקה)", "תרגיל 1 – בנו DFA",
             "L(A) = { w ∈ Σ* | δ*(q0, w) ∈ F }.", "מ-{p,q} על 1: δ(p,1) ∪ δ(q,1) = {p,q}. הקבוצות",
             "שימו לב (δ(q, a) = ∅) כאן", "print(x)"]
    assert ["".join(p["text"] for p in parts) for parts in out] == cases
    assert not any(any("֐" <= ch <= "׿" for ch in t) for row in math for t in row)
