"""promptpin: did a prompt or model change make your answers better or worse?"""

import argparse
import json
import sys
from pathlib import Path

from .compare import BadInput, Case, Report, compare, load
from .stats import cases_needed, missed_by_small_test, reach

HEAD = {"better": "Better", "worse": "Worse", "no big drop": "No big drop", "cannot tell": "Cannot tell"}
PAGE = Path(__file__).with_name("page.html")


def points(x: float) -> str:
    """0.123 becomes +12.3."""
    return f"{round(100 * x, 1) + 0.0:+.1f}"


def sentence(r: Report) -> str:
    c, limit = r.change, f"{100 * r.limit:g}"
    span = f"between {points(c.low)} and {points(c.high)} points"
    near, far = sorted((abs(100 * c.low), abs(100 * c.high)))
    if r.verdict == "better":
        return f"The score went up. The real gain is likely {near:.1f} to {far:.1f} points."
    if r.verdict == "worse":
        return f"The score went down. The real drop is likely {near:.1f} to {far:.1f} points." + (f" That is within your limit of {limit}." if r.passes else "")
    if r.verdict == "no big drop":
        return f"No clear change, and a drop of more than {limit} points is unlikely. The real change is likely {span}."
    return f"This test is too small to say. The real change could be anywhere {span}. To rule out a drop of {limit} points you need about {r.needed:,} cases."


def show(r: Report, limit: int = 10) -> str:
    c = r.change
    out = [f"{HEAD[r.verdict].upper()}. {sentence(r)}", "",
           f"  score    {100 * r.before:.1f} before, {100 * r.after:.1f} after ({points(c.mean)}), over {c.n:,} cases",
           f"  broke    {len(r.broke):,} cases",
           f"  fixed    {len(r.fixed):,} cases",
           f"  reworded {r.reworded:,} cases have a new answer with the same score",
           f"  this test would notice a drop of {100 * c.catches:.1f} points or more, 4 times in 5"]
    if r.padded:
        out.insert(5, f"           {r.padded:,} of them still contain the old answer with text added, so check the format first")
    if r.only_before or r.only_after:
        out.append(f"  left out {len(r.only_before):,} cases that are only in the first file and {len(r.only_after):,} only in the second")
    if r.uneven:
        out.append("  note     some cases were run a different number of times in the two files")
    if r.groups:
        out += ["", "By group, worst first (intervals widened because there are several groups):"]
        out += [f"  {points(g.mean):>6}  [{points(g.low)}, {points(g.high)}]  {name or '(no group)'}, {g.n:,} cases" for name, g in r.groups]
    for title, rows in (("Broke", r.broke), ("Fixed", r.fixed)):
        if rows:
            out += ["", f"{title}:"] + ["  " + line(b, a) for b, a in rows[:limit]]
            if len(rows) > limit:
                out.append(f"  and {len(rows) - limit:,} more")
    return "\n".join(out)


def line(b: Case, a: Case) -> str:
    text = f"{b.id}: {100 * b.score:.0f} to {100 * a.score:.0f}"
    if b.answers and a.answers:
        text += f"  {' '.join(b.answers[0].split())[:40]!r} became {' '.join(a.answers[0].split())[:40]!r}"
    return text


def as_dict(r: Report, name: str = "", about: str = "", keep: int = 60) -> dict:
    row = lambda p: {"id": p[0].id, "group": p[1].group, "question": p[1].question, "before": round(p[0].score, 4), "after": round(p[1].score, 4),
                     "was": p[0].answers[:3], "now": p[1].answers[:3]}
    c = r.change
    moves = [a.score - b.score for b, a in r.broke + r.fixed]
    moves += [0.0] * (c.n - len(moves))
    return {
        "name": name, "about": about, "verdict": r.verdict, "passes": r.passes, "sentence": sentence(r), "limit": r.limit, "cases": c.n,
        "score_before": r.before, "score_after": r.after, "change": c.mean, "low": c.low, "high": c.high, "catches": c.catches,
        "broke": len(r.broke), "fixed": len(r.fixed), "reworded": r.reworded, "padded": r.padded,
        "only_before": len(r.only_before), "only_after": len(r.only_after),
        "small_tests": [{"cases": n, "looks_fine": missed_by_small_test(moves, n)} for n in (20, 50, 100, 200) if n < c.n] if r.verdict == "worse" else [],
        "groups": [{"name": g, "cases": x.n, "change": x.mean, "low": x.low, "high": x.high} for g, x in r.groups],
        "broke_cases": [row(p) for p in r.broke[:keep]], "fixed_cases": [row(p) for p in r.fixed[:keep]],
    }


def write_page(path: Path, reports: list[dict], source: str = "") -> None:
    data = json.dumps({"reports": reports, "source": source}, ensure_ascii=False).replace("<", "\\u003c")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(PAGE.read_text(encoding="utf-8").replace("/*DATA*/null", data), encoding="utf-8")


def percent(text: str) -> float:
    value = float(text)
    if not 0 < value <= 100:
        raise argparse.ArgumentTypeError("must be above 0 and at most 100")
    return value / 100


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="promptpin", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    c = sub.add_parser("compare", help="compare answers recorded before and after a change")
    c.add_argument("before", type=Path)
    c.add_argument("after", type=Path)
    c.add_argument("--max-drop", type=percent, default=0.02, metavar="POINTS", help="the biggest drop you could live with, out of 100 (default 2)")
    c.add_argument("--html", type=Path)
    c.add_argument("--json", type=Path)
    c.add_argument("--gate", action="store_true", help="exit with 1 unless a drop bigger than --max-drop is ruled out")
    p = sub.add_parser("plan", help="how many cases does a test need?")
    p.add_argument("--drop", type=percent, default=0.02, metavar="POINTS", help="the drop you want to notice (default 2)")
    p.add_argument("--moves", type=percent, default=0.10, metavar="PERCENT", help="share of cases whose score flips either way (default 10)")
    d = sub.add_parser("demo", help="real prompt changes and model updates, offline")
    d.add_argument("--out", type=Path, default=Path("demo/index.html"))
    args = parser.parse_args(argv)

    if args.command == "plan":
        spread = args.moves**0.5
        print(f"To notice a drop of {100 * args.drop:g} points 4 times in 5, when {100 * args.moves:g}% of cases flip, you need about {cases_needed(args.drop, spread):,} cases.")
        for n in (20, 50, 200, 1000):
            print(f"  {n:>5,} cases notice a drop of {min(100, 100 * reach(n, spread)):.1f} points")
        return 0
    if args.command == "demo":
        from .demo import run
        return run(args.out)
    try:
        report = compare(load(args.before), load(args.after), args.max_drop)
    except BadInput as e:
        print(f"promptpin: {e}", file=sys.stderr)
        return 2
    print(show(report))
    result = as_dict(report, f"{args.before.name} to {args.after.name}")
    if args.json:
        args.json.write_text(json.dumps(result, indent=1, ensure_ascii=False), encoding="utf-8")
    if args.html:
        write_page(args.html, [result])
    return 1 if args.gate and not report.passes else 0
