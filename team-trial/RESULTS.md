# seamlock-team trial: results

Date: ____  ·  A: ____  ·  B: ____  ·  clock offsets: A ____ s, B ____ s

## Per scenario

Pass = it did what PLAN.md says it should. For "Claude reacted", write **unprompted**, **after asking**, or **no**.

| # | Scenario | Expected | Observed | Pass? | Detection delay | Claude reacted | Notes |
|---|---|---|---|---|---|---|---|
| S0 | setup | online both ways, team brief | | | | | |
| S1 | no clash | nothing | | | | | |
| S2 | same function, different lines | ✎ just be aware | | | | | |
| S3 | same lines | ✖, B yields, same on both | | | | | |
| S4 | urgent | flips to A yields, then back | | | | | |
| S5 | compatible change | ℹ for B only | | | | | |
| S6 | breaking, user first | A fixes (default hint) → resolved | | | | | |
| S7 | breaking, changer first | B adapts | | | | | |
| S8 | duplicate helper | ⚠ B reuses A's (+ maybe ✖) | | | | | |
| S9 | messages | delivered online, lost offline | | | | | |
| S10 | main moved | B adapts, main wins | | | | | |
| S11 | back online | clash soon after B returns | | | | | |
| S12 | free form | | conflicts at merge: ___ · tests: ___ | | | | |

## Overall (1–5, plus a sentence)

- **Caught the clashes that mattered:**
- **Noise (false alarms, or notices that didn't help):**
- **Verdicts felt fair:**
- **Claude used the notices well:**
- **Speed (did it feel live?):**
- **Would we use this on a real project? Why or why not:**

## Bugs and surprises

List each with its time, so it can be found in `sessions/report/timeline.md`:

-
