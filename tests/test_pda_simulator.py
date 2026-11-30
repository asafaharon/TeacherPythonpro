import pytest

from services.npda_tree_engine import run_npda_with_tree
from services.pda_simulator import run_pda


def _pda(transitions, accept=("q1",), states=("q0", "q1")):
    return {
        "type": "PDA", "states": list(states), "start_state": "q0",
        "accept_states": list(accept), "initial_stack_symbol": "Z",
        "transitions": transitions,
    }


# ================= pda_simulator.run_pda =================

@pytest.mark.parametrize("word, ok", [("", True), ("ab", True), ("aabb", True), ("aab", False), ("abb", False), ("ba", False)])
def test_run_pda_anbn(anbn_pda, word, ok):
    accepted, trace = run_pda(anbn_pda, word)
    assert accepted is ok
    assert trace[0] == {"step": 0, "state": "q0", "consumed": "", "remaining_input": word, "stack": ["Z"]}


def test_accepting_trace_uses_epsilon_and_ends_in_accept(anbn_pda):
    accepted, trace = run_pda(anbn_pda, "ab")
    assert accepted
    assert [s["consumed"] for s in trace] == ["", "a", "ε", "b", "ε"]
    assert trace[-1]["state"] == "q2" and trace[-1]["remaining_input"] == ""
    assert [s["step"] for s in trace] == list(range(len(trace)))


def test_non_pda_type_returns_false():
    assert run_pda({"type": "none"}, "a") == (False, [])


def test_push_order_first_element_becomes_top():
    """
    Documents ACTUAL behaviour: push ["A", "B"] leaves A on top.
    The prompt/comments in pda_service say "bottom to top", which is the opposite.
    """
    pda = _pda([{"from": "q0", "to": "q1", "read": "", "pop": "Z", "push": ["A", "B"]}])
    accepted, trace = run_pda(pda, "")
    assert accepted
    assert trace[-1]["stack"] == ["B", "A"]  # list is bottom..top, so top == "A"


def test_push_as_string_is_split_into_chars():
    pda = _pda([{"from": "q0", "to": "q1", "read": "", "pop": "", "push": "AB"}])
    _, trace = run_pda(pda, "")
    assert trace[-1]["stack"] == ["Z", "B", "A"]


def test_pop_mismatch_blocks_transition():
    pda = _pda([{"from": "q0", "to": "q1", "read": "", "pop": "X", "push": []}])
    assert run_pda(pda, "")[0] is False


def test_transition_without_from_is_skipped():
    pda = _pda([{"to": "q1", "read": "", "pop": "", "push": []}])
    assert run_pda(pda, "")[0] is False


def test_requires_whole_input_consumed():
    pda = _pda([{"from": "q0", "to": "q1", "read": "a", "pop": "", "push": []}])
    assert run_pda(pda, "a")[0] is True
    assert run_pda(pda, "aa")[0] is False


def _growing_epsilon_loop():
    # q0 --ε, push A--> q0 forever; no accepting state reachable
    return _pda([{"from": "q0", "to": "q0", "read": "", "pop": "", "push": ["A"]}], accept=())


@pytest.mark.parametrize("kwargs", [{"max_steps": 30}, {"max_configs": 30}])
def test_limits_stop_infinite_epsilon_growth(kwargs):
    accepted, trace = run_pda(_growing_epsilon_loop(), "", **kwargs)
    assert accepted is False
    assert len(trace) <= 31  # last explored path is bounded by the limit


# ================= npda_tree_engine.run_npda_with_tree =================

@pytest.mark.parametrize("word, ok", [("", True), ("aabb", True), ("aab", False), ("ba", False)])
def test_tree_anbn(anbn_pda, word, ok):
    res = run_npda_with_tree(anbn_pda, word)
    assert res["accepted"] is ok
    assert res["stats"]["nodes"] == len(res["tree"])


def test_tree_accepting_path_runs_root_to_accept(anbn_pda):
    res = run_npda_with_tree(anbn_pda, "ab")
    path, tree = res["accepting_path"], res["tree"]
    assert tree[path[0]]["parent"] is None and tree[path[0]]["consumed"] == "START"
    assert path[-1] == res["accepting_node_id"] and tree[path[-1]]["is_accepting"]
    for parent, child in zip(path, path[1:]):
        assert tree[child]["parent"] == parent and child in tree[parent]["children"]


def test_tree_marks_dead_branches(anbn_pda):
    res = run_npda_with_tree(anbn_pda, "ba")
    assert not res["accepted"] and res["accepting_path"] == []
    assert any(n["is_dead"] for n in res["tree"].values())


def test_tree_non_pda():
    assert run_npda_with_tree({"type": "none"}, "a") == {"accepted": False, "error": "Not a PDA", "tree": {}}


