"""
ONE-TIME generator that produced static/content/automata units 1 and 2 (see tools/README.md).
The module.json files are the source of truth now; running this again overwrites later edits.

Everything mathematical is checked here before writing, with a simulator written in this
file (independent of services/dfa_check.py) and a Python predicate for each language:
reference automata vs predicate, given automata vs the stated answers, regex answers vs
the given automaton, "fix" starting points really wrong, "complete" starting points
consistent with the reference, quiz verify blocks with exactly one correct option.

usage (historical): python tools/gen_automata.py 1 2   (writes units 1–2 and index.json)
"""
import itertools
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "static" / "content" / "automata"
EPS = "ε"
B = ["0", "1"]
AB = ["a", "b"]


# ======================================================================
# automata helpers
# ======================================================================

def dfa(states, start, accept, rows, alphabet=B):
    """rows: state -> "t0 t1" (targets in alphabet order, '-' = missing)."""
    tr = {}
    for s in states:
        if s in rows:
            targets = rows[s].split()
            assert len(targets) == len(alphabet), (s, rows[s])
            tr[s] = {a: t for a, t in zip(alphabet, targets) if t != "-"}
    return {"states": list(states), "start_state": start, "accept_states": list(accept), "transitions": tr}


def nfa(states, start, accept, rows):
    """rows: state -> {symbol: "p q"} ; missing symbol = no move."""
    tr = {}
    for s, r in rows.items():
        tr[s] = {a: t.split() for a, t in r.items() if t.strip()}
    return {"states": list(states), "start_state": start, "accept_states": list(accept), "transitions": tr}


def closure(a, states):
    tr = a["transitions"]
    seen, stack = set(states), list(states)
    while stack:
        for t in _targets(tr.get(stack.pop(), {}), EPS):
            if t not in seen:
                seen.add(t)
                stack.append(t)
    return frozenset(seen)


def _targets(row, sym):
    t = row.get(sym)
    if t is None:
        return []
    return [t] if isinstance(t, str) else list(t)


def run(a, word):
    """Set of states after reading word (works for DFA and NFA)."""
    cur = closure(a, [a["start_state"]])
    for c in word:
        cur = closure(a, {t for s in cur for t in _targets(a["transitions"].get(s, {}), c)})
    return cur


def acc(a, word):
    return bool(run(a, word) & set(a["accept_states"]))


def words(alphabet, n):
    for k in range(n + 1):
        for t in itertools.product(alphabet, repeat=k):
            yield "".join(t)


def same_language(a, pred, alphabet, n=8):
    bad = [w for w in words(alphabet, n) if acc(a, w) != pred(w)]
    assert not bad, bad[:5]


def regex_pred(rx):
    r = re.compile(rx)
    return lambda w: r.fullmatch(w) is not None


def is_total_dfa(a, alphabet):
    return all(set(a["transitions"].get(s, {})) == set(alphabet) and
               all(isinstance(t, str) for t in a["transitions"][s].values()) for s in a["states"])


def subset_construction(n_aut, alphabet, names=None):
    """DFA from NFA; states named by `names(subset)` (default D0, D1, ... in discovery order)."""
    start = closure(n_aut, [n_aut["start_state"]])
    order, todo, tr = [start], [start], {}
    while todo:
        S = todo.pop(0)
        tr[S] = {}
        for c in alphabet:
            T = closure(n_aut, {t for s in S for t in _targets(n_aut["transitions"].get(s, {}), c)})
            tr[S][c] = T
            if T not in order:
                order.append(T)
                todo.append(T)
    label = names or (lambda S: f"D{order.index(S)}")
    out = {
        "states": [label(S) for S in order], "start_state": label(start),
        "accept_states": [label(S) for S in order if S & set(n_aut["accept_states"])],
        "transitions": {label(S): {c: label(tr[S][c]) for c in alphabet} for S in order},
    }
    return out, order


# ======================================================================
# HTML / text rendering
# ======================================================================

def set_text(xs):
    return "∅" if not xs else "{" + ", ".join(xs) + "}"


def table_html(a, alphabet, kind="DFA", epsilon=False, blank="—"):
    syms = list(alphabet) + ([EPS] if epsilon else [])
    head = '<tr><th scope="col">מצב</th>' + "".join(f'<th scope="col">{s}</th>' for s in syms) + "</tr>"
    rows = []
    for s in a["states"]:
        mark = ("→ " if s == a["start_state"] else "") + ("* " if s in a["accept_states"] else "")
        cells = []
        for c in syms:
            t = a["transitions"].get(s, {}).get(c)
            if kind == "NFA":
                cells.append(set_text(t or []))
            else:
                cells.append(t if t else blank)
        rows.append(f'<tr><th scope="row">{mark}{s}</th>' + "".join(f"<td>{x}</td>" for x in cells) + "</tr>")
    return (f'<div class="tp-dfa-scroll"><table class="tp-dfa-table"><thead>{head}</thead>'
            f'<tbody>{"".join(rows)}</tbody></table></div><p class="tp-muted">→ מצב התחלה, * מצב מקבל</p>')


def dfa_text(a, alphabet=B):
    lines = [f"מצבים: {', '.join(a['states'])}", f"מצב התחלה: {a['start_state']}",
             f"מצבים מקבלים: {', '.join(a['accept_states']) or 'אין'}", "מעברים:"]
    for s in a["states"]:
        row = a["transitions"].get(s, {})
        lines.append("  " + "   ".join(f"δ({s},{c}) = {row[c]}" for c in alphabet if c in row))
    return "\n".join(lines)


def nfa_text(a, alphabet=B, epsilon=False):
    lines = [f"מצבים: {', '.join(a['states'])}", f"מצב התחלה: {a['start_state']}",
             f"מצבים מקבלים: {', '.join(a['accept_states'])}", "מעברים (מה שלא כתוב = ∅):"]
    for s in a["states"]:
        row = a["transitions"].get(s, {})
        parts = [f"δ({s},{c}) = {set_text(row[c])}" for c in list(alphabet) + [EPS] if c in row]
        if parts:
            lines.append("  " + "   ".join(parts))
    return "\n".join(lines)


def show_word(w):
    return "ε" if w == "" else w


def run_text(a, word):
    cur = closure(a, [a["start_state"]])
    steps = [f"התחלה: {set_text(sorted(cur, key=a['states'].index))}"]
    for c in word:
        cur = closure(a, {t for s in cur for t in _targets(a["transitions"].get(s, {}), c)})
        steps.append(f"קוראים {c}: {set_text(sorted(cur, key=a['states'].index))}")
    ok = bool(cur & set(a["accept_states"]))
    steps.append("יש מצב מקבל בקבוצה – המילה מתקבלת ✔" if ok else "אין מצב מקבל בקבוצה – המילה נדחית ✘")
    # one step per line: arrows between Hebrew steps would point the wrong way in RTL
    return "\n".join(steps)


def dfa_run_text(a, word):
    s = a["start_state"]
    out = [s]
    for c in word:
        s = a["transitions"][s][c]
        out.append(s)
    verdict = "מקבל – המילה מתקבלת ✔" if s in a["accept_states"] else "לא מקבל – המילה נדחית ✘"
    return " → ".join(out) + f" ; מצב סופי {s}: {verdict}"


def check(type_, alphabet, reference, accept_words, reject_words, n=8, epsilon=False, regex=None, initial=None):
    c = {"type": type_, "alphabet": alphabet}
    if epsilon:
        c["epsilon"] = True
    c.update({"reference": reference, "exhaustive_up_to": n, "must_accept": accept_words, "must_reject": reject_words})
    if regex:
        c["language_regex"] = regex
    if initial:
        c["initial"] = initial
    return c


def ex(id_, kind, level, question, hints, solution, **extra):
    assert len(hints) == 3
    out = {"id": id_, "kind": kind, "level": level, "question": question, "hints": hints, "solution": solution}
    out.update(extra)
    return out


def q(question, options, answer, explanation, difficulty, verify=None):
    out = {"question": question, "options": options, "answer": answer, "explanation": explanation, "difficulty": difficulty}
    if verify:
        out["verify"] = verify
    return out


def ext(title, html):
    return f'<section class="tp-extension" aria-label="הרחבה לתואר ראשון"><h2>הרחבה לתואר ראשון: {title}</h2>{html}</section>'


# ======================================================================
# Unit 1 – DFA (existing pilot, extended)
# ======================================================================

