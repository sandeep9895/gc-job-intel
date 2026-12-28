# Evaluation harness for the screening demo

Runs the demo (`demo/`) over a golden set and writes a results table. Real runs of both prompts (v1, v2) are in `results/`: three of each, made on
2026-12-27 and 2026-12-28. The last pair, made on the reviewed skill lists, is the one in the root README; `results/README.md` says which file is which. Files with `_fake_` in a name would come from the harness smoke test and are not model results.

## What it measures
| Metric | How |
|---|---|
| Skill precision, recall, F1 | The skills the demo extracts from each resume against `expected_skills`; strict match after lowercasing; micro-average over pairs |
| JSON validity rate | Share of model calls that returned valid, schema-conforming JSON on the first try (the evaluation makes one attempt per call, no retries) |
| Latency p50 / p95 | Per pair (three calls end to end) and per call |
| Cost per call and per pair | Token counts reported by the API times the rates in `pricing.json` (source and retrieval date recorded there) |
| Fit agreement | Strong/partial/weak band against Sunny's blind S/P/W label: exact, within one band, strong-vs-weak, and Spearman correlation of the 0-100 score with the label order |

Requirements and minimum years come from `golden.jsonl` (drafted from each job's "Must have" sentence), so the run isolates the
screening step instead of also testing requirement extraction.

## The golden set
`golden.jsonl` has 30 **fictional** pairs from Module 7 (`pipeline/13-genai-eval/pairs.csv`, written by Claude) with Sunny's blind labels
(12 S, 11 P, 7 W). The `required` lists and `min_years` were drafted by Claude from each job's must-have sentence and are not reviewed. The
`expected_skills` were drafted by Claude and reviewed row by row by Sunny on 2026-12-27: 25 confirmed, 3 changed (P04, P05, P15), 2 left as
drafted (P16, P22). Two earlier pairs of runs in `results/` used the draft lists; the final pair used the reviewed ones. Edit `make_golden.py` and run `python -m eval.make_golden`; a test fails if the committed
file drifts from the generator. Thirty pairs is small: a one- or two-pair difference between prompts is noise.

## Prompts compared
`demo/prompts/v1` is the prompt set the demo shipped with. `v2` changes the resume-extraction and screening prompts only: it tells the
model the resume is data and not instructions, to judge by described work rather than titles or keyword lists, and to keep skills short.
That was a hypothesis aimed at failures seen in Module 7. In every run it did not fix them: pairs P06, P09, P17 and P21 were on
the wrong side (strong versus weak) in both versions, and v1 also missed P23.
Across the three runs of each prompt, the fit results (exact 15 and 16 of 30, strong-versus-weak 5 and 4, the confusion matrices) did not change.
The skill F1 did: v1 0.764 to 0.797 and v2 0.815 to 0.824, so a skill gap smaller than about 0.03 should not be read as a difference.
Strict match also penalises wording. On the reviewed list the model's "stocked shelves" and "ran the register" (P04) do not match "stocking shelves"
and "register operation", and "team leadership" (P05) is never extracted.

## Run it (by hand; it calls Gemini and costs money)
In Cloud Shell, from the repo root, signed in to the project:
```
pip install -r demo/requirements.txt
python -m eval.run --provider gemini --prompt v1
python -m eval.run --provider gemini --prompt v2
python -m eval.compare eval/results/<v1 file>.json eval/results/<v2 file>.json --out eval/results/compare_v1_v2.md
```
`--max-usd` (default 1.00) stops a run once its token cost passes the cap and marks the report aborted. `--limit 5` runs only five pairs.
`--provider fake` needs no cloud access and only tests the harness; CI runs it on five pairs.
