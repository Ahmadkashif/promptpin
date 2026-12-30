"""Read two answer files, match them by case id, and work out what moved."""

import json
import math
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path

from .stats import Change, cases_needed, paired


class BadInput(Exception):
    pass


@dataclass
class Case:
    id: str
    scores: list[float] = field(default_factory=list)
    answers: list[str] = field(default_factory=list)
    group: str = ""
    question: str = ""

    @property
    def score(self) -> float:
        return sum(self.scores) / len(self.scores)


def load(path: Path) -> dict[str, Case]:
    """One JSON object per line: id and score, and optionally answer, group and question. Repeats of an id are averaged."""
    try:
        text = Path(path).read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as e:
        raise BadInput(f"cannot read {path}: {e}") from None
    cases: dict[str, Case] = {}
    for number, line in enumerate(text.split("\n"), 1):
        if not line.strip():
            continue
        where = f"{Path(path).name}, line {number}"
        try:
            row = json.loads(line)
        except (json.JSONDecodeError, RecursionError):
            raise BadInput(f"{where}: not valid JSON") from None
        if not isinstance(row, dict) or isinstance(row.get("id"), (dict, list, type(None))):
            raise BadInput(f"{where}: needs an id")
        score = row.get("score")
        if not isinstance(score, (int, float)) or not math.isfinite(score) or not 0 <= score <= 1:
            raise BadInput(f"{where}: score must be true, false or a number from 0 to 1, got {json.dumps(score)[:40]}")
        case = cases.setdefault(str(row["id"]), Case(str(row["id"])))
        case.scores.append(float(score))
        if "answer" in row:
            case.answers.append(str(row["answer"]))
        case.group = str(row.get("group") or case.group)
        case.question = str(row.get("question") or case.question)
    if not cases:
        raise BadInput(f"{Path(path).name}: no cases in it")
    return cases


@dataclass
class Report:
    change: Change
    limit: float
    before: float
    after: float
    broke: list[tuple[Case, Case]]      # biggest loss first, then from the group that lost most
    fixed: list[tuple[Case, Case]]
    padded: int                         # broken cases whose new answer still holds the old one, plus extra text
    reworded: int                       # same score, different answer text
    groups: list[tuple[str, Change]]    # worst first, intervals widened for the number of groups
    only_before: list[str]
    only_after: list[str]
    uneven: bool                        # the two files repeat cases a different number of times

    @property
    def verdict(self) -> str:
        return self.change.verdict(self.limit)

    @property
    def passes(self) -> bool:
        return self.change.passes(self.limit)

    @property
    def needed(self) -> int:
        """Roughly how many cases it takes to rule out a drop of the limit, if nothing really changed."""
        return cases_needed(self.limit, self.change.spread, self.change.level)


def still_there(before: Case, after: Case) -> bool:
    """True when the old answer is still in the new one with something added: often a format problem, not a wrong answer."""
    squash = lambda t: " ".join(t.lower().split())
    old, new = ([squash(t) for t in c.answers] for c in (before, after))
    return bool(old and new) and any(o and o != n and re.search(rf"(?<!\w){re.escape(o)}(?!\w)", n) for o, n in zip(old, new))


def compare(before: dict[str, Case], after: dict[str, Case], limit: float = 0.02, level: float = 0.95) -> Report:
    shared = [i for i in before if i in after]
    if not shared:
        raise BadInput("the two files share no case ids, so there is nothing to compare")
    pairs = [(before[i], after[i]) for i in shared]
    moved = lambda p: p[1].score - p[0].score
    by_group = defaultdict(list)
    for p in pairs:
        by_group[p[1].group or p[0].group].append(moved(p))
    groups = []
    if len(by_group) > 1:
        wide = 1 - (1 - level) / len(by_group)
        groups = sorted(((g, paired(d, wide)) for g, d in by_group.items()), key=lambda x: (x[1].mean, x[0]))
    eps = 1e-9
    group = lambda p: p[1].group or p[0].group
    lost, won = (Counter(group(p) for p in pairs if sign * moved(p) > eps) for sign in (-1, 1))
    return Report(
        change=paired([moved(p) for p in pairs], level), limit=limit,
        before=sum(b.score for b, _ in pairs) / len(pairs), after=sum(a.score for _, a in pairs) / len(pairs),
        broke=sorted((p for p in pairs if moved(p) < -eps), key=lambda p: (moved(p), -lost[group(p)])),
        fixed=sorted((p for p in pairs if moved(p) > eps), key=lambda p: (-moved(p), -won[group(p)])),
        padded=sum(moved(p) < -eps and still_there(*p) for p in pairs),
        reworded=sum(abs(moved(p)) <= eps and bool(p[0].answers and p[1].answers) and Counter(p[0].answers) != Counter(p[1].answers) for p in pairs),
        groups=groups, only_before=[i for i in before if i not in after], only_after=[i for i in after if i not in before],
        uneven=any(len(a.scores) != len(b.scores) for a, b in pairs),
    )
