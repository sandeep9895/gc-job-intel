# Results

All runs use gemini-3.8-flash, 30 pairs each, one attempt per call. The `.md` is the table, the `.json` has every pair. Files with `_fake_` in the name come from the harness smoke test and are not model results.

| Run | Files | Expected skills |
|---|---|---|
| Final: prompt v1 | `20261227T235759Z_gemini_v1.*` | reviewed by Sunny |
| Final: prompt v2 | `20261228T001016Z_gemini_v2.*` | reviewed by Sunny |
| Final side by side | `compare_v1_v2_reviewed.md` | reviewed by Sunny |
| Earlier: v1, v2 | `20261227T190801Z_gemini_v1.*`, `20261227T191726Z_gemini_v2.*`, `compare_v1_v2.md` | Claude's draft, before the review |
| Earlier repeat: v1, v2 | `20261227T233424Z_gemini_v1.*`, `20261227T234600Z_gemini_v2.*` | Claude's draft, before the review |

The final runs are the ones the README quotes. The two earlier pairs were made with the same prompts on the draft skill lists; they are kept
because they show how much a run moves when nothing changes. The line inside every report here says the expected skills are "a draft by Claude". That was the generator's wording when these files were
written, and it is left as produced; the two final runs did use the reviewed lists, as the table above says. The generator's wording is now corrected.
