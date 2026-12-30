# promptpin: spec

**User.** Someone who runs an app built on a language model and is about to change the prompt or the model.

**Job.** Given the answers recorded before and after the change, with a score for each, say whether things got better or worse, which cases moved each way, and whether the test was big enough to know.

## Acceptance criteria

1. Two answer files are matched by case id. Cases that broke and cases that were fixed are listed and counted separately, even when the average does not move.
2. The change comes with a 95% interval from the same cases before and after. The interval holds the true change about 95 times in 100 or more.
3. The report says how small a drop the test would notice. When the test is too small, it says "cannot tell" and how many cases are needed. It never calls that "no change".
4. Results are split by group, worst first, with wider intervals because several groups are checked.
5. Broken answers that still contain the old answer are pointed out as a likely format problem.
6. Bad lines, missing cases and repeated cases are named or counted, never dropped in silence. Repeats do not count as extra cases.
7. `--gate` fails a build unless a drop bigger than the limit is ruled out.
8. `promptpin demo` runs offline on real recorded answers and writes one self-contained page that works at phone width.

## Out of scope

- Calling a model or scoring answers. You bring the answers and the scores.
- Live traffic, staged rollout and alerts.