def unit1():
    old = json.loads((Path(__file__).parent / "gen_automata_unit1_base.json").read_text(encoding="utf-8"))  # unit 1 as of commit e5cb448
    oldex = {e["id"]: e for e in old["exercises"]}

    theory = old["theoryHTML"]
    mistakes = (
        "<h2>טעויות נפוצות</h2><ul>"
        "<li><b>לשכוח את המילה הריקה.</b> ε מתקבלת אם ורק אם מצב ההתחלה מקבל. בדקו אותה בכל תרגיל.</li>"
        "<li><b>לקבל \"באמצע הדרך\".</b> מעבר במצב מקבל באמצע הקריאה לא אומר כלום; רק המצב שבו מסיימים קובע.</li>"
        "<li><b>מעבר חסר.</b> ב-DFA מלא יש מעבר מכל מצב על כל תו. בעורך שלנו תא ריק הוא מעבר לבור, "
        "אבל בטבלה שכותבים במבחן צריך לכתוב את הבור במפורש.</li>"
        "<li><b>שני מעברים על אותו תו מאותו מצב.</b> זה כבר לא DFA אלא NFA (יחידה 2).</li>"
        "<li><b>מצב לכל מילה.</b> מצב מייצג \"מה צריך לזכור\", לא את המילה עצמה. אם מספר המצבים שלכם "
        "תלוי באורך המילה, חפשו מה באמת צריך לזכור.</li>"
        "<li><b>בור מקבל.</b> מצב בור לעולם אינו מקבל; אחרת כל מילה שנכנסת אליו הייתה מתקבלת.</li>"
        "</ul>"
    )
    extra_ext = (
        "<p><b>למה צריך DFA מלא למשלים?</b> אם חסר מעבר, מילה שנתקעת נדחית גם באוטומט המקורי וגם אחרי "
        "החלפת המצבים המקבלים, ולכן היא לא תתקבל במשלים למרות שהיא שייכת לו. קודם משלימים בור, ואז מחליפים.</p>"
        "<p><b>קשרים להמשך:</b> ביחידה 5 נראה איך מוצאים את מספר המצבים הקטן ביותר (משפט מייהיל–נרוד), "
        "וביחידה 6 נוכיח שיש שפות שאף DFA לא מקבל, כמו aⁿbⁿ.</p>"
    )
    assert "<section class=\"tp-extension\"" in theory and theory.endswith("</section>")
    theory = theory.replace('<section class="tp-extension"', mistakes + '<section class="tp-extension"', 1)
    theory = theory[: -len("</section>")] + extra_ext + "</section>"

    E = []

    # ---------------- high school ----------------
    def from_old(old_id, new_id, hints, pred, acc_w, rej_w, regex=None):
        o = oldex[old_id]
        c = o["automaton_check"]
        same_language(c["reference"], pred, c["alphabet"])
        q_text = re.sub(r"^תרגיל \d+( \(הרחבה לתואר ראשון\))? – ", "", o["question"])
        return ex(new_id, "build", o["level"], q_text, hints, o["solution"],
                  automaton_check=check("DFA", c["alphabet"], c["reference"], acc_w, rej_w, regex=regex))

    E.append(from_old("a1-01", "a1-01", [
        "מה צריך לזכור? רק את התו הראשון. אחרי שהוא נקרא, ההמשך לא משנה.",
        "אם התו הראשון הוא 0, המילה כבר לא תתקבל לעולם: לאן עוברים?",
        "שלושה מצבים: התחלה, \"התחיל ב-1\" (מקבל, לולאה על הכול), ובור.",
    ], lambda w: w.startswith("1"), ["1", "10", "11", "100"], ["", "0", "00", "01"], regex="1[01]*"))
    E.append(from_old("a1-03", "a1-02", [
        "האם צריך לזכור כמה 1 היו, או רק משהו קטן יותר?",
        "מספיק לזכור זוגיות: זוגי / אי-זוגי. איזה תו משנה את הזוגיות?",
        "שני מצבים: even (התחלה ומקבל) ו-odd. 1 מחליף ביניהם, 0 נשאר במקום.",
    ], lambda w: w.count("1") % 2 == 0, ["", "0", "11", "1010"], ["1", "01", "111", "1000"], regex="0*(10*10*)*"))
    E.append(from_old("a1-04", "a1-03", [
        "מה מעניין אותנו בסוף המילה? כמה אפסים רצופים יש שם.",
        "שלושה מצבים: אף 0 בסוף, 0 אחד בסוף, לפחות שניים. מה עושה 1?",
        "1 תמיד מחזיר למצב \"אף 0 בסוף\". 0 מקדם צעד אחד, ובמצב \"לפחות שניים\" נשארים.",
    ], lambda w: w.endswith("00"), ["00", "100", "000", "1100"], ["", "0", "10", "001"], regex="[01]*00"))
    E.append(from_old("a1-05", "a1-04", [
        "חפשו את הרצף 01: מה צריך לראות קודם?",
        "שלושה מצבים: עוד לא התחלנו רצף, ראינו 0 (חצי רצף), מצאנו 01.",
        "אחרי 0 מגיעים ל\"ראינו 0\" (גם ממנו עצמו). משם 1 מוביל למצב מקבל שנשארים בו לתמיד.",
    ], lambda w: "01" in w, ["01", "001", "101", "0100"], ["", "0", "1", "110"], regex="[01]*01[01]*"))
    E.append(from_old("a1-07", "a1-05", [
        "מה צריך לזכור כדי לדעת אם ה-1 הבא יקלקל?",
        "האם התו האחרון היה 1. ואם מגיע עוד 1 – אין דרך חזרה.",
        "מצבים: ok (התו האחרון אינו 1, התחלה, מקבל), one (התו האחרון 1, מקבל), dead (בור). ok-1→one, one-1→dead.",
    ], lambda w: "11" not in w, ["", "1", "10", "0101"], ["11", "011", "110", "0110"], regex="(0|10)*1?"))

    # accept: "contains ab" DFA over {a,b}
    contains_ab = dfa(["p", "q", "r"], "p", ["r"], {"p": "q p", "q": "q r", "r": "r r"}, AB)
    same_language(contains_ab, lambda w: "ab" in w, AB)
    acc_words = ["", "ba", "bab", "aab", "bbaa"]
    answers = [{"word": w, "accepted": acc(contains_ab, w)} for w in acc_words]
    E.append(ex("a1-06", "accept", "high_school",
        "נתון DFA מעל {a,b}:" + table_html(contains_ab, AB) +
        "<p>לכל אחת מהמילים ε, ba, bab, aab, bbaa: כתבו את רצף המצבים שהאוטומט עובר, וקבעו אם המילה מתקבלת.</p>",
        ["מתחילים תמיד ב-p, וקוראים את המילה משמאל לימין, תו אחרי תו.",
         "המילה הריקה: לא קוראים אף תו, אז נשארים ב-p. האם p מקבל?",
         "שימו לב ש-r מקבל ויש בו לולאה על a ועל b: מרגע שמגיעים אליו, נשארים בו."],
        "\n".join(f"{show_word(w)}: {dfa_run_text(contains_ab, w)}" for w in acc_words) +
        "\n\nמה האוטומט עושה? q = \"התו האחרון היה a\", r = \"כבר ראינו ab\". לכן הוא מקבל בדיוק את המילים שמכילות ab.",
        given=contains_ab, answers=answers))

    # complete_table: length divisible by 3
    len3 = dfa(["r0", "r1", "r2"], "r0", ["r0"], {"r0": "r1 r1", "r1": "r2 r2", "r2": "r0 r0"})
    same_language(len3, lambda w: len(w) % 3 == 0, B)
    len3_partial = dfa(["r0", "r1", "r2"], "r0", ["r0"], {"r0": "r1 r1", "r1": "r2 -", "r2": "- -"})
    E.append(ex("a1-07", "complete_table", "high_school",
        "<p>האוטומט הבא אמור לקבל את המילים מעל {0,1} שאורכן מתחלק ב-3 (כולל ε). "
        "המצב r<sub>i</sub> אומר \"אורך המילה עד עכשיו נותן שארית i בחלוקה ל-3\". חלק מהמעברים חסרים (—):</p>" +
        table_html(len3_partial, B) + "<p>השלימו את הטבלה בעורך ובדקו.</p>",
        ["מה המשמעות של כל מצב? r1 = \"עד עכשיו קראנו מספר תווים שנותן שארית 1\".",
         "קריאת תו (0 או 1) מגדילה את האורך באחד. מה קורה לשארית?",
         "השארית עולה באחד, ואחרי 2 חוזרת ל-0: r1→r2 ו-r2→r0, על שני התווים."],
        "המעברים החסרים: δ(r1,1) = r2, δ(r2,0) = r0, δ(r2,1) = r0.\n"
        "הסבר: כל תו מגדיל את האורך ב-1, ולכן מעבירים את השארית i ל-(i+1) mod 3, בלי קשר לתו.\n\n" + dfa_text(len3),
        automaton_check=check("DFA", B, len3, ["", "000", "101", "111111"], ["0", "11", "0000", "10101"],
                              regex="([01]{3})*", initial=len3_partial)))

    # fix: "contains at least one 0" with a wrong transition
    has0 = dfa(["n", "y"], "n", ["y"], {"n": "y n", "y": "y y"})
    has0_wrong = dfa(["n", "y"], "n", ["y"], {"n": "y n", "y": "y n"})
    same_language(has0, lambda w: "0" in w, B)
    assert any(acc(has0, w) != acc(has0_wrong, w) for w in words(B, 4))
    E.append(ex("a1-08", "fix", "high_school",
        "<p>יעל בנתה DFA למילים מעל {0,1} שמכילות <b>לפחות 0 אחד</b>:</p>" + table_html(has0_wrong, B) +
        "<p>האוטומט שגוי. מצאו מילה שהוא טועה בה, ותקנו אותו בעורך (הוא כבר טעון בעורך).</p>",
        ["נסו מילים קצרות: 0, 1, 01, 10. על איזו מהן האוטומט טועה?",
         "על 01: n →0→ y →1→ n, והמילה נדחית, אבל היא מכילה 0.",
         "אחרי שראינו 0, שום תו לא צריך \"לבטל\" את זה: מ-y צריך להישאר ב-y גם על 1."],
        "מילה שהאוטומט טועה בה: 01 (מכילה 0, אבל האוטומט מסיים ב-n ודוחה).\n"
        "בעצם האוטומט של יעל מקבל את המילים שמסתיימות ב-0.\n"
        "התיקון: δ(y,1) = y. מרגע שראינו 0 נשארים במצב המקבל.\n\n" + dfa_text(has0),
        automaton_check=check("DFA", B, has0, ["0", "01", "10", "1101"], ["", "1", "11", "111"],
                              regex="1*0[01]*", initial=has0_wrong)))

    # ---------------- university ----------------
    E.append(from_old("a1-09", "a1-09", [
        "אל תנסו לזכור את המספר עצמו – הוא יכול להיות גדול כרצוננו. מה מספיק לזכור?",
        "השארית בחלוקה ל-3. אם המספר עד עכשיו הוא v, מה הערך אחרי שמוסיפים ביט b מימין?",
        "הערך החדש הוא 2v+b, ולכן השארית החדשה היא (2r+b) mod 3. שלושה מצבים, m0 התחלה ומקבל.",
    ], lambda w: int(w or "0", 2) % 3 == 0, ["", "0", "11", "110"], ["1", "10", "100", "111"], regex="(0|1(01*0)*1)*"))
    E.append(from_old("a1-10", "a1-10", [
        "בנו שני אוטומטים קטנים: אחד לזוגיות ה-0 ואחד לזוגיות ה-1.",
        "מצבי המכפלה הם זוגות (מצב באוטומט הראשון, מצב בשני): 4 מצבים בסך הכול.",
        "מקבלים רק כשהזוג הוא (\"0 זוגי\", \"1 אי-זוגי\"). כל 0 מחליף את הרכיב הראשון, כל 1 את השני.",
    ], lambda w: w.count("0") % 2 == 0 and w.count("1") % 2 == 1, ["1", "001", "100", "010"], ["", "0", "11", "01"]))

    # third symbol from the end is 1: remember the last three symbols
    names = ["".join(t) for t in itertools.product("01", repeat=3)]
    third = dfa(names, "000", [n for n in names if n[0] == "1"], {n: f"{n[1:]}0 {n[1:]}1" for n in names})
    same_language(third, lambda w: len(w) >= 3 and w[-3] == "1", B)
    E.append(ex("a1-11", "build", "university",
        "בנו DFA מעל {0,1} שמקבל את המילים שבהן <b>התו השלישי מהסוף</b> הוא 1 (מילים באורך קטן מ-3 נדחות).",
        ["הרעיון: לזכור את שלושת התווים האחרונים שנקראו.",
         "כמה אפשרויות יש לשלושה תווים? תנו לכל מצב שם כמו 010. מאיזה מצב מתחילים, כדי שמילים קצרות יידחו?",
         "8 מצבים xyz. במעבר על c עוברים ל-yzc. מתחילים ב-000 (כאילו היו שלושה 0 \"לפני\" המילה), ומקבלים כש-x = 1."],
        "רעיון: המצב הוא שלושת התווים האחרונים. מתחילים ב-000: כך מילה קצרה מ-3 תווים \"מרופדת\" באפסים, "
        "והתו השלישי מהסוף שלה נחשב 0, ולכן היא נדחית כנדרש.\n"
        "מעבר: δ(xyz, c) = yzc. מצבים מקבלים: כל xyz עם x = 1.\n"
        "הערה (תואר): אי אפשר בפחות מ-8 מצבים. כל שתי מילים שונות באורך 3 נבדלות במקום כלשהו, "
        "ואפשר להשלים אותן כך שבדיוק אחת תתקבל (ראו יחידה 5).\n\n" + dfa_text(third),
        automaton_check=check("DFA", B, third, ["100", "0100", "0101", "11111"], ["", "1", "11", "011", "1011"],
                              regex="[01]*1[01]{2}")))

    # find_language: number of 1s divisible by 3
    mod3 = dfa(["c0", "c1", "c2"], "c0", ["c0"], {"c0": "c0 c1", "c1": "c1 c2", "c2": "c2 c0"})
    rx = "0*(10*10*10*)*"
    same_language(mod3, regex_pred(rx), B)
    same_language(mod3, lambda w: w.count("1") % 3 == 0, B)
    E.append(ex("a1-12", "find_language", "university",
        "נתון DFA מעל {0,1}:" + table_html(mod3, B) +
        "<p>תארו במילים את השפה שהוא מקבל, וכתבו ביטוי רגולרי לשפה. נמקו בקצרה.</p>",
        ["מה עושה התו 0 בכל מצב? ומה עושה 1?",
         "0 לא משנה את המצב. 1 מתקדם במעגל c0→c1→c2→c0. מה המצב סופר?",
         "המצב הוא (מספר ה-1 שנקראו) mod 3, ומקבלים רק ב-c0."],
        "השפה: כל המילים שבהן מספר ה-1 מתחלק ב-3 (כולל 0 פעמים, למשל ε ו-000).\n"
        "נימוק (אינווריאנטה): אחרי קריאת w האוטומט נמצא ב-c_k, כאשר k = #1(w) mod 3. "
        "זה נכון ל-ε (c0), ו-0 משאיר את k בעוד ש-1 מקדם אותו באחד מודולו 3.\n"
        "ביטוי רגולרי: 0*(10*10*10*)*",
        given=mod3, answer_regex=rx))

    # fix (university): product for union built with intersection-style accepting states
    pn = dfa(["EN", "EY", "ON", "OY"], "EN", ["EN", "EY", "OY"],
             {"EN": "ON OY", "EY": "ON OY", "ON": "EN EY", "OY": "EN EY"})
    pn_wrong = dict(pn, accept_states=["EY"])
    union_pred = lambda w: len(w) % 2 == 0 or w.endswith("1")
    same_language(pn, union_pred, B)
    same_language(pn_wrong, lambda w: len(w) % 2 == 0 and w.endswith("1"), B)
    E.append(ex("a1-13", "fix", "university",
        "<p>רוצים DFA לשפה L = {w : |w| זוגי} ∪ {w : w מסתיימת ב-1}. בנו מכפלה של שני אוטומטים: "
        "E/O = אורך זוגי/אי-זוגי, N/Y = התו האחרון אינו/הוא 1. התקבל:</p>" + table_html(pn_wrong, B) +
        "<p>המעברים נכונים, אבל קבוצת המצבים המקבלים שגויה. מה השפה שהאוטומט מקבל כרגע? תקנו אותו בעורך.</p>",
        ["כרגע מקבלים רק את EY. איזה תנאי זה, ואיזו פעולה על השפות?",
         "EY = \"אורך זוגי וגם מסתיים ב-1\": זה החיתוך, לא האיחוד.",
         "באיחוד מקבלים זוג אם לפחות רכיב אחד מקבל: F = (F1 × Q2) ∪ (Q1 × F2)."],
        "כרגע F = {EY} = F1 × F2, ולכן האוטומט מקבל את החיתוך: מילים באורך זוגי שמסתיימות ב-1.\n"
        "לאיחוד: F = (F1 × Q2) ∪ (Q1 × F2) = {EN, EY, OY}. רק ON (אורך אי-זוגי ולא מסתיים ב-1) לא מקבל.\n"
        "דוגמה נגדית לאוטומט השגוי: ε (אורך 0, זוגי) צריכה להתקבל ונדחית.\n\n" + dfa_text(pn),
        automaton_check=check("DFA", B, pn, ["", "1", "00", "011"], ["0", "000", "110", "10110"],
                              initial=pn_wrong)))

    # divisible by 5
    m5 = dfa([f"m{i}" for i in range(5)], "m0", ["m0"],
             {f"m{r}": f"m{(2 * r) % 5} m{(2 * r + 1) % 5}" for r in range(5)})
    same_language(m5, lambda w: int(w or "0", 2) % 5 == 0, B, 10)
    E.append(ex("a1-14", "build", "university",
        "בנו DFA מעל {0,1} שמקבל מספרים בינאריים שמתחלקים ב-5 (קוראים מהספרה המשמעותית ביותר; "
        "אפסים מובילים מותרים; המילה הריקה נחשבת 0).",
        ["זה אותו רעיון כמו בתרגיל \"מתחלק ב-3\". מה המצב צריך לזכור?",
         "את השארית בחלוקה ל-5: חמישה מצבים m0..m4.",
         "קריאת ביט b מהמצב m_r מובילה ל-m_((2r+b) mod 5). למשל מ-m3 עם 1: (6+1) mod 5 = 2."],
        "רעיון: המצב m_r אומר שהמספר שנקרא עד עכשיו נותן שארית r בחלוקה ל-5.\n"
        "val(wb) = 2·val(w) + b, ולכן δ(m_r, b) = m_((2r+b) mod 5). באינדוקציה על האורך, המצב אחרי w הוא "
        "val(w) mod 5, ומקבלים רק ב-m0.\n\n" + dfa_text(m5),
        automaton_check=check("DFA", B, m5, ["", "0", "101", "1010", "1111"], ["1", "10", "11", "100", "110"], n=10)))

    E.append(ex("a1-15", "proof", "university",
        "<p>הוכיחו: אם L שפה רגולרית מעל Σ, אז גם המשלים שלה Σ* \\ L רגולרית. "
        "הסבירו גם למה ההוכחה דורשת DFA <b>מלא</b>, ותנו דוגמה קטנה שבה החלפת מצבים מקבלים ב-DFA חלקי נכשלת.</p>",
        ["התחילו מ-DFA מלא A = (Q, Σ, δ, q0, F) עבור L. מה צריך לשנות כדי לקבל בדיוק את מה ש-A דוחה?",
         "ב-DFA מלא, לכל מילה w יש מצב סופי יחיד δ*(q0, w). w ∉ L אם ורק אם המצב הזה לא ב-F.",
         "לדוגמה הנגדית: קחו DFA חלקי למילים שמתחילות ב-1 בלי בור, והחליפו מקבלים. מה קורה ל-0?"],
        "הוכחה: יהי A = (Q, Σ, δ, q0, F) DFA מלא עם L(A) = L (אם הוא לא מלא, מוסיפים מצב בור לא מקבל; "
        "השפה לא משתנה). נגדיר A' = (Q, Σ, δ, q0, Q \\ F). מכיוון ש-δ מלאה, לכל w מוגדר מצב סופי יחיד "
        "p = δ*(q0, w), ואותו מצב בשני האוטומטים. לכן w ∈ L(A') ⇔ p ∈ Q \\ F ⇔ p ∉ F ⇔ w ∉ L. "
        "כלומר L(A') = Σ* \\ L, והמשלים רגולרי.\n\n"
        "למה צריך מלא: אם חסר מעבר, מילה שנתקעת לא מגיעה לשום מצב סופי, ולכן נדחית בשני האוטומטים.\n"
        "דוגמה: מעל {0,1}, האוטומט s →1→ y, y →0,1→ y, F = {y}, בלי מעבר מ-s על 0. הוא מקבל את המילים "
        "שמתחילות ב-1. אחרי החלפה F' = {s}, והמילה 0 עדיין נתקעת ונדחית, למרות שהיא במשלים. "
        "עם בור d (s →0→ d) ההחלפה נותנת F' = {s, d}, והתוצאה נכונה."))

    E.append(ex("a1-16", "proof", "university",
        "<p>נתון ה-DFA מעל {0,1} עם המצבים even (התחלה, מקבל) ו-odd, כאשר 1 מחליף ביניהם ו-0 משאיר במקום. "
        "הוכיחו באינדוקציה על אורך המילה שהאוטומט מקבל בדיוק את המילים שבהן מספר ה-1 זוגי.</p>",
        ["נסחו טענה חזקה יותר, על כל מילה (לא רק על המקובלות): לאן מגיעים אחרי w?",
         "טענה: δ*(even, w) = even אם #1(w) זוגי, ו-odd אחרת. מה הבסיס?",
         "בצעד: w = uσ. הפרידו למקרה σ = 0 (הזוגיות לא משתנה) ולמקרה σ = 1 (הזוגיות מתהפכת)."],
        "טענה: לכל w, δ*(even, w) = even אם #1(w) זוגי, ו-δ*(even, w) = odd אם #1(w) אי-זוגי.\n"
        "בסיס: w = ε. δ*(even, ε) = even ו-#1(ε) = 0 זוגי. ✓\n"
        "צעד: w = uσ, ונניח שהטענה נכונה ל-u. "
        "אם σ = 0: #1(w) = #1(u), וגם δ*(even, w) = δ(δ*(even, u), 0) = δ*(even, u), כי 0 לא משנה מצב. ✓ "
        "אם σ = 1: #1(w) = #1(u) + 1, כלומר הזוגיות מתהפכת, וגם δ(·, 1) מחליף even↔odd. ✓\n"
        "מסקנה: w מתקבלת ⇔ δ*(even, w) = even ⇔ #1(w) זוגי. ∎\n"
        "שימו לב: הוכחנו טענה על כל המצבים (גם על odd), כי בלי זה צעד האינדוקציה לא עובד."))

    # quizzes: explanations + difficulty, ordered by difficulty
    contains01 = dfa(["n", "z", "y"], "n", ["y"], {"n": "z n", "z": "z y", "y": "y y"})
    same_language(contains01, lambda w: "01" in w, B)
    ends1 = dfa(["q0", "q1"], "q0", ["q1"], {"q0": "q0 q1", "q1": "q0 q1"})
    m3 = oldex["a1-09"]["automaton_check"]["reference"]
    explain = {
        "מה פירוש המילה \"דטרמיניסטי\" ב-DFA?": ("אין ניחושים: δ היא פונקציה, ולכל זוג (מצב, תו) יש מעבר אחד בדיוק. כמה מעברים על אותו תו זה NFA.", 1),
        "מתי DFA מקבל מילה?": ("רק המצב שבו מסיימים את הקריאה קובע. מעבר במצב מקבל באמצע לא מספיק.", 1),
        "מתי המילה הריקה ε מתקבלת?": ("על ε לא קוראים אף תו, ולכן נשארים במצב ההתחלה. המילה מתקבלת אם ורק אם הוא מקבל.", 1),
        "באוטומט \"מסתיים ב-1\" מהתיאוריה, באיזה מצב נמצאים אחרי קריאת 0110?": ("q0 →0→ q0 →1→ q1 →1→ q1 →0→ q0. התו האחרון הוא 0, ולכן מסיימים ב-q0.", 2),
        "כמה מעברים יוצאים מכל מצב ב-DFA מלא מעל האלפבית {0,1}?": ("ב-DFA מלא יש מעבר אחד לכל תו באלפבית: שני תווים, שני מעברים.", 1),
        "מהו מצב בור?": ("בור הוא מצב לא מקבל שכל המעברים ממנו חוזרים אליו: מרגע שנכנסים אליו, המילה בטוח נדחית.", 1),
        "איך מסמנים בגרף מצב מקבל?": ("מוסכמה: עיגול כפול למצב מקבל, וחץ נכנס למצב ההתחלה.", 1),
        "כמה מצבים מספיקים ל-DFA שמקבל מילים עם מספר זוגי של 0?": ("מספיק לזכור זוגיות: זוגי/אי-זוגי. מצב אחד לא מספיק, כי ε מתקבלת ו-0 לא.", 2),
        "מה מחזירה δ(q, σ)?": ("δ היא פונקציית המעברים: בהינתן מצב ותו היא מחזירה את המצב הבא.", 1),
        "האם DFA יכול לקבל את כל המילים מעל האלפבית?": ("אם כל המצבים מקבלים, כל מילה מסתיימת במצב מקבל, ו-Σ* מתקבלת. למשל DFA עם מצב אחד מקבל ולולאה.", 2),
        "מה המספר הקטן ביותר של מצבים ב-DFA למילים שאורכן מתחלק ב-3?": ("צריך לזכור את האורך mod 3, שלוש אפשרויות. המילים ε, 0, 00 צריכות להגיע לשלושה מצבים שונים (יחידה 5).", 2),
        "איזו מילה מתקבלת על ידי DFA למילים שמכילות את הרצף 01?": ("רק ב-1001 מופיע 0 ומיד אחריו 1 (בתווים 3–4). ב-110, 111 ו-000 אין 01.", 1),
        "ב-DFA למילים בלי שני 1 רצופים, מה קורה אחרי שקוראים 11?": ("11 כבר הופיע, ושום המשך לא יתקן את זה: עוברים לבור ונשארים בו.", 1),
        "בבניית DFA למילים שמסתיימות ב-00, מה המצב צריך לזכור?": ("מספיק לדעת כמה אפסים רצופים יש בסוף, עד 2: 0, 1, או לפחות 2.", 2),
        "איך מקבלים DFA לשפה המשלימה (כל המילים שהאוטומט דוחה)?": ("ב-DFA מלא לכל מילה יש מצב סופי אחד, ולכן החלפת F ב-Q\\F הופכת קבלה לדחייה. ב-DFA חלקי זה לא עובד (תרגיל 15).", 2),
        "ב-DFA למספרים בינאריים שמתחלקים ב-3 (המצב = השארית), באיזה מצב נמצאים אחרי \"10\"?": ("\"10\" בבינארי הוא 2, ו-2 mod 3 = 2. במעברים: m0 →1→ m1 →0→ m2.", 2),
        "בניית מכפלה של DFA עם 2 מצבים ו-DFA עם 3 מצבים נותנת כמה מצבים?": ("מצבי המכפלה הם הזוגות Q1 × Q2, כלומר 2 · 3 = 6.", 3),
        "איזו מהשפות הבאות אינה רגולרית?": ("aⁿbⁿ דורשת לזכור כמה a היו, מספר לא חסום. את זה נוכיח ביחידה 6 בעזרת למת הניפוח. לשאר יש DFA קטן.", 3),
        "ב-DFA למילים מעל {a,b} שמתחילות ומסתיימות באותה אות, מה קורה במילה aba?": ("aba מתחילה ב-a ומסתיימת ב-a, ולכן היא בשפה ומתקבלת.", 1),
        "למה DFA לא יכול \"לספור\" כמות לא חסומה של תווים?": ("כל הזיכרון של DFA הוא המצב, ויש מספר סופי של מצבים. לכן הוא יכול להבחין רק בין מספר סופי של \"מצבי זיכרון\".", 3),
    }
    verify = {
        "איזו מילה מתקבלת על ידי DFA למילים שמכילות את הרצף 01?": {"type": "accepted_option", "automaton": contains01},
        "באוטומט \"מסתיים ב-1\" מהתיאוריה, באיזה מצב נמצאים אחרי קריאת 0110?":
            {"type": "state_after", "automaton": ends1, "word": "0110", "option_states": ["q1", "q0", None, None]},
        "ב-DFA למספרים בינאריים שמתחלקים ב-3 (המצב = השארית), באיזה מצב נמצאים אחרי \"10\"?":
            {"type": "state_after", "automaton": m3, "word": "10", "option_states": ["m0", "m1", "m2", None]},
    }
    quizzes = []
    for quiz in old["quizzes"]:
        qs = []
        for item in quiz["questions"]:
            text, d = explain[item["question"]]
            qs.append(q(item["question"], item["options"], item["answer"], text, d, verify.get(item["question"])))
        qs.sort(key=lambda x: x["difficulty"])
        quizzes.append({"title": quiz["title"], "questions": qs})

    return {
        "id": 1, "title": old["title"], "level": "high_school",
        "summary": "מה זה אוטומט סופי דטרמיניסטי, איך בונים אחד בשיטה, ואיך מוכיחים שהוא נכון.",
        "theoryHTML": theory, "examples": old["examples"], "exercises": E, "quizzes": quizzes,
        "lab": [
            {"path": "/automaton", "label": "⚙ DFA: מילים שמסתיימות ב-1", "description": "מילים מעל {0,1} שמסתיימות ב-1"},
            {"path": "/automaton", "label": "⚙ DFA: מספר זוגי של 0", "description": "מילים מעל {0,1} שבהן מספר ה-0 זוגי"},
        ],
    }


