"""static/js/progress.js (localStorage progress) through Node, with fake storages."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
NODE = shutil.which("node")
pytestmark = pytest.mark.skipif(NODE is None, reason="node is not installed")


def run(body):
    script = (
        f"const P = require({json.dumps(str(ROOT / 'static' / 'js' / 'progress.js'))});"
        "let t = 1000; const clock = () => t++;"
        f"const out = (() => {{ {body} }})();"
        "process.stdout.write(JSON.stringify(out));"
    )
    res = subprocess.run([NODE, "-e", script], capture_output=True, text=True, encoding="utf-8", timeout=30)
    assert res.returncode == 0, res.stderr
    return json.loads(res.stdout)


def test_visited_and_last_tab():
    out = run("""
        const s = P.memoryStorage(); const p = P.createProgress(s, clock);
        const before = p.isVisited('3');
        p.markVisited('3'); p.setLastTab('3', 'quiz');
        return [before, p.isVisited('3'), p.isVisited('4'), p.getLastTab('3'), p.getLastTab('4')];
    """)
    assert out == [False, True, False, "quiz", "theory"]


def test_quiz_scores_keep_last_per_quiz_sorted():
    out = run("""
        const p = P.createProgress(P.memoryStorage(), clock);
        p.saveQuizScore('1', 1, 4, 10); p.saveQuizScore('1', 0, 7, 10); p.saveQuizScore('1', 0, 9, 10);
        return p.quizScores('1');
    """)
    assert out == [{"index": 0, "score": 9, "total": 10}, {"index": 1, "score": 4, "total": 10}]


def test_persists_across_instances_on_same_storage():
    out = run("""
        const s = P.memoryStorage();
        P.createProgress(s, clock).saveQuizScore('19', 0, 10, 10);
        return [P.createProgress(s, clock).quizScores('19'), JSON.parse(s.getItem(P.KEY)).quizzes['19']['0'].at];
    """)
    assert out == [[{"index": 0, "score": 10, "total": 10}], 1000]


def test_rejects_unknown_tab():
    out = run("""
        const p = P.createProgress(P.memoryStorage(), clock);
        return [p.setLastTab('1', '<img>'), p.getLastTab('1')];
    """)
    assert out == [False, "theory"]


def test_corrupt_or_foreign_data_falls_back_to_defaults():
    out = run("""
        const s = P.memoryStorage();
        s.setItem(P.KEY, '{not json');
        const p = P.createProgress(s, clock);
        const a = [p.isVisited('1'), p.quizScores('1')];
        s.setItem(P.KEY, JSON.stringify({visited: 'oops', quizzes: null}));
        p.markVisited('2');
        return [...a, p.isVisited('2')];
    """)
    assert out == [False, [], True]


def test_throwing_storage_never_throws():
    out = run("""
        const broken = { getItem() { throw new Error('denied'); }, setItem() { throw new Error('quota'); } };
        const p = P.createProgress(broken, clock);
        return [p.markVisited('1'), p.isVisited('1'), p.saveQuizScore('1', 0, 1, 2), p.getLastTab('1')];
    """)
    assert out == [False, False, False, "theory"]


def test_pages_load_progress_before_their_scripts():
    for page, script in (("module.html", "/static/js/module.js"), ("modules.html", "/static/js/modules.js")):
        html = (ROOT / "templates" / page).read_text(encoding="utf-8")
        assert html.index("/static/js/progress.js") < html.index(script)
