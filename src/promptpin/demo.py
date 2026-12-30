"""Real changes, recorded by Stanford's HELM project: reworded prompts and model updates."""

import gzip
import json
from pathlib import Path

from .cli import HEAD, as_dict, points, write_page
from .compare import Case, compare

DATA = Path(__file__).with_name("demo_data.json.gz")
SOURCE = ("Scores and short answers come from the public results of Stanford's HELM project (HELM Classic v0.3.0 and HELM Lite v1.0.0 to v1.10.0). "
          "Maths questions are from GSM8K, Copyright (c) 2021 OpenAI, MIT licence.")


def cases(rows, questions) -> dict[str, Case]:
    """Each row is [id, group, scores, answers]."""
    return {f"{g} {i}".strip(): Case(f"{g} {i}".strip(), s, a, g, questions.get(i, "") if g == "gsm" else "") for i, g, s, a in rows}


def run(out: Path) -> int:
    data = json.loads(gzip.decompress(DATA.read_bytes()))
    reports = []
    for c in data["changes"]:
        r = compare(cases(c["before"], data["questions"]), cases(c["after"], data["questions"]))
        reports.append(as_dict(r, c["name"], c["about"], keep=30))
        print(f"{HEAD[r.verdict]:<12} {points(r.change.mean):>6}  broke {len(r.broke):>4}, fixed {len(r.fixed):>4}  {c['name']}")
    write_page(out, reports, SOURCE)
    print(f"\nWrote {out}")
    return 0
