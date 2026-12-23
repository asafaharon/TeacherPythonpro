"""
Ready-made DFAs for the DFA lab (/automaton), written and checked by hand, no AI.
tests/test_lab_presets.py checks each one against an independent Python predicate on every
word up to length 8. A missing transition means the implicit trap state (reject).
"""

DFA_PRESETS = [
    {"id": "ends-with-1", "sample": "1011", "label": "מילים מעל {0,1} שמסתיימות ב-1",
     "automaton": {"type": "DFA", "alphabet": ["0", "1"], "states": ["q0", "q1"], "start_state": "q0",
                   "accept_states": ["q1"],
                   "transitions": {"q0": {"0": "q0", "1": "q1"}, "q1": {"0": "q0", "1": "q1"}}}},
    {"id": "even-zeros", "sample": "1001", "label": "מילים מעל {0,1} עם מספר זוגי של 0",
     "automaton": {"type": "DFA", "alphabet": ["0", "1"], "states": ["even", "odd"], "start_state": "even",
                   "accept_states": ["even"],
                   "transitions": {"even": {"0": "odd", "1": "even"}, "odd": {"0": "even", "1": "odd"}}}},
    {"id": "div-by-3", "sample": "110", "label": "מספרים בינאריים שמתחלקים ב-3 (המילה הריקה נחשבת 0)",
     "automaton": {"type": "DFA", "alphabet": ["0", "1"], "states": ["r0", "r1", "r2"], "start_state": "r0",
                   "accept_states": ["r0"],
                   "transitions": {"r0": {"0": "r0", "1": "r1"}, "r1": {"0": "r2", "1": "r0"},
                                   "r2": {"0": "r1", "1": "r2"}}}},
    {"id": "aaa-then-b", "sample": "aaab", "label": "מילים מעל {a,b} שמתחילות ב-aaa ומסתיימות ב-b",
     "automaton": {"type": "DFA", "alphabet": ["a", "b"], "states": ["s0", "s1", "s2", "s3", "s4"], "start_state": "s0",
                   "accept_states": ["s4"],
                   "transitions": {"s0": {"a": "s1"}, "s1": {"a": "s2"}, "s2": {"a": "s3"},
                                   "s3": {"a": "s3", "b": "s4"}, "s4": {"a": "s3", "b": "s4"}}}},
]
