"""Pack the demo: scores, one-word or one-number answers, and maths questions. No long model answers are copied."""

import gzip
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helm import OUT, model_updates, prompt_changes

MODEL = "anthropic_stanford-online-all-v4-s3"
TASK = {"imdb": "sorting film reviews", "civil_comments": "spotting toxic comments"}
ABOUT = {"openai_gpt-4-1106-preview": "On the maths questions (gsm), recording stops at the first blank line, and the new model often puts one before its final answer. 251 of the 272 broken maths answers were cut off that way"}
short = lambda t: t if len(t) <= 24 else t[:24] + "..."
nice = lambda m: m.split("_", 1)[1]


def rows(answers, group=""):
    return [[i, group, [s for s, _ in v], [short(t) for _, t in v]] for i, v in sorted(answers.items())]


changes = []
for old, new, tasks in model_updates():
    before, after = ([row for name, pair in tasks.items() for row in rows(pair[side], name.replace("_", " "))] for side in (0, 1))
    changes.append({"name": f"{nice(old)} to {nice(new)}", "about": ABOUT.get(new, ""), "before": before, "after": after})
changes.sort(key=lambda c: "1106-preview" not in c["name"].split(" to ")[1])
for data, model, prompt, before, after in prompt_changes():
    if model == MODEL and data in TASK:
        changes.append({"name": f"{prompt}, {TASK[data]}", "about": "", "before": rows(before), "after": rows(after)})
file = next(OUT.glob("lite-*gsm*instances.json"))
questions = {i["id"]: i["input"]["text"].strip() for i in json.loads(file.read_text())}
used = {r[0] for c in changes for r in c["before"] if r[1] == "gsm"}
packed = json.dumps({"changes": changes, "questions": {k: v for k, v in questions.items() if k in used}}, separators=(",", ":"), ensure_ascii=False)
target = Path(__file__).resolve().parent.parent / "src/promptpin/demo_data.json.gz"
target.write_bytes(gzip.compress(packed.encode(), 9, mtime=0))
print(len(changes), "changes;", {c["name"]: len(c["before"]) for c in changes}, target.stat().st_size // 1000, "KB")
