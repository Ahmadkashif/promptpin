# Data sources and licences

All fetched on 2026-12-30 and 2026-12-31.

## HELM recorded answers (Stanford CRFM)

- Source: the public bucket `crfm-helm-public`, HELM Classic v0.3.0 and HELM Lite v1.0.0 to v1.10.0.
- How: anonymous downloads through Google Cloud Storage, only the `display_predictions.json` files and one `instances.json`. HELM's own guide describes this: https://github.com/stanford-crfm/helm/blob/main/docs/downloading_raw_results.md, which says "the HELM GCS bucket allows public unauthenticated access".
- Licence: the HELM code is Apache 2.0. **We found no licence stated for the recorded results themselves.** So the models' written answers are not copied here.
- In this repo: `src/promptpin/demo_data.json.gz` holds case ids, scores, and answers cut to at most 24 characters (a letter, a label or a number in nearly all cases). `bench/results/` holds summary figures.
- Please cite: Liang and others, "Holistic Evaluation of Language Models", https://openreview.net/forum?id=iO4LZibEqW.

## GSM8K (OpenAI)

- Source: https://github.com/openai/grade-school-math, taken from HELM's copy of the questions.
- Licence: MIT, "Copyright (c) 2021 OpenAI". The licence text is at the end of this page.
- In this repo: the text of 1,000 questions, inside the demo data and the demo page.

## Other datasets behind the scores

IMDB, CivilComments, Natural Questions, MMLU, MedQA, OpenBookQA, LegalBench and MATH. None of their text is in this repo, only HELM's case ids and scores.

## GSM8K licence

MIT License

Copyright (c) 2021 OpenAI

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.