# ======================================================================
# Unit 2 – NFA, ε moves, subset construction
# ======================================================================

def unit2():
    second_last = nfa(["p", "q", "r"], "p", ["r"], {"p": {"0": "p", "1": "p q"}, "q": {"0": "r", "1": "r"}})
    same_language(second_last, lambda w: len(w) >= 2 and w[-2] == "1", B)
    ends01 = nfa(["p", "q", "r"], "p", ["r"], {"p": {"0": "p q", "1": "p"}, "q": {"1": "r"}})
    same_language(ends01, lambda w: w.endswith("01"), B)
    astar_bstar = nfa(["x", "y"], "x", ["y"], {"x": {"a": "x", EPS: "y"}, "y": {"b": "y"}})
    same_language(astar_bstar, regex_pred("a*b*"), AB)
    union_eps = nfa(["s", "a0", "a1", "b0", "b1"], "s", ["a1", "b1"], {
        "s": {EPS: "a0 b0"}, "a0": {"0": "a0 a1", "1": "a0"}, "b0": {"0": "b1", "1": "b1"}, "b1": {"0": "b0", "1": "b0"}})
    same_language(union_eps, lambda w: w.endswith("0") or len(w) % 2 == 1, B)
    contains11 = nfa(["s", "t", "u"], "s", ["u"], {"s": {"0": "s", "1": "s t"}, "t": {"1": "u"}, "u": {"0": "u", "1": "u"}})
    same_language(contains11, lambda w: "11" in w, B)
    contains101 = nfa(["a", "b", "c", "d"], "a", ["d"], {
        "a": {"0": "a", "1": "a b"}, "b": {"0": "c"}, "c": {"1": "d"}, "d": {"0": "d", "1": "d"}})
    same_language(contains101, lambda w: "101" in w, B)

    # worked subset construction for "second to last is 1" (theory + example)
    sub_names = {frozenset("p"): "{p}", frozenset("pq"): "{p,q}", frozenset("pr"): "{p,r}", frozenset("pqr"): "{p,q,r}"}
    sl_dfa, order = subset_construction(second_last, B, names=lambda S: sub_names[S])
    assert len(order) == 4
    same_language(sl_dfa, lambda w: len(w) >= 2 and w[-2] == "1", B)
    ab_dfa, ab_order = subset_construction(astar_bstar, AB, names=lambda S: set_text(sorted(S)) if S else "∅")
    assert ab_dfa["start_state"] == "{x, y}" and len(ab_order) == 3

    theory = (
        "<h2>מהו אוטומט לא-דטרמיניסטי (NFA)?</h2>"
        "<p>ב-DFA מכל מצב ועל כל תו יש <b>בדיוק</b> מעבר אחד. ב-NFA מותר שיהיו <b>כמה</b> מעברים על אותו תו, "
        "או <b>אף אחד</b>. אפשר לחשוב על זה בשתי דרכים: האוטומט \"מנחש\" בכל פעם לאן להמשיך, "
        "או שהוא עוקב במקביל אחרי <b>כל</b> האפשרויות.</p>"
        "<p><b>מתי NFA מקבל מילה?</b> אם קיימת <b>לפחות</b> דרך ריצה אחת שקוראת את כל המילה ומסתיימת במצב מקבל. "
        "ריצות שנתקעות (אין מעבר) או שמסתיימות במצב לא מקבל פשוט לא נחשבות.</p>"
        "<h2>ההגדרה</h2>"
        "<p>NFA הוא חמישייה N = (Q, Σ, δ, q0, F), כמו DFA, אבל δ מחזירה <b>קבוצה</b> של מצבים: "
        "δ: Q × (Σ ∪ {ε}) → P(Q). למשל δ(p, 1) = {p, q}, או δ(q, 0) = ∅ (אין מעבר).</p>"
        "<h2>דוגמה: התו השני מהסוף הוא 1</h2>"
        "<p>ה-NFA \"מנחש\" שה-1 שהוא קורא עכשיו הוא השני מהסוף: עובר ל-q, קורא עוד תו אחד ומגיע ל-r. "
        "אם הניחוש נכון, המילה נגמרת בדיוק ב-r.</p>" + table_html(second_last, B, "NFA") +
        "<p>ריצה על 0110, כשעוקבים אחרי <b>קבוצת</b> המצבים האפשריים: "
        "{p} →0→ {p} →1→ {p, q} →1→ {p, q, r} →0→ {p, r}. בקבוצה הסופית יש את r, ולכן 0110 מתקבלת.</p>"
        "<h2>מעברי ε</h2>"
        "<p>מעבר ε הוא מעבר <b>בלי לקרוא תו</b>. ה-<b>סגור</b> של מצב, E(q), הוא כל המצבים שאפשר להגיע אליהם "
        "מ-q בעזרת מעברי ε בלבד (כולל q עצמו). בכל שלב של הריצה מוסיפים לקבוצה את הסגור שלה – גם בהתחלה.</p>"
        "<p>דוגמה: ב-NFA ל-a*b* (x →a→ x, x →ε→ y, y →b→ y, y מקבל) מתחילים ב-E(x) = {x, y}. לכן ε מתקבלת.</p>"
        "<h2>מ-NFA ל-DFA: בניית תת-הקבוצות</h2>"
        "<p>כל NFA אפשר להפוך ל-DFA שמקבל אותה שפה. <b>כל מצב של ה-DFA הוא קבוצה של מצבי NFA</b>:</p><ol>"
        "<li>מצב ההתחלה: E({q0}).</li>"
        "<li>לכל קבוצה S ולכל תו a: אוספים את כל המעברים על a מכל המצבים ב-S, ולוקחים סגור ε. זה המעבר של S על a.</li>"
        "<li>חוזרים על צעד 2 לכל קבוצה חדשה שהופיעה, עד שאין חדשות. הקבוצה הריקה ∅ היא בור.</li>"
        "<li>קבוצה היא מצב מקבל אם היא מכילה <b>לפחות מצב מקבל אחד</b> של ה-NFA.</li></ol>"
        "<p>עבור ה-NFA \"השני מהסוף הוא 1\" מתקבלות רק 4 קבוצות:</p>" + table_html(sl_dfa, B) +
        "<h2>טעויות נפוצות</h2><ul>"
        "<li><b>לשכוח את הסגור של מצב ההתחלה.</b> אם יש מעברי ε מ-q0, מצב ההתחלה של ה-DFA הוא E({q0}), לא {q0}.</li>"
        "<li><b>\"ריצה אחת נכשלה, אז המילה נדחית\".</b> לא נכון: מספיקה ריצה אחת מצליחה.</li>"
        "<li><b>קבוצה מקבלת רק אם כל המצבים בה מקבלים.</b> לא נכון: מספיק מצב מקבל אחד.</li>"
        "<li><b>לשכוח את הבור.</b> אם אין אף מעבר מהקבוצה על תו מסוים, המעבר הוא ל-∅, וה-∅ הוא מצב לא מקבל ב-DFA.</li>"
        "<li><b>לכתוב את כל 2ⁿ הקבוצות.</b> מספיק לבנות את הקבוצות שמגיעים אליהן ממצב ההתחלה.</li></ul>" +
        ext("משפט השקילות וגודל האוטומט",
            "<p><b>הרחבת δ למילים:</b> δ*(S, ε) = E(S), ו-δ*(S, wa) = E(⋃<sub>q ∈ δ*(S, w)</sub> δ(q, a)). "
            "L(N) = { w : δ*({q0}, w) ∩ F ≠ ∅ }.</p>"
            "<p><b>משפט (Rabin–Scott):</b> לכל NFA N יש DFA D עם L(D) = L(N). "
            "<b>הוכחה:</b> D הוא בניית תת-הקבוצות. באינדוקציה על |w| מראים ש-δ<sub>D</sub>*(E({q0}), w) = δ<sub>N</sub>*({q0}, w), "
            "כלומר המצב של D הוא בדיוק קבוצת המצבים שה-NFA יכול להיות בהם. מכאן w ∈ L(D) ⇔ הקבוצה פוגשת את F ⇔ w ∈ L(N).</p>"
            "<p><b>מחיר:</b> ל-NFA עם n מצבים יש DFA עם לכל היותר 2ⁿ מצבים, והחסם הזה הדוק: "
            "לשפה L<sub>n</sub> = \"התו ה-n מהסוף הוא 1\" יש NFA עם n+1 מצבים, אבל כל DFA עבורה צריך לפחות 2ⁿ מצבים "
            "(שתי מילים שונות באורך n חייבות להגיע למצבים שונים).</p>"
            "<p><b>סילוק מעברי ε:</b> אפשר לבנות NFA בלי ε על אותם מצבים: δ'(q, a) = E(δ(E(q), a)), "
            "ומצב q מקבל אם E(q) ∩ F ≠ ∅.</p>"
            "<p><b>קשר ליחידה הבאה:</b> בעזרת NFA עם ε קל לבנות איחוד, שרשור וכוכב של שפות רגולריות.</p>")
    )

    examples = [
        "### דוגמה 1 – NFA למילים שמסתיימות ב-01",
        "<p>ב-p ממשיכים לקרוא, ועל 0 אפשר גם \"לנחש\" שזה ה-0 של הסיומת ולעבור ל-q. "
        "מ-q צריך 1 כדי להגיע ל-r, ואחרי r אין מעברים: אם המילה ממשיכה, הניחוש הזה נתקע.</p>" +
        table_html(ends01, B, "NFA") + f"<pre>{run_text(ends01, '1101')}</pre>",
        "### דוגמה 2 – ריצה במקביל, צעד אחר צעד",
        "<p>ה-NFA \"השני מהסוף הוא 1\" על המילה 1011. בכל צעד מחשבים את קבוצת כל המצבים האפשריים:</p>"
        f"<pre>{run_text(second_last, '1011')}</pre>"
        "<p>הקבוצה בסוף מכילה את r, כי יש ניחוש מוצלח: ה-1 במקום השלישי הוא השני מהסוף.</p>",
        "### דוגמה 3 – מעברי ε לאיחוד",
        "<p>רוצים את המילים שמסתיימות ב-0 <b>או</b> שאורכן אי-זוגי. בונים NFA לכל תנאי, ומוסיפים מצב התחלה חדש s "
        "עם מעברי ε לשניהם. E(s) = {s, a0, b0}.</p>" + table_html(union_eps, B, "NFA", epsilon=True) +
        f"<pre>{run_text(union_eps, '10')}</pre>",
        "### דוגמה 4 – בניית תת-הקבוצות",
        "<p>ה-NFA \"השני מהסוף הוא 1\" (3 מצבים) הופך ל-DFA עם 4 מצבים. שמות המצבים הם הקבוצות:</p>" +
        table_html(sl_dfa, B) +
        "<p>למשל מ-{p,q} על 1: δ(p,1) ∪ δ(q,1) = {p,q} ∪ {r} = {p,q,r}. הקבוצות שמכילות r מקבלות.</p>",
        "### דוגמה 5 – בניית תת-הקבוצות עם ε",
        "<p>ה-NFA ל-a*b*: x →a→ x, x →ε→ y, y →b→ y, ו-y מקבל. מצב ההתחלה של ה-DFA הוא E({x}) = {x, y}. "
        "מ-{y} על a אין מעבר, ולכן מגיעים לבור ∅.</p>" + table_html(ab_dfa, AB),
        "### דוגמה 6 – למה NFA נוח?",
        "<p>NFA למילים שמכילות 101: \"מנחשים\" איפה הרצף מתחיל, ובודקים אותו. ארבעה מצבים, וכל אחד מסביר את עצמו. "
        "ב-DFA צריך לחשוב מה קורה כשהרצף \"נשבר\" באמצע (למשל 1001), וזה הרבה יותר קל לטעות בו.</p>" +
        table_html(contains101, B, "NFA"),
    ]

    E = []
    # ---------------- high school ----------------
    w1 = ["", "01", "101", "0110", "001", "10"]
    E.append(ex("a2-01", "accept", "high_school",
        "נתון NFA מעל {0,1}:" + table_html(ends01, B, "NFA") +
        "<p>לכל אחת מהמילים ε, 01, 101, 0110, 001, 10: חשבו את קבוצת המצבים אחרי כל תו, וקבעו אם המילה מתקבלת.</p>",
        ["מתחילים בקבוצה {p}. בכל צעד מאחדים את המעברים של כל המצבים בקבוצה.",
         "אם למצב אין מעבר על התו, הוא פשוט \"נעלם\" מהקבוצה.",
         "המילה מתקבלת אם בקבוצה הסופית יש את r. נסו לנחש: מה השפה?"],
        "\n\n".join(f"המילה {show_word(w)}:\n{run_text(ends01, w)}" for w in w1) +
        "\n\nהשפה: המילים שמסתיימות ב-01.",
        given=ends01, answers=[{"word": w, "accepted": acc(ends01, w)} for w in w1]))
    w2 = ["", "aab", "ba", "bbb", "aba"]
    E.append(ex("a2-02", "accept", "high_school",
        "נתון NFA מעל {a,b} עם מעבר ε:" + table_html(astar_bstar, AB, "NFA", epsilon=True) +
        "<p>לכל אחת מהמילים ε, aab, ba, bbb, aba: חשבו את קבוצות המצבים (כולל סגור ε) וקבעו אם המילה מתקבלת.</p>",
        ["מה הסגור של x? אל תשכחו להוסיף אותו כבר בהתחלה.",
         "E(x) = {x, y}. אחרי כל תו מוסיפים שוב את הסגור.",
         "אחרי b אי אפשר לחזור ל-x. מה זה אומר על a שמופיע אחרי b?"],
        "\n\n".join(f"המילה {show_word(w)}:\n{run_text(astar_bstar, w)}" for w in w2) +
        "\n\nהשפה: a*b* – קודם כמה a (אולי אף אחד), ואחריהם כמה b.",
        given=astar_bstar, answers=[{"word": w, "accepted": acc(astar_bstar, w)} for w in w2]))
    E.append(ex("a2-03", "find_language", "high_school",
        "נתון NFA מעל {0,1}:" + table_html(contains11, B, "NFA") +
        "<p>איזו שפה הוא מקבל? כתבו תיאור במילים וביטוי רגולרי.</p>",
        ["מה קורה ב-s? וב-u? אלו מצבים שקוראים הכול.",
         "הדרך היחידה להגיע מ-s ל-u היא s →1→ t →1→ u.",
         "צריך להופיע איפשהו 11. לפני ואחרי – כל דבר."],
        "השפה: כל המילים שמכילות את הרצף 11.\n"
        "הסבר: ב-s ה-NFA קורא תחילית כלשהי, ואז \"מנחש\" שמתחיל 11, קורא אותו (s→t→u), וב-u קורא את שאר המילה.\n"
        "ביטוי רגולרי: (0|1)*11(0|1)*",
        given=contains11, answer_regex="[01]*11[01]*"))
    E.append(ex("a2-04", "build", "high_school",
        "בנו NFA מעל {0,1} עם 3 מצבים שמקבל את המילים שבהן <b>התו השני מהסוף</b> הוא 1. השתמשו בעורך ה-NFA.",
        ["אל תנסו לזכור את התווים האחרונים כמו ב-DFA. \"נחשו\" מתי מגיע ה-1 החשוב.",
         "מצב התחלה שקורא הכול (לולאה על 0 ועל 1), ועל 1 אפשר גם לעבור למצב חדש.",
         "p →0,1→ p, p →1→ q, q →0,1→ r, ו-r מקבל בלי מעברים יוצאים."],
        "רעיון: ב-p קוראים תחילית כלשהי. כשמגיע 1 ש\"מנחשים\" שהוא השני מהסוף, עוברים ל-q. "
        "מ-q קוראים בדיוק תו אחד ומגיעים ל-r. ל-r אין מעברים, ולכן אם הניחוש מוקדם מדי – הריצה נתקעת.\n\n" +
        nfa_text(second_last),
        automaton_check=check("NFA", B, second_last, ["10", "11", "010", "0111"], ["", "1", "01", "100", "0001"],
                              regex="[01]*1[01]")))
    last_equal = nfa(["s", "z", "o", "f"], "s", ["f"], {"s": {"0": "s z", "1": "s o"}, "z": {"0": "f"}, "o": {"1": "f"}})
    same_language(last_equal, lambda w: w.endswith("00") or w.endswith("11"), B)
    E.append(ex("a2-05", "build", "high_school",
        "בנו NFA מעל {0,1} שמקבל את המילים שמסתיימות ב-00 <b>או</b> ב-11.",
        ["ב-NFA אפשר \"לנחש\" ששני התווים האחרונים מתחילים עכשיו. כמה אפשרויות יש לניחוש?",
         "שני \"ענפים\": אחד לסיומת 00 ואחד לסיומת 11. מצב התחלה שקורא הכול, ומעבר לכל ענף.",
         "s →0,1→ s, s →0→ z →0→ f, s →1→ o →1→ f. f מקבל."],
        "רעיון: מצב ההתחלה s קורא תחילית כלשהי. על 0 אפשר לנחש שזו ההתחלה של 00 (s→z), ועל 1 – של 11 (s→o). "
        "משם צריך עוד תו זהה כדי להגיע ל-f, ו-f חייב להיות סוף המילה (אין ממנו מעברים).\n\n" + nfa_text(last_equal),
        automaton_check=check("NFA", B, last_equal, ["00", "11", "100", "0011"], ["", "0", "01", "110", "1001"],
                              regex="[01]*(00|11)")))
    e01_names = {frozenset("p"): "P", frozenset("pq"): "PQ", frozenset("pr"): "PR"}
    e01_dfa, e01_order = subset_construction(ends01, B, names=lambda S: e01_names[S])
    same_language(e01_dfa, lambda w: w.endswith("01"), B)
    E.append(ex("a2-06", "build", "high_school",
        "בעזרת בניית תת-הקבוצות, הפכו ל-DFA את ה-NFA הבא (המילים שמסתיימות ב-01). "
        "תנו למצבים שמות לפי הקבוצות, למשל P = {p}, PQ = {p,q}." + table_html(ends01, B, "NFA"),
        ["מצב ההתחלה הוא {p}. חשבו לאן מגיעים ממנו על 0 ועל 1.",
         "מ-{p}: על 0 מגיעים ל-{p,q}, על 1 נשארים ב-{p}. עכשיו חשבו מ-{p,q}.",
         "יש שלוש קבוצות בסך הכול: {p}, {p,q}, {p,r}. רק {p,r} מקבלת."],
        "מתחילים ב-{p} וממשיכים רק עם קבוצות שמגיעים אליהן:\n"
        "{p}: 0 → {p,q}, 1 → {p}\n{p,q}: 0 → {p,q}, 1 → {p} ∪ {r} = {p,r}\n{p,r}: 0 → {p,q}, 1 → {p}\n"
        "קבוצה מקבלת: {p,r} (מכילה את r).\n\n" + dfa_text(e01_dfa),
        automaton_check=check("DFA", B, e01_dfa, ["01", "001", "101", "1101"], ["", "0", "10", "011", "010"],
                              regex="[01]*01")))
    c11_names = {frozenset("s"): "S", frozenset("st"): "ST", frozenset("stu"): "STU", frozenset("su"): "SU"}
    c11_dfa, c11_order = subset_construction(contains11, B, names=lambda S: c11_names[S])
    same_language(c11_dfa, lambda w: "11" in w, B)
    c11_partial = {**c11_dfa, "transitions": {"S": dict(c11_dfa["transitions"]["S"]), "ST": {"0": c11_dfa["transitions"]["ST"]["0"]},
                                              "STU": {"0": c11_dfa["transitions"]["STU"]["0"]}, "SU": {}}}
    E.append(ex("a2-07", "complete_table", "high_school",
        "<p>זה ה-NFA מתרגיל 3 (מכיל 11):</p>" + table_html(contains11, B, "NFA") +
        "<p>התחלנו לבנות ממנו DFA בבניית תת-הקבוצות (S = {s}, ST = {s,t}, STU = {s,t,u}, SU = {s,u}). השלימו את המעברים החסרים (—) בעורך:</p>" +
        table_html(c11_partial, B),
        ["כדי לחשב מעבר של קבוצה, מאחדים את המעברים של כל המצבים שבה.",
         "למשל מ-ST על 1: δ(s,1) ∪ δ(t,1) = {s,t} ∪ {u}. איזה מצב זה?",
         "ST-1 → STU. מ-STU ומ-SU על 1 מגיעים ל-STU, ומ-SU על 0 נשארים ב-SU."],
        "המעברים החסרים:\nδ(ST,1) = {s,t} ∪ {u} = STU\nδ(STU,1) = {s,t} ∪ {u} ∪ {u} = STU\n"
        "δ(SU,0) = {s} ∪ {u} = SU\nδ(SU,1) = {s,t} ∪ {u} = STU\n"
        "שימו לב: אחרי שמגיעים ל-u, הוא נשאר בכל הקבוצות – כי מרגע שראינו 11, המילה מתקבלת.\n\n" + dfa_text(c11_dfa),
        automaton_check=check("DFA", B, c11_dfa, ["11", "011", "110", "10110"], ["", "1", "10", "0101", "1010"],
                              regex="[01]*11[01]*", initial=c11_partial)))
    s1e0 = nfa(["a", "b", "c"], "a", ["c"], {"a": {"1": "b"}, "b": {"0": "b c", "1": "b"}})
    s1e0_wrong = nfa(["a", "b", "c"], "a", ["c"], {"a": {"1": "b"}, "b": {"0": "c", "1": "b"}})
    same_language(s1e0, lambda w: w.startswith("1") and w.endswith("0"), B)
    assert not acc(s1e0_wrong, "100") and acc(s1e0, "100")
    E.append(ex("a2-08", "fix", "high_school",
        "<p>דני בנה NFA למילים מעל {0,1} ש<b>מתחילות ב-1 ומסתיימות ב-0</b>:</p>" +
        table_html(s1e0_wrong, B, "NFA", ) + "<p>הוא דוחה מילה שצריכה להתקבל. מצאו אותה ותקנו את ה-NFA בעורך.</p>",
        ["נסו מילים שמתחילות ב-1 ומסתיימות ב-0: 10, 110, 100.",
         "על 100: a →1→ {b} →0→ {c} →0→ ∅. הריצה נתקעה. מה היה צריך לקרות על ה-0 הראשון?",
         "על 0 ב-b צריך שתי אפשרויות: להישאר ב-b (זה לא ה-0 האחרון) או לעבור ל-c (זה ה-0 האחרון)."],
        "מילה שנדחית בטעות: 100.\nהבעיה: δ(b,0) = {c} בלבד, ולכן כל 0 \"מכריח\" לסיים. "
        "התיקון: δ(b,0) = {b, c}. כך ה-NFA יכול להמשיך לקרוא אחרי 0 שאינו האחרון.\n\n" + nfa_text(s1e0),
        automaton_check=check("NFA", B, s1e0, ["10", "100", "1010", "110"], ["", "0", "1", "01", "101"],
                              regex="1[01]*0", initial=s1e0_wrong)))

    # ---------------- university ----------------
    u_dfa, u_order = subset_construction(union_eps, B)
    same_language(u_dfa, lambda w: w.endswith("0") or len(w) % 2 == 1, B)
    mapping = "\n".join(f"{u_dfa['states'][i]} = {set_text(sorted(S, key=union_eps['states'].index))}" for i, S in enumerate(u_order))
    E.append(ex("a2-09", "build", "university",
        "הפכו ל-DFA את ה-NFA עם מעברי ה-ε מדוגמה 3 (מסתיים ב-0 <b>או</b> אורך אי-זוגי), בעזרת בניית תת-הקבוצות. "
        "אפשר לקרוא למצבים D0, D1, … ולרשום בצד איזו קבוצה כל אחד מייצג." + table_html(union_eps, B, "NFA", epsilon=True),
        ["מצב ההתחלה הוא הסגור E({s}). מה הוא?",
         "E({s}) = {s, a0, b0}. ממנו על 0: {a0, a1} ∪ {b1}, ועל 1: {a0} ∪ {b1}. (s עצמו לא קורא תווים.)",
         f"יוצאות {len(u_order)} קבוצות. קבוצה מקבלת אם יש בה a1 או b1."],
        "מצב ההתחלה: E({s}) = {s, a0, b0}. ממשיכים רק עם קבוצות שמגיעים אליהן, ובכל צעד לוקחים סגור ε "
        "(כאן אין ε מלבד מ-s, ולכן הסגור לא מוסיף דבר אחרי ההתחלה).\n" + mapping +
        "\nקבוצה מקבלת אם היא מכילה a1 או b1.\n\n" + dfa_text(u_dfa),
        automaton_check=check("DFA", B, u_dfa, ["0", "1", "10", "111", "0110"], ["", "01", "11", "0101"])))
    s1_or_even = nfa(["s", "a", "b", "e", "o"], "s", ["b", "e"], {
        "s": {EPS: "a e"}, "a": {"1": "b"}, "b": {"0": "b", "1": "b"}, "e": {"0": "o", "1": "o"}, "o": {"0": "e", "1": "e"}})
    same_language(s1_or_even, lambda w: w.startswith("1") or len(w) % 2 == 0, B)
    E.append(ex("a2-10", "build", "university",
        "בנו NFA עם מעברי ε מעל {0,1} לשפה L1 ∪ L2, כאשר L1 = המילים שמתחילות ב-1 ו-L2 = המילים באורך זוגי. "
        "השתמשו במצב התחלה חדש עם מעברי ε (עמודת ε בעורך).",
        ["בנו קודם NFA (או DFA) קטן לכל שפה בנפרד.",
         "מצב התחלה חדש s, עם ε לשני מצבי ההתחלה. הוא עצמו לא מקבל ולא קורא תווים.",
         "L1: a →1→ b, ב-b לולאה, b מקבל. L2: e ↔ o על כל תו, e מקבל. s →ε→ a, e."],
        "בנייה סטנדרטית לאיחוד: s →ε→ a (התחלה של L1), s →ε→ e (התחלה של L2). המצבים המקבלים הם המקבלים של שני החלקים.\n"
        "נכונות: כל ריצה מקבלת בוחרת בצעד הראשון אחד משני החלקים, ומשם רצה בדיוק כמו האוטומט של החלק הזה. "
        "לכן L(N) = L1 ∪ L2. שימו לב ש-ε מתקבלת (אורך 0 זוגי) דרך e.\n\n" + nfa_text(s1_or_even, epsilon=True),
        automaton_check=check("NFA", B, s1_or_even, ["", "1", "00", "100", "0101"], ["0", "000", "01011"], epsilon=True)))
    a_any_b = nfa(["s", "x", "y", "f"], "s", ["f"], {
        "s": {"a": "s x", "b": "s"}, "x": {"a": "y", "b": "y"}, "y": {"b": "f"}, "f": {"a": "f", "b": "f"}})
    same_language(a_any_b, lambda w: any(w[i] == "a" and w[i + 2] == "b" for i in range(len(w) - 2)), AB)
    E.append(ex("a2-11", "build", "university",
        "בנו NFA מעל {a,b} למילים שבהן יש a שבדיוק <b>שני מקומות</b> אחריו מופיע b (כלומר מופיע רצף מהצורה a?b).",
        ["\"נחשו\" את ה-a המתאים, ובדקו את שני התווים שאחריו.",
         "s קורא הכול, ועל a יכול גם לעבור ל-x. מ-x קוראים תו כלשהו, ואז חייב להגיע b.",
         "s →a,b→ s, s →a→ x, x →a,b→ y, y →b→ f, ו-f מקבל עם לולאה על הכול."],
        "רעיון: מנחשים מאיפה מתחיל הרצף a?b, בודקים אותו, ואז ממשיכים לקרוא כל דבר.\n"
        "הערה: DFA לאותה שפה צריך לזכור את שני התווים האחרונים ועוד אם כבר נמצא רצף – ב-NFA זה ארבעה מצבים פשוטים.\n\n" +
        nfa_text(a_any_b, AB),
        automaton_check=check("NFA", AB, a_any_b, ["aab", "abb", "baab", "aabaa"], ["", "ab", "aba", "bbab", "aaa"],
                              regex="[ab]*a[ab]b[ab]*")))
    E.append(ex("a2-12", "proof", "university",
        "<p>יהי N = (Q, Σ, δ, q0, F) NFA בלי מעברי ε, ויהי D ה-DFA מבניית תת-הקבוצות, עם מצב התחלה {q0}. "
        "הוכיחו באינדוקציה על |w| ש-δ<sub>D</sub>*({q0}, w) = δ<sub>N</sub>*({q0}, w) לכל w, והסיקו ש-L(D) = L(N).</p>",
        ["כתבו מה זה δ_N*({q0}, w): קבוצת כל המצבים שיש אליהם ריצה על w.",
         "בסיס: w = ε. שני הצדדים שווים ל-{q0}. בצעד: w = ua, והשתמשו בהגדרת המעבר של D על קבוצה.",
         "δ_D(S, a) = ⋃_{q∈S} δ(q, a). הציבו S = δ_D*({q0}, u) והשתמשו בהנחת האינדוקציה."],
        "טענה: לכל w ∈ Σ*, δ_D*({q0}, w) = δ_N*({q0}, w), כאשר δ_N*({q0}, w) היא קבוצת המצבים שיש אליהם ריצה של N על w.\n"
        "בסיס: δ_D*({q0}, ε) = {q0} = δ_N*({q0}, ε).\n"
        "צעד: w = ua. לפי ההגדרה, δ_D*({q0}, ua) = δ_D(δ_D*({q0}, u), a) = ⋃_{q ∈ δ_D*({q0}, u)} δ(q, a). "
        "לפי הנחת האינדוקציה זה ⋃_{q ∈ δ_N*({q0}, u)} δ(q, a), וזו בדיוק קבוצת המצבים שיש אליהם ריצה על ua "
        "(ריצה על ua = ריצה על u למצב q ואז מעבר על a). ✓\n"
        "מסקנה: w ∈ L(D) ⇔ δ_D*({q0}, w) ∈ F_D ⇔ δ_N*({q0}, w) ∩ F ≠ ∅ ⇔ קיימת ריצה מקבלת ⇔ w ∈ L(N). ∎\n"
        "עם מעברי ε: מחליפים {q0} ב-E({q0}) ומוסיפים סגור בכל צעד; ההוכחה זהה."))
    E.append(ex("a2-13", "proof", "university",
        "<p>תהי L<sub>n</sub> = { w ∈ {0,1}* : התו ה-n מהסוף של w הוא 1 }. הוכיחו שכל DFA שמקבל את L<sub>n</sub> "
        "צריך לפחות 2ⁿ מצבים (למרות שיש לה NFA עם n+1 מצבים).</p>",
        ["כמה מילים שונות יש באורך n? הראו שכל שתיים מהן חייבות להגיע למצבים שונים.",
         "קחו שתי מילים שונות u ≠ v באורך n. הן שונות במקום כלשהו i. מה קורה אם מוסיפים לשתיהן אותה סיומת z?",
         "בחרו z באורך i−1 (כל סיומת). אז התו במקום i נהיה התו ה-n מהסוף, ובדיוק אחת מ-uz, vz בשפה."],
        "יש 2ⁿ מילים באורך n. נראה שכל שתיים שונות u ≠ v מגיעות במצבים שונים בכל DFA A עבור L_n.\n"
        "יהי i המקום הראשון (משמאל, 1 ≤ i ≤ n) שבו u ו-v שונות, ובלי הגבלת הכלליות u_i = 1, v_i = 0. "
        "נבחר z = 0^(i−1). ב-uz וב-vz יש n + i − 1 תווים, והתו ה-n מהסוף הוא התו במקום i. לכן uz ∈ L_n ו-vz ∉ L_n.\n"
        "אם δ*(q0, u) = δ*(q0, v), אז גם δ*(q0, uz) = δ*(q0, vz), ו-A היה מקבל או דוחה את שתיהן – סתירה.\n"
        "לכן 2ⁿ המילים מגיעות ל-2ⁿ מצבים שונים, ו-|Q| ≥ 2ⁿ. ∎\n"
        "(זה מקרה פרטי של משפט מייהיל–נרוד, יחידה 5.)"))
    star01 = nfa(["s", "t", "u"], "s", ["s"], {"s": {"0": "t"}, "t": {"1": "u"}, "u": {EPS: "s"}})
    same_language(star01, regex_pred("(01)*"), B)
    E.append(ex("a2-14", "find_language", "university",
        "נתון NFA עם מעבר ε מעל {0,1}:" + table_html(star01, B, "NFA", epsilon=True) +
        "<p>מצאו את השפה שלו, כתבו ביטוי רגולרי, והסבירו את תפקיד מעבר ה-ε.</p>",
        ["מצב ההתחלה גם מקבל. מה זה אומר על ε?",
         "הדרך היחידה לחזור ל-s היא s →0→ t →1→ u →ε→ s.",
         "כל \"סיבוב\" קורא בדיוק 01. כמה סיבובים מותר לעשות?"],
        "השפה: (01)* – אפס או יותר חזרות של 01: ε, 01, 0101, ...\n"
        "הסבר: כל ריצה מקבלת מסתיימת ב-s (המצב המקבל היחיד, וגם u מגיע אליו ב-ε). כל חזרה ל-s קוראת בדיוק 01. "
        "מעבר ה-ε u → s הוא \"הלולאה\" של הכוכב: הוא מאפשר להתחיל חזרה נוספת, וזו בדיוק הבנייה של כוכב קליני ביחידה 3.",
        given=star01, answer_regex="(01)*"))
    ab_wrong = dfa(["X", "XY", "Y", "E"], "X", ["XY", "Y"],
                   {"X": "XY E", "XY": "XY Y", "Y": "E Y", "E": "E E"}, AB)
    ab_right = dfa(["XY", "Y", "E"], "XY", ["XY", "Y"], {"XY": "XY Y", "Y": "E Y", "E": "E E"}, AB)
    same_language(ab_right, regex_pred("a*b*"), AB)
    assert not acc(ab_wrong, "") and not acc(ab_wrong, "b")
    E.append(ex("a2-15", "fix", "university",
        "<p>רון הפך ל-DFA את ה-NFA ל-a*b* (x →a→ x, x →ε→ y, y →b→ y, y מקבל), וקיבל:</p>" + table_html(ab_wrong, AB) +
        "<p>(XY = {x,y}, Y = {y}, E = ∅.) ה-DFA דוחה מילים שצריך לקבל. מה הטעות בבנייה? תקנו בעורך.</p>",
        ["בדקו את ε ואת b. מה ה-DFA עושה עליהן?",
         "מה צריך להיות מצב ההתחלה של ה-DFA כשיש מעברי ε ממצב ההתחלה של ה-NFA?",
         "רון שכח את הסגור: מצב ההתחלה צריך להיות E({x}) = {x,y} = XY, ואז X מיותר."],
        "הטעות: מצב ההתחלה נבחר {x} במקום הסגור E({x}) = {x, y}. לכן ε ו-b נדחות, למרות שהן ב-a*b*.\n"
        "התיקון: מצב ההתחלה הוא XY (ואפשר למחוק את X, כי אי אפשר להגיע אליו).\n\n" + dfa_text(ab_right, AB),
        automaton_check=check("DFA", AB, ab_right, ["", "a", "b", "aabb"], ["ba", "aba", "bba"], regex="a*b*",
                              initial=ab_wrong)))
    w16 = ["1", "10", "11", "0101", "110"]
    E.append(ex("a2-16", "accept", "university",
        "<p>ב-NFA עם מעברי ε מדוגמה 3 (מסתיים ב-0 או אורך אי-זוגי):</p>" + table_html(union_eps, B, "NFA", epsilon=True) +
        "<p>לכל מילה מ-1, 10, 11, 0101, 110: חשבו את קבוצות המצבים אחרי כל תו (עם סגור ε), וקבעו אם היא מתקבלת. "
        "נמקו כל תשובה גם לפי תיאור השפה.</p>",
        ["הקבוצה הראשונה היא E({s}). s עצמו לא קורא אף תו.",
         "המעברים של b0/b1 תלויים רק באורך; המעברים של a0/a1 בודקים את התו האחרון.",
         "a1 בקבוצה ⇔ התו האחרון 0; b1 בקבוצה ⇔ האורך אי-זוגי."],
        "\n\n".join(f"המילה {show_word(w)}:\n{run_text(union_eps, w)}" for w in w16) +
        "\n\nבדיקה מול התיאור: 1 (אורך 1, אי-זוגי) ✔; 10 (מסתיים ב-0) ✔; 11 (אורך זוגי ומסתיים ב-1) ✘; "
        "0101 (אורך 4 ומסתיים ב-1) ✘; 110 (מסתיים ב-0, וגם אורך 3) ✔.",
        given=union_eps, answers=[{"word": w, "accepted": acc(union_eps, w)} for w in w16]))

    quiz = {"title": "שאלון – NFA ובניית תת-הקבוצות", "questions": [
        q("מתי NFA מקבל מילה?",
          ["כשכל הריצות מסתיימות במצב מקבל", "כשקיימת לפחות ריצה אחת שקוראת את כל המילה ומסתיימת במצב מקבל",
           "כשהריצה הראשונה מסתיימת במצב מקבל", "כשאף ריצה לא נתקעת"], 1,
          "זו ההגדרה: מספיקה ריצה אחת מוצלחת. ריצות אחרות יכולות להיתקע או להסתיים במצב לא מקבל.", 1),
        q("מהו מעבר ε?",
          ["מעבר שקורא את התו ε מהמילה", "מעבר למצב הבור", "מעבר בלי לקרוא תו", "מעבר שמסיים את הריצה"], 2,
          "ε היא המילה הריקה: במעבר ε עוברים מצב בלי לצרוך אף תו מהקלט.", 1),
        q("ב-NFA, למצב q אין מעבר על התו 0 (δ(q,0) = ∅). מה קורה לריצה שנמצאת ב-q וקוראת 0?",
          ["היא עוברת לבור ומקבלת", "היא נתקעת ולא תורמת לקבלה", "היא נשארת ב-q", "כל ה-NFA דוחה את המילה"], 1,
          "הריצה הזו פשוט מסתיימת בלי קבלה. ריצות אחרות עדיין יכולות לקבל, ולכן ה-NFA לא בהכרח דוחה.", 1),
        q("ה-NFA מתרגיל 1 מקבל את המילים שמסתיימות ב-01. איזו מהמילים הבאות הוא מקבל?",
          ["010", "1101", "0110", "ε"], 1,
          "רק 1101 מסתיימת ב-01. בדיקה בריצה: {p} →1→ {p} →1→ {p} →0→ {p,q} →1→ {p,r}, ו-r מקבל.", 2,
          {"type": "accepted_option", "automaton": ends01}),
        q("ב-NFA מדוגמה 3 (s →ε→ a0, b0), מהו הסגור E(s)?",
          ["{s}", "{a0, b0}", "{s, a0, b0}", "{s, a0, a1, b0, b1}"], 2,
          "הסגור כולל את s עצמו ואת כל מה שמגיעים אליו במעברי ε בלבד: a0 ו-b0. a1 ו-b1 דורשים קריאת תו.", 2),
        q("בבניית תת-הקבוצות, מתי קבוצה S היא מצב מקבל של ה-DFA?",
          ["כשכל המצבים ב-S מקבלים", "כשיש ב-S לפחות מצב מקבל אחד של ה-NFA", "כש-S מכילה את מצב ההתחלה", "כש-S אינה ריקה"], 1,
          "S היא כל המצבים שה-NFA יכול להיות בהם. מספיק שאחד מהם מקבל כדי שיש ריצה מקבלת.", 2),
        q("ל-NFA יש 4 מצבים. מה המספר הגדול ביותר של מצבים שיכול לצאת בבניית תת-הקבוצות?",
          ["4", "8", "16", "24"], 2,
          "כל מצב של ה-DFA הוא תת-קבוצה של 4 המצבים, ויש 2⁴ = 16 תת-קבוצות (כולל ∅).", 2),
        q("ל-NFA יש מעברי ε ממצב ההתחלה q0. מה מצב ההתחלה של ה-DFA בבניית תת-הקבוצות?",
          ["{q0}", "E({q0}) – הסגור של q0", "∅", "קבוצת כל המצבים"], 1,
          "כבר לפני שקוראים תו, ה-NFA יכול להיות בכל מצב שמגיעים אליו ב-ε. שכחת הסגור היא הטעות בתרגיל 15.", 3),
        q("איזו טענה נכונה?",
          ["יש שפות שרק NFA מקבל ואף DFA לא", "NFA ו-DFA מקבלים בדיוק את אותן שפות – הרגולריות",
           "DFA חזק יותר כי הוא דטרמיניסטי", "NFA עם ε חזק יותר מ-NFA בלי ε"], 1,
          "בניית תת-הקבוצות הופכת כל NFA (גם עם ε) ל-DFA שקול, ו-DFA הוא מקרה פרטי של NFA. היתרון של NFA הוא נוחות וגודל, לא כוח.", 3),
        q("מה המספר הקטן ביותר של מצבים ב-DFA לשפה \"התו השלישי מהסוף הוא 1\"?",
          ["3", "4", "6", "8"], 3,
          "כל שתי מילים שונות באורך 3 חייבות להגיע למצבים שונים (תרגיל 13 עם n = 3), ולכן צריך לפחות 2³ = 8, "
          "וה-DFA מתרגיל 11 ביחידה 1 מראה ש-8 מספיקים.", 3),
    ]}

    return {
        "id": 2, "title": "אוטומט לא-דטרמיניסטי (NFA) ומעברי ε", "level": "high_school",
        "summary": "ניחוש וריצה במקביל, מעברי ε, ובניית תת-הקבוצות שהופכת כל NFA ל-DFA.",
        "theoryHTML": theory, "examples": examples, "exercises": E, "quizzes": [quiz],
        "lab": [
            {"path": "/automaton", "label": "⚙ DFA: התו השני מהסוף הוא 1",
             "description": "מילים מעל {0,1} שהתו השני מהסוף שלהן הוא 1"},
            {"path": "/automaton", "label": "⚙ DFA: מילים שמסתיימות ב-01", "description": "מילים מעל {0,1} שמסתיימות ב-01"},
        ],
    }


