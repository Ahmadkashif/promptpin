import json
import random
import re

import pytest

from promptpin.cli import main, show
from promptpin.compare import BadInput, Case, compare, load
from promptpin.stats import cases_needed, missed_by_small_test, paired, reach


def save(path, rows):
    path.write_text("\n".join(json.dumps(r) for r in rows))
    return path


def side(scores, answers=None):
    return {str(i): Case(str(i), [float(s)], [answers[i]] if answers else []) for i, s in enumerate(scores)}


def test_moves_in_both_directions_are_shown_even_when_the_average_stands_still():
    r = compare(side([1] * 50 + [0] * 50), side([0] * 50 + [1] * 50))
    assert (len(r.broke), len(r.fixed), r.change.mean) == (50, 50, 0)
    assert r.verdict == "cannot tell"


def test_a_clear_drop_and_a_clear_gain():
    assert compare(side([1] * 200), side([0] * 40 + [1] * 160)).verdict == "worse"
    assert compare(side([0] * 40 + [1] * 160), side([1] * 200)).verdict == "better"


def test_a_small_test_with_no_visible_change_is_not_called_safe():
    r = compare(side([1] * 20), side([1] * 20))
    assert r.verdict == "cannot tell" and not r.passes
    assert compare(side([1] * 2000), side([1] * 2000)).verdict == "no big drop"


def test_interval_matches_the_published_formula():
    # Bonett and Price (2012): add one to each kind of disagreement, two to the number of cases
    n, lost, won = 100, 15, 5
    p1, p2, m = (won + 1) / (n + 2), (lost + 1) / (n + 2), n + 2
    half = 1.959964 * ((p1 + p2 - (p1 - p2) ** 2) / m) ** 0.5
    c = paired([-1.0] * lost + [1.0] * won + [0.0] * 80)
    assert c.low == pytest.approx(p1 - p2 - half, abs=1e-6) and c.high == pytest.approx(p1 - p2 + half, abs=1e-6)
    assert c.mean == -0.10


@pytest.mark.parametrize("drop", [0.0, 0.05, 0.15])
def test_interval_holds_the_truth_about_95_times_in_100(drop):
    rng, n, hits = random.Random(4), 150, 0
    for _ in range(1500):
        d = [(-1.0 if u < 0.1 + drop else 1.0 if u < 0.2 + drop else 0.0) for u in (rng.random() for _ in range(n))]
        c = paired(d)
        hits += c.low <= -drop <= c.high
    assert 0.935 <= hits / 1500 <= 0.985


def test_power_promise_is_kept():
    """A drop of the size the report says it would notice is noticed about 4 times in 5."""
    n, moves = 400, 0.2
    drop = reach(n, moves**0.5)
    rng, seen = random.Random(9), 0
    for _ in range(800):
        d = [(-1.0 if u < (moves + drop) / 2 else 1.0 if u < moves else 0.0) for u in (rng.random() for _ in range(n))]
        seen += paired(d).high < 0
    assert 0.74 <= seen / 800 <= 0.87
    assert reach(cases_needed(0.02, 0.3), 0.3) <= 0.02 < reach(cases_needed(0.02, 0.3) - 10, 0.3)


def test_repeats_of_a_case_do_not_count_as_more_cases(tmp_path):
    once = save(tmp_path / "a", [{"id": i, "score": i % 2} for i in range(40)])
    many = save(tmp_path / "b", [{"id": i, "score": i % 2} for i in range(40) for _ in range(10)])
    r = compare(load(once), load(many))
    assert r.change.n == 40 and r.uneven and r.change.mean == 0


def test_groups_are_worst_first_and_wider():
    before = {str(i): Case(str(i), [1.0], group="ab"[i % 2]) for i in range(200)}
    after = {str(i): Case(str(i), [0.0 if i % 2 and i < 60 else 1.0], group="ab"[i % 2]) for i in range(200)}
    r = compare(before, after)
    assert [g for g, _ in r.groups] == ["b", "a"]
    alone = paired([-1.0] * 30 + [0.0] * 70)
    assert r.groups[0][1].low < alone.low and r.groups[0][1].high > alone.high


