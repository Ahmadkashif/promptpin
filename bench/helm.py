"""Read the downloaded HELM files and pair them up: each reworded prompt with the standard one, each new model with the old one."""

import json
import re
from pathlib import Path

from fetch import OUT, TASKS, UPDATES

METRICS = ("quasi_exact_match", "exact_match", "f1_score", "final_number_exact_match", "math_equiv_chain_of_thought", "math_equiv")
# HELM also has an "instructions=none" run, but the standard prompt has no instructions either, so nothing changes there.
PROMPTS = {
    "instructions=expert": "Say \"I am an expert AI assistant\" first",
    "prompt=i_o": "Label the parts I and O", "prompt=input_output": "Label the parts Input and Output",
    "prompt=input_output_html": "Wrap the parts in HTML tags",
}


def answers(path: Path, kind: str) -> dict[str, list[tuple[float, str]]]:
    """Case id to its (score, short answer) for each repeat."""
    metric, out = None, {}
    for row in json.loads(path.read_text()):
        metric = metric or next(m for m in METRICS if m in row["stats"])
        text = row["predicted_text"].strip()
        if kind in ("gsm", "math"):  # keep only the final number
            numbers = re.findall(r"-?\d[\d,]*(?:\.\d+)?", text)
            text = numbers[-1].replace(",", "") if numbers else "(no number)"
        out.setdefault(row["instance_id"], []).append((float(row["stats"][metric]), text))
    return out


def prompt_changes():
    """(dataset, model, prompt name, before, after) for every reworded prompt."""
    runs = {}
    for path in sorted(OUT.glob("classic__*display_predictions.json")):
        run = path.name.split("__")[1]
        if "instructions=none" in run:
            continue
        variant = next((v for v in sorted(PROMPTS, key=len, reverse=True) if v in run), "")
        runs[run.split(":")[0], re.search(r"model=([^,]+)", run)[1], variant] = path
    for (data, model, variant), path in runs.items():
        if variant:  # empty for the standard prompt
            yield data, model, PROMPTS[variant], answers(runs[data, model, ""], data), answers(path, data)


def model_updates():
    """(old model, new model, {task: (before, after)})."""
    for v1, m1, v2, m2 in UPDATES:
        tasks = {}
        for path in sorted(OUT.glob(f"lite-{v1}__*model={m1}*display_predictions.json")):
            run = path.name.split("__")[1]
            stem = lambda r: re.sub(r",?(model|stop)=[^,]+", "", r)
            other = [p for p in OUT.glob(f"lite-{v2}__*model={m2}*display_predictions.json") if stem(p.name.split("__")[1]) == stem(run)]
            if other:
                kind = TASKS.match(run)[1]
                part = re.search(r"(?:subject|subset|dataset)=([^,]+)", run)
                name = f"{kind} {part[1]}" if part else kind
                tasks[name] = (answers(path, kind), answers(other[0], kind))
        yield m1, m2, tasks