def test_tree_limits():
    res = run_npda_with_tree(_growing_epsilon_loop(), "", max_steps=20, max_nodes=1000)
    assert res["accepted"] is False and res["stats"]["steps"] <= 20
    res = run_npda_with_tree(_growing_epsilon_loop(), "", max_steps=1000, max_nodes=15)
    assert res["stats"]["nodes"] <= 16


def test_tree_keeps_duplicate_configurations():
    """
    Documents ACTUAL behaviour: the visited check happens after a node is added,
    so two transitions reaching the same configuration both appear in the tree.
    Only the first is expanded (and marked dead); the duplicate is left as an
    unexpanded leaf that is neither dead nor accepting.
    """
    t = {"from": "q0", "to": "q1", "read": "", "pop": "", "push": []}
    pda = _pda([dict(t), dict(t)], accept=())
    res = run_npda_with_tree(pda, "a")
    q1_nodes = [n for n in res["tree"].values() if n["state"] == "q1"]
    assert len(q1_nodes) == 2
    assert sorted(n["is_dead"] for n in q1_nodes) == [False, True]


def test_tree_requires_normalized_pda():
    pda = _pda([{"from": "q0", "to": "q1", "read": ""}])  # no "pop" key
    with pytest.raises(KeyError):
        run_npda_with_tree(pda, "")


# ================= pda_simulator.run_pda_first_choice =================

from services.pda_simulator import run_pda_first_choice  # noqa: E402


@pytest.fixture
def even_palindrome_pda():
    """{ w w^R } over {a, b}. The ε 'guess the middle' move is listed LAST."""
    return _pda([
        {"from": "q0", "to": "q0", "read": "a", "pop": "", "push": ["A"], "_index": 0},
        {"from": "q0", "to": "q0", "read": "b", "pop": "", "push": ["B"], "_index": 1},
        {"from": "q0", "to": "q1", "read": "", "pop": "", "push": [], "_index": 2},
        {"from": "q1", "to": "q1", "read": "a", "pop": "A", "push": [], "_index": 3},
        {"from": "q1", "to": "q1", "read": "b", "pop": "B", "push": [], "_index": 4},
        {"from": "q1", "to": "q2", "read": "", "pop": "Z", "push": ["Z"], "_index": 5},
    ], accept=("q2",), states=("q0", "q1", "q2"))


def test_first_choice_gets_stuck_where_tree_accepts(even_palindrome_pda):
    single = run_pda_first_choice(even_palindrome_pda, "abba")
    tree = run_npda_with_tree(even_palindrome_pda, "abba")
    assert tree["accepted"] is True
    assert single["accepted"] is False and single["stop_reason"] == "no_transition"
    # it never guessed the middle: read all four symbols in q0, then moved to q1 too late
    stop = single["stopped_at"]
    assert stop["state"] == "q1" and stop["remaining_input"] == ""
    assert stop["stack"] == ["Z", "A", "B", "B", "A"]
    assert [s["transition_index"] for s in single["trace"]] == [None, 0, 1, 1, 0, 2]


def test_first_choice_accepts_when_first_choice_is_right(anbn_pda):
    single = run_pda_first_choice(anbn_pda, "aabb")
    assert single["accepted"] is True and single["stop_reason"] == "accepted"
    assert single["stopped_at"]["state"] == "q2"


def test_first_choice_trace_matches_tree_configurations(even_palindrome_pda):
    """Every step of the single path is a node of the tree (the UI highlights it there)."""
    single = run_pda_first_choice(even_palindrome_pda, "abba")
    tree = run_npda_with_tree(even_palindrome_pda, "abba")["tree"]
    configs = {(n["state"], n["position"], tuple(n["stack"])) for n in tree.values()}
    for step in single["trace"]:
        pos = 4 - len(step["remaining_input"])
        assert (step["state"], pos, tuple(step["stack"])) in configs


def test_first_choice_detects_loop():
    pda = _pda([{"from": "q0", "to": "q0", "read": "", "pop": "", "push": []}], accept=())
    assert run_pda_first_choice(pda, "a")["stop_reason"] == "loop"


def test_first_choice_max_steps():
    res = run_pda_first_choice(_growing_epsilon_loop(), "", max_steps=20)
    assert res["stop_reason"] == "max_steps" and len(res["trace"]) == 21


def test_first_choice_skips_transitions_whose_pop_does_not_match():
    pda = _pda([
        {"from": "q0", "to": "q0", "read": "a", "pop": "X", "push": []},
        {"from": "q0", "to": "q1", "read": "a", "pop": "Z", "push": ["Z"]},
    ])
    res = run_pda_first_choice(pda, "a")
    assert res["accepted"] and res["trace"][1]["transition_index"] == 1


def test_first_choice_non_pda():
    assert run_pda_first_choice({"type": "none"}, "a")["stop_reason"] == "not_a_pda"
