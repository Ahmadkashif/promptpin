"""How often would a small test get it wrong? Real prompt changes, with the full 1,000 cases taken as the truth.

Each comparison is one model on one dataset, standard prompt against reworded prompt. Small tests are drawn at random
from the 1,000 cases. Three ways of judging them are compared:
  average   the change looks fine unless the average went down
  separate  a normal 95% interval that treats the two sets of answers as unrelated
  promptpin the paired interval in this package
"""

import json
import random
import sys
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helm import prompt_changes

from promptpin.stats import paired, z

LIMIT, SIZES, DRAWS = 0.02, (20, 50, 100, 200, 500), 100
RESULTS = Path(__file__).resolve().parent / "results"


def separate(a, b):
    n = len(a)
    ma, mb = sum(a) / n, sum(b) / n
    var = (sum((x - ma) ** 2 for x in a) + sum((x - mb) ** 2 for x in b)) / (n - 1) / n
    half = z(0.95) * var**0.5
    return mb - ma - half, mb - ma + half


def call(low, high):
    return "worse" if high < 0 else "fine" if low > -LIMIT else "unsure"


def work(job):
    name, a, b = job
    rng = random.Random("|".join(name))
    full = sum(b) / len(b) - sum(a) / len(a)
    whole = paired([y - x for x, y in zip(a, b)])
    kind = "drop" if full <= -LIMIT and whole.high < 0 else "other"
    tally = defaultdict(int)
    for n in SIZES:
        for _ in range(DRAWS):
            pick = [rng.randrange(len(a)) for _ in range(n)]
            for case in (kind, "same"):
                xs, ys = [a[i] for i in pick], [b[i] for i in pick]
                if case == "same":  # swap before and after by coin flip: same disagreements, no real change
                    flips = [rng.random() < 0.5 for _ in pick]
                    xs, ys = [y if f else x for x, y, f in zip(xs, ys, flips)], [x if f else y for x, y, f in zip(xs, ys, flips)]
                c = paired([y - x for x, y in zip(xs, ys)])
                calls = {"average": "worse" if c.mean < -1e-9 else "fine", "separate": call(*separate(xs, ys)), "promptpin": call(c.low, c.high)}
                for method, said in calls.items():
                    tally[f"{case}|{n}|{method}|{said}"] += 1
                if case != "same":
                    tally[f"cover|{n}|{c.low <= full <= c.high}"] += 1
                    if n >= 100 and full < 0 and 0.85 < -full / c.catches < 1.15:
                        tally[f"reach|{calls['promptpin'] == 'worse'}"] += 1
    return {"name": name, "change": full, "low": whole.low, "high": whole.high, "kind": kind, "tally": dict(tally)}


if __name__ == "__main__":
    first = lambda runs: [runs[i][0][0] for i in sorted(runs)]  # first repeat only, as in an ordinary test
    jobs = []
    for data, model, prompt, before, after in prompt_changes():
        shared = before.keys() & after.keys()
        jobs.append(((data, model, prompt), first({i: before[i] for i in shared}), first({i: after[i] for i in shared})))
    with ProcessPoolExecutor(4) as pool:
        rows = list(pool.map(work, jobs))
    total = defaultdict(int)
    for r in rows:
        for k, v in r.pop("tally").items():
            total[k] += v
    share = lambda case, n, m, said: round(total[f"{case}|{n}|{m}|{said}"] / max(1, sum(total[f"{case}|{n}|{m}|{s}"] for s in ("worse", "fine", "unsure"))), 3)
    out = {
        "comparisons": len(rows), "cases_each": sorted({len(j[1]) for j in jobs}), "real_drops": sum(r["kind"] == "drop" for r in rows),
        "by_size": {n: {m: {"drop_caught": share("drop", n, m, "worse"), "drop_called_fine": share("drop", n, m, "fine"), "false_alarm": share("same", n, m, "worse"),
                            "same_called_fine": share("same", n, m, "fine")} for m in ("average", "separate", "promptpin")} for n in SIZES},
        "interval_holds_the_truth": {n: round(total[f"cover|{n}|True"] / (total[f"cover|{n}|True"] + total[f"cover|{n}|False"]), 3) for n in SIZES},
        "drops_of_the_stated_size_caught": round(total["reach|True"] / max(1, total["reach|True"] + total["reach|False"]), 3), "that_check_used": total["reach|True"] + total["reach|False"],
    }
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / "small-tests.json").write_text(json.dumps(out | {"rows": rows}, indent=1))
    print(json.dumps(out, indent=1))