# ======================================================================
# verification of a whole module (independent of the repo tests)
# ======================================================================

KINDS = {"build", "accept", "find_language", "complete_table", "fix", "proof"}


def verify(m):
    ids = [e["id"] for e in m["exercises"]]
    assert len(ids) == len(set(ids)) and all(i.startswith(f"a{m['id']}-") for i in ids)
    lv = [e["level"] for e in m["exercises"]]
    assert lv.count("high_school") == lv.count("university") >= 5, lv
    for e in m["exercises"]:
        assert e["kind"] in KINDS
        c = e.get("automaton_check")
        if e["kind"] in {"build", "fix", "complete_table"}:
            assert c, e["id"]
        if c:
            ref, al = c["reference"], c["alphabet"]
            if c["type"] == "DFA":
                assert is_total_dfa(ref, al), e["id"]
            assert all(acc(ref, w) for w in c["must_accept"]) and not any(acc(ref, w) for w in c["must_reject"]), e["id"]
            if "language_regex" in c:
                same_language(ref, regex_pred(c["language_regex"]), al, c["exhaustive_up_to"])
            if "initial" in c:
                ini = c["initial"]
                if e["kind"] == "fix":
                    assert any(acc(ini, w) != acc(ref, w) for w in words(al, c["exhaustive_up_to"])), e["id"]
                if e["kind"] == "complete_table":
                    for s, row in ini["transitions"].items():
                        for a, t in row.items():
                            assert ref["transitions"][s][a] == t, (e["id"], s, a)
        if e["kind"] == "accept":
            assert e["answers"] and all(acc(e["given"], x["word"]) == x["accepted"] for x in e["answers"])
            assert any(x["accepted"] for x in e["answers"]) and not all(x["accepted"] for x in e["answers"])
        if e["kind"] == "find_language":
            same_language(e["given"], regex_pred(e["answer_regex"]), sorted({a for r in e["given"]["transitions"].values() for a in r} - {EPS}))
    for quiz in m["quizzes"]:
        assert len(quiz["questions"]) == 10
        ds = [x["difficulty"] for x in quiz["questions"]]
        assert ds == sorted(ds)
        for x in quiz["questions"]:
            assert len(set(x["options"])) == len(x["options"]) and 0 <= x["answer"] < len(x["options"])
            v = x.get("verify")
            if v and v["type"] in ("accepted_option", "rejected_option"):
                want = v["type"] == "accepted_option"
                hits = [i for i, o in enumerate(x["options"]) if acc(v["automaton"], "" if o == "ε" else o) == want]
                assert hits == [x["answer"]], (x["question"], hits)
            if v and v["type"] == "state_after":
                (state,) = run(v["automaton"], v["word"])
                hits = [i for i, s in enumerate(v["option_states"]) if s == state]
                assert hits == [x["answer"]], (x["question"], hits)


def write(m):
    verify(m)
    d = ROOT / f"module-{m['id']}"
    d.mkdir(exist_ok=True)
    (d / "module.json").write_text(json.dumps(m, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def write_index():
    index = []
    for d in sorted(ROOT.glob("module-*"), key=lambda p: int(p.name.split("-")[1])):
        m = json.loads((d / "module.json").read_text(encoding="utf-8"))
        counts = {lvl: sum(e["level"] == lvl for e in m["exercises"]) for lvl in ("high_school", "university")}
        index.append({"id": m["id"], "title": m["title"], "summary": m["summary"],
                      "levels": [lvl for lvl in ("high_school", "university") if counts[lvl]], "exercises": counts})
    (ROOT / "index.json").write_text(json.dumps(index, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    builders = {"1": unit1, "2": unit2}
    for arg in sys.argv[1:]:
        write(builders[arg]())
        print("unit", arg, "ok")
    write_index()
