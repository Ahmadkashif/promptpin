# promptpin

Changing the instructions you give an AI can fix one answer and spoil ten others, and the average score hides it. promptpin compares the answers recorded before and after a change, case by case, and tells you what broke, what got fixed, and whether your test was big enough to know.

![One model update broke 689 answers and fixed 289](demo/screenshot.png)

## Quick start

```sh
uv run promptpin demo                                  # offline, writes demo/index.html
uv run promptpin compare before.jsonl after.jsonl      # your own answers
uv run promptpin plan --drop 2                         # how many cases do I need?
```

Each file has one case per line. Only `id` and `score` are needed. A score is true, false, or a number from 0 to 1.

```json
{"id": "refund-17", "score": 1, "answer": "Yes, within 30 days", "group": "refunds"}
```

Add `--html report.html` for the page. Add `--gate --max-drop 2` to fail a build unless a drop of more than 2 points is ruled out.

## How it works

1. **Match the cases.** Each case is compared with itself, before and after. Repeats of a case are averaged, so running the same question ten times does not count as ten questions.
2. **Put a range on the change.** The range comes from the cases that moved, using the adjusted interval of Bonett and Price (2012). It stays careful on small tests.
3. **Give one of four answers.** Better, worse, no big drop, or cannot tell. "Cannot tell" comes with the number of cases you would need.
4. **Show where.** Groups are listed worst first. Broken answers that still contain the old answer are flagged, because that is often a format problem.

No language model is used, and none is called. You bring the scores.

## What the demo shows

Everything in it is real: answers recorded by Stanford's HELM project for nine model updates and eight prompt rewordings.

- **GPT-4, June to November 2023.** 689 answers broke and 289 were fixed, over 5,551 cases. On grade school maths, 272 broke. In 251 of those the recorded answer was cut off: HELM stops at the first blank line, and the newer model often put one before its final answer. The model did not need to be worse at maths to break the app around it.
- **HTML tags around the prompt.** A film review test fell from almost all right to almost all wrong. The answers were still there, with `</output>` stuck on the end.
- **"I am an expert AI assistant."** Adding this to the prompt made no big difference on either test.

These scores are HELM's own, under HELM's settings. They are not a ranking of the models.

## Results

**The test.** 132 real prompt rewordings: 11 models, three datasets, four rewordings, 1,000 cases each. The result on all 1,000 cases is taken as the truth. Small tests are then drawn from them at random, and three ways of reading them are compared:

- **Average:** looks fine unless the average fell.
- **Unpaired:** a normal 95% interval that treats the two sets of answers as unrelated.
- **promptpin:** compares each case with itself.

67 of the 132 rewordings caused a real drop of 2 points or more. This is how often each method caught it:

| Cases in the test | Average | Unpaired | promptpin |
|---|---|---|---|
| 20 | 87% | 48% | 47% |
| 100 | 97% | 68% | 76% |
| 200 | 99% | 72% | 85% |
| 500 | 100% | 82% | 96% |

The average looks best here, but it cries wolf. When nothing had really changed, this is how often each one still reported a drop:

| Cases in the test | Average | Unpaired | promptpin |
|---|---|---|---|
| 20 | 36% | 1.5% | 0.7% |
| 100 | 43% | 1.6% | 1.3% |
| 200 | 45% | 1.6% | 1.5% |
| 500 | 47% | 1.5% | 1.9% |

- **Real drops called fine.** With 20 cases, the average let 13% of real drops through. promptpin let through none. It said "cannot tell" for the other 53%.
- **Harmless changes cleared.** With 200 cases, promptpin ruled out a 2 point drop for 22% of harmless changes. The unpaired interval managed 4%.
- **On very small tests, pairing does not help.** At 20 cases promptpin is no better than the unpaired interval. No method can do much with 20 cases.
- **The range is honest.** It held the true change in 96% to 99% of small tests, so it is a little wider than it has to be. Drops of the size a report says it would notice were caught 82% of the time, against a promise of 80%.

"Nothing had really changed" was made by swapping before and after at random within each case. That is simulated, using real answers. HELM also lists a "no instructions" rewording, but its prompt is identical to the standard one, so it was left out.

## Limits

- It trusts your scores. If the scorer is wrong or drifts, so is the result.
- Your test cases have to look like real use. A big test of the wrong questions proves little.
- One number for a mix of groups depends on the mix. Read the groups too.
- The format hint only sees old answers that appear word for word in the new one. It cannot see cut-off answers.
- The prompt rewordings are from 2022 models. The model updates are from 2023 and 2024.

## Run the measurements again

```sh
uv run pytest
uv run python bench/fetch.py       # about 330 MB, several minutes
uv run python bench/evaluate.py    # writes bench/results/small-tests.json
uv run python bench/build_demo.py
```

## Data

Recorded answers come from [HELM](https://crfm.stanford.edu/helm/), Stanford. The repo holds scores and short answers, not the models' full text. See [DATA_LICENSES.md](DATA_LICENSES.md). The code is MIT.
