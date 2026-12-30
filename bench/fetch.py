"""Download recorded answers from HELM's public bucket into data/helm/ (small prediction files only)."""

import json
import re
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "data" / "helm"
API = "https://storage.googleapis.com/storage/v1/b/crfm-helm-public/o"
CLASSIC, LITE = "classic/benchmark_output/runs/v0.3.0/", "lite/benchmark_output/runs/"
# (version folder, model) before and after an update by the same provider
UPDATES = [
    ("v1.4.0", "openai_gpt-4o-2024-05-13", "v1.10.0", "openai_gpt-4o-2024-08-06"),
    ("v1.0.0", "openai_gpt-4-0613", "v1.0.0", "openai_gpt-4-1106-preview"),
    ("v1.0.0", "openai_gpt-4-1106-preview", "v1.4.0", "openai_gpt-4-turbo-2024-04-09"),
    ("v1.5.0", "anthropic_claude-3-5-sonnet-20240620", "v1.10.0", "anthropic_claude-3-5-sonnet-20241022"),
    ("v1.0.0", "anthropic_claude-2.0", "v1.0.0", "anthropic_claude-2.1"),
    ("v1.3.0", "google_gemini-1.0-pro-001", "v1.5.0", "google_gemini-1.0-pro-002"),
    ("v1.5.0", "google_gemini-1.5-pro-001", "v1.10.0", "google_gemini-1.5-pro-002"),
    ("v1.5.0", "google_gemini-1.5-flash-001", "v1.10.0", "google_gemini-1.5-flash-002"),
    ("v1.3.0", "mistralai_mistral-large-2402", "v1.6.0", "mistralai_mistral-large-2407"),
]
TASKS = re.compile(r"^(gsm|med_qa|commonsense|legalbench|mmlu|math)[:,]")


def folders(prefix):
    out, token = [], None
    while True:
        q = {"prefix": prefix, "delimiter": "/", "maxResults": 1000, "fields": "prefixes,nextPageToken"} | ({"pageToken": token} if token else {})
        with urllib.request.urlopen(f"{API}?{urllib.parse.urlencode(q)}", timeout=60) as r:
            d = json.load(r)
        out += d.get("prefixes", [])
        token = d.get("nextPageToken")
        if not token:
            return out


def fetch(job):
    run, name = job
    target = OUT / name.replace("/", "__")
    if not target.exists():
        url = "https://storage.googleapis.com/crfm-helm-public/" + urllib.parse.quote(run + name.rsplit("/", 1)[1])
        with urllib.request.urlopen(url, timeout=60) as r:
            part = target.with_suffix(".part")
            part.write_bytes(r.read())
        part.rename(target)
        time.sleep(0.2)
    return target.stat().st_size


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    jobs = [(f, f"classic/{f.rstrip('/').rsplit('/', 1)[1]}/display_predictions.json") for f in folders(CLASSIC) if "groups=ablation_prompts" in f and "summarization" not in f]  # summaries have no score per case here
    wanted = {(v, m) for a in UPDATES for v, m in (a[:2], a[2:])}
    for version in sorted({v for v, _ in wanted}):
        for f in folders(f"{LITE}{version}/"):
            run = f.rstrip("/").rsplit("/", 1)[1]
            model = re.search(r"model=([^,]+)", run)
            if model and (version, model[1]) in wanted and TASKS.match(run):
                files = ["display_predictions.json"] + (["instances.json"] if run.startswith("gsm") and "gpt-4o-2024-05" in run else [])
                jobs += [(f, f"lite-{version}/{run}/{name}") for name in files]
    print(len(jobs), "files")
    with ThreadPoolExecutor(4) as pool:
        print(sum(pool.map(fetch, jobs)) // 1_000_000, "MB")