def test_missing_cases_are_counted_not_hidden():
    before, after = side([1] * 30), side([1] * 40)
    del after["3"]
    r = compare(before, after)
    assert r.change.n == 29 and r.only_before == ["3"] and len(r.only_after) == 10
    assert "left out 1 cases that are only in the first file and 10 only in the second" in show(r)


def test_format_breaks_and_new_wording_are_told_apart():
    before = side([1, 1, 1, 1], ["Yes", "Yes", "10", "same"])
    after = side([0, 0, 0, 1], ["<b>yes</b>", "No", "100", "other words"])
    r = compare(before, after)
    assert (len(r.broke), r.padded, r.reworded) == (3, 1, 1)


@pytest.mark.parametrize("line, says", [
    ("{", "line 2: not valid JSON"), ('{"score": 1}', "needs an id"), ('{"id": "x"}', "score must be"), ('{"id": "x", "score": NaN}', "score must be"),
    ('{"id": "x", "score": 3}', "score must be"), ('{"id": "x", "score": "1"}', "score must be"), ("[1]", "needs an id"),
])
def test_bad_lines_are_named(tmp_path, line, says):
    f = tmp_path / "a.jsonl"
    f.write_text('{"id": 1, "score": true}\n' + line)
    with pytest.raises(BadInput, match=re.escape(says)):
        load(f)


def test_nothing_in_common_or_nothing_at_all(tmp_path):
    with pytest.raises(BadInput, match="share no case ids"):
        compare({"a": Case("a", [1.0])}, {"b": Case("b", [1.0])})
    (tmp_path / "empty").write_text("\n")
    with pytest.raises(BadInput, match="no cases"):
        load(tmp_path / "empty")


def test_gate_stops_a_drop_and_a_test_that_is_too_small(tmp_path, capsys):
    good = save(tmp_path / "good", [{"id": i, "score": 1} for i in range(2000)])
    bad = save(tmp_path / "bad", [{"id": i, "score": int(i > 200)} for i in range(2000)])
    few = save(tmp_path / "few", [{"id": i, "score": 1} for i in range(20)])
    run = lambda *a: main(["compare", *map(str, a), "--gate"])
    assert (run(good, good), run(good, bad), run(few, few)) == (0, 1, 1)
    assert "To rule out a drop of 2 points you need about" in capsys.readouterr().out
    assert main(["compare", str(good), str(tmp_path / "gone")]) == 2


def test_small_tests_miss_real_drops():
    moves = [-1.0] * 60 + [1.0] * 20 + [0.0] * 920
    small, large = missed_by_small_test(moves, 20), missed_by_small_test(moves, 500)
    assert small > 0.4 and large < 0.05


def test_answers_cannot_break_the_page(tmp_path):
    nasty = "</script><script>alert(1)</script>"
    a = save(tmp_path / "a", [{"id": nasty, "score": 1, "answer": nasty, "question": nasty}])
    b = save(tmp_path / "b", [{"id": nasty, "score": 0, "answer": "x", "question": nasty}])
    main(["compare", str(a), str(b), "--html", str(tmp_path / "p.html"), "--json", str(tmp_path / "p.json")])
    page = (tmp_path / "p.html").read_text()
    assert page.count("</script>") == 1 and "innerHTML" not in page
    assert json.loads((tmp_path / "p.json").read_text())["broke"] == 1


def test_plan(capsys):
    assert main(["plan", "--drop", "2", "--moves", "10"]) == 0
    assert "about 1,963 cases" in capsys.readouterr().out


def test_demo_is_offline_and_self_contained(tmp_path, capsys, monkeypatch):
    import socket
    monkeypatch.setattr(socket, "socket", lambda *a, **k: pytest.fail("the demo must not use the network"))
    out = tmp_path / "index.html"
    assert main(["demo", "--out", str(out)]) == 0
    text = out.read_text()
    assert not re.search(r"""(src|href)=["']|@import|fetch\(""", text)
    assert "gpt-4-0613 to gpt-4-1106-preview" in capsys.readouterr().out
