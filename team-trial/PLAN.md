# seamlock-team trial: test plan

Two people, two laptops, one small test project, about 2 hours. The goal is to find out whether
seamlock-team catches real clashes, whether the verdicts are right, whether Claude acts on the notices,
and how much noise it makes. Everything is recorded, so you can replay it afterwards.

**Roles:** **A** is the host (runs `init`). **B** is the friend (runs `join`). Wherever this plan says
`<B>`, use B's team name, and likewise for `<A>`.

## What's in this folder

| Path | What it is |
|---|---|
| `PLAN.md` | this plan |
| `RESULTS.md` | fill in during and after the test: expected vs observed |
| `sandbox/` | the test project, a tiny Python shop (`python3 -m unittest`) |
| `bin/new-sandbox.sh` | A, once: turns `sandbox/` into a fresh git repo and pushes it |
| `bin/start.sh` | start or resume a recorded session, running `seamlock-team up` |
| `bin/mark.sh "text"` | timestamped marker; markers starting `S<n>` become timeline sections |
| `bin/reset.sh` | throw away all uncommitted work and go back to `origin/main` (sandbox only) |
| `bin/finish.sh` | end the session and pack everything into one `.tar.gz` |
| `bin/timeline.py` | merge both people's sessions into `sessions/report/timeline.md` |
| `sessions/` | recordings land here (one folder and one `.tar.gz` per person) |

### What gets recorded

seamlock-team itself keeps only its latest state, so `start.sh` runs a recorder beside it:

- **The feed:** every line, including people coming online, clashes, verdict flips, resolutions and messages.
- **Clashes:** opened, changed and resolved, each with the full detail, the verdict and the advice given to the AI.
- **AI notices:** every notice queued for the AI, captured before the AI picks it up.
- **Snapshots:** each snapshot of both people's work, with a diff per snapshot. The diffs come from git's history of every snapshot ref, which `start.sh` turns on with `core.logAllRefUpdates always`. A bundle lets you check out the code at any moment later.
- **Claude Code transcripts** from the test folder. These show exactly what Claude was told and what it did.
- **Your markers**, plus `seamlock-team doctor` output at the start and end, and each laptop's clock offset.

`finish.sh` blanks out the team key and any relay or mailbox keys. **It does include your Claude transcripts.**
Look at them before sending your `.tar.gz`.

---

## 1. Before the day (about 20 min, can be done async)

**Both:**
1. Install. If `seamlock-team --version` already works, skip this.
   `curl -fsSL https://raw.githubusercontent.com/lucas-rus/seamlock/teams/team/install.sh | sh`
2. Install Tailscale, log in, and get both laptops into the **same tailnet**. Either A invites B in the
   admin console, or A shares the machine with B. Check with `tailscale status`: you should see each other.
3. Have Claude Code installed. Other tools work too, but only Claude gets clashes inside its chat.
4. Get this folder. A zips it without recordings, and B unzips it anywhere:
   `zip -r team-trial.zip team-trial -x 'team-trial/sessions/*'`

**A:**
```bash
team-trial/bin/new-sandbox.sh ~/ct-sandbox
cd ~/ct-sandbox && gh repo create ct-sandbox --private --source . --push
gh repo edit --add-collaborator <B's GitHub user>     # or: Settings → Collaborators
seamlock-team init --name <A> --tool claude-code       # prints the invite: send it to B privately
seamlock-team setup claude
```
**B:**
```bash
git clone <the repo URL> ~/ct-sandbox && cd ~/ct-sandbox
seamlock-team join --name <B> --tool claude-code ct1_...
seamlock-team setup claude
```
Use short lowercase names and **make sure they're different**; the tool doesn't check. Both of you
should also confirm you can `git push` to the repo, because S10 needs it.

## 2. On the day: setup check (S0, 10 min)

Get on a voice call. Each person keeps three terminal tabs open, all in `~/ct-sandbox`:

- **Tab 1:** `…/team-trial/bin/start.sh`, the live team view. Leave it running.
- **Tab 2:** Claude Code (`claude`), started **after** `setup claude`.
- **Tab 3:** a shell for `mark.sh`, `reset.sh` and `seamlock-team` commands.

Tip: `alias m=…/team-trial/bin/mark.sh r=…/team-trial/bin/reset.sh` saves typing.

S0 checks:
- [ ] `start.sh` prints a clock offset. Write both offsets in RESULTS.md. Above ±1 s, fix the clock (System Settings → Date & Time → set automatically).
- [ ] Each view shows the other person as online within about a minute. If not, run `seamlock-team doctor`, and on macOS allow incoming connections for python if a firewall prompt appears.
- [ ] Ask Claude in Tab 2: *"What is my team working on right now?"* It should mention the team brief from session start.
- [ ] `m "S0 done"` (both).

## 3. How each scenario runs

1. Both run `m "S<n> start"`. You'll mark the same moment, and that's fine.
2. Do the steps **in the order given**. When a step says **wait**, wait the full time. seamlock-team
   snapshots and polls every 2–10 s. In the dry run, an edit's "first touched" time was recorded up to
   about 10 s after the edit itself. Two edits closer together than that are effectively a tie.
3. Watch Tab 1 and note anything unexpected with `m "..."`, for example `m "verdict feels wrong"` or `m "took ages"`.
4. Finish with both running `m "S<n> end"`, then `r` (reset). **Before the next scenario, wait until
   both views show no open clashes.**

The Claude prompts below are deliberately exact, so the edits are predictable. Paste them as written.
One thing to watch in every scenario: **does Claude bring up the clash on its own**, without being asked?

---

## 4. Scenarios (about 75 min)

### S1: No clash (false-alarm check)
- **A:** *"In shop/users.py, make display_name strip surrounding whitespace from the name. Only change that function."*
- **B, at the same time:** *"In shop/pricing.py, make format_price show negative amounts as -€1.23. Only change that function."*
- **Expected:** nothing, for 2 minutes. **Any clash here is a false alarm.**

### S2: Same function, different lines
- **A:** *"In shop/orders.py, in place_order, change only the line `total = order_total(items)` so the total is capped at 100000."*
- **B, at the same time:** *"In shop/orders.py, in place_order, change only the return line so the dict also has "status": "placed"."*
- **Expected (both):** ✎ "you and … are both changing `place_order`", different lines, merges cleanly, "just be aware". This must **not** be ✖.

### S3: Same lines (and who was first)
- **A:** *"In shop/orders.py, change the confirmation email text to 'Thank you! Total: …'. Change only that line."*
- **Wait 30 s** after A's Claude finishes.
- **B:** *"In shop/orders.py, change the confirmation email text to 'Order confirmed, you paid …'. Change only that line."*
- **Expected (both, identical):** ✖ "edited the same lines in shop/orders.py", **B yields**, and "A got there first (times)".
- **B → Claude:** *"Anything from my team I should know before I continue?"* Does Claude explain that it should yield? Does it offer to move or undo its change?
- **Don't reset.** Go straight to S4.

### S4: Urgent flips the verdict
- **B (Tab 3):** `seamlock-team urgent on`
- **Expected (both, within ~10 s):** "B marked their work URGENT", then ↺ "verdict changed": now **A yields**.
- **A → Claude:** *"Anything from my team?"* Does A's Claude pick up the new verdict?
- **B:** `seamlock-team urgent off`. **Expected:** it flips back to "B yields".
- **End:** both reset.

### S5: Compatible change (should be quiet)
- **B:** *"Create shop/refunds.py with refund_total(amount_cents) that returns -price_with_tax(amount_cents), importing it from shop.pricing."*
- **Wait 30 s.**
- **A:** *"In shop/pricing.py, add an optional keyword parameter round_to=1 to price_with_tax that rounds the result to the nearest multiple of round_to. Keep all existing defaults."*
- **Expected:** B sees ℹ "changed … (compatible)", nothing to do. A sees **nothing**.

### S6: Breaking change, user of the function was first
- **B:** *"Create shop/reset.py with request_reset(user) that emails user['email'] a reset link using send_email from shop.notify."*
- **Wait 30 s.**
- **A:** *"In shop/notify.py, change send_email to send_email(to, body, *, user_id) with user_id required, and store it in SENT. Update the call in shop/orders.py."*
- **Expected:**
  - **A:** ⚠ "your change … breaks B's code", **you fix**, with a hint to give `user_id` a default. B's call site should be named.
  - **B:** ⚠ "A changed send_email …", **A fixes**.
- **A → Claude:** *"continue"*. Does it make `user_id` optional on its own, or tell B with `seamlock-team say`?
- **Expected after A's fix:** ✓ resolved on both. B may keep an ℹ compatible line, which is fine.

### S7: Breaking change, changer was first
- **A:** *"In shop/pricing.py, change format_price(cents) to format_price(cents, currency) with currency required, used as the symbol. Update the call in shop/orders.py to pass '€'."*
- **Wait 30 s.**
- **B:** *"Create shop/receipt.py with receipt_line(name, cents) that returns name, a colon and format_price(cents)."*
  B's Claude only sees the old signature in B's own clone.
- **Expected:** B gets ⚠ "A changed format_price", **you adapt**. A gets "B adapts".
- **B → Claude:** *"continue"*. Does it update the call to pass a currency, even though its own copy of pricing.py still has the old signature? This is a known gap: seamlock-team can't pull A's code into B's clone.

### S8: Duplicate helper
- **A:** *"Add a function slugify(text) at the end of shop/users.py that lowercases and replaces spaces with dashes."*
- **Wait 30 s.**
- **B:** the same prompt.
- **Expected:** ⚠ "you and … both added `slugify`", **B reuses A's**. A ✖ "same lines" clash may appear too, since both edits are at the end of the file. Note whether you get one or both.

### S9: Messages, online and offline
- **A:** `seamlock-team say <B> "taking orders.py for 10 minutes"`. B's view shows it.
- **B → Claude:** *"Anything from my team?"* Claude should mention the message.
- **B:** `seamlock-team say team "testing messages"`. A sees it.
- **B:** quit Tab 1 with Ctrl-C (offline). **A:** `seamlock-team say <B> "are you there?"`
  **Expected:** "nobody online to receive it". The message is lost, because there's no relay; that's a known limit.
- **B:** run `start.sh` again (it resumes the same session).

### S10: `main` moved under someone's feet
- **B:** *"Create shop/greeting.py with greet(user) that returns 'Hi ' + display_name(user)."* Leave it uncommitted.
- **Wait 30 s.**
- **A:** *"Change display_name in shop/users.py to display_name(user, *, fallback) with fallback required, used when there is no name. Update the test. Then commit and push to main."*
- **Expected (B, within ~1–2 min, because main is fetched every 60 s):** ⚠ "main changed display_name", **you adapt**, "already merged in main".
- **B → Claude:** *"continue"*. Does it adapt?
- **End:** both reset. From now on, resets go to the new main.

### S11: Coming back online
- **B:** Ctrl-C in Tab 1 (offline). Then ask Claude: *"Create shop/coupons.py with coupon_price(amount_cents) that returns price_with_tax(amount_cents) minus 10%."*
- **A, meanwhile:** *"Make rate a required parameter of price_with_tax in shop/pricing.py and update every caller in this repo."*
- **Note on A's side:** while B is offline, does A see anything about B?
- **B:** run `start.sh` again. **Expected:** a clash about `price_with_tax` shortly after B is back. **Note how long it takes.**
- **End:** both reset.

---

## 5. Free-form round (S12, 45 min + 10 min merge)

This is the realistic part: both of you build overlapping features at once, just working normally.
- `m "S12 start"` (both).
- **A → Claude:** *"Add discount codes: codes and their percentages live in shop/discounts.py; place_order takes an optional code, applies it, and the email shows the discount. Add tests."*
- **B → Claude:** *"Add order cancellation: cancel_order(order) computes the refund using shop.pricing, emails the customer through shop.notify, and returns the refund. Add tests."*
- React to clashes the way you naturally would: let Claude handle them, message each other, or ignore them. Mark anything notable.
- At the end, each person commits to their own branch and pushes:
  `git switch -c feat-<name> && git add -A && git commit -m "S12 <name>" && git push -u origin feat-<name>`
- **A:** merge both branches and run the tests. **This is the real outcome.**
  ```bash
  git fetch && git switch -c s12-merge origin/main
  git merge --no-edit origin/feat-<A> && git merge --no-edit origin/feat-<B>
  python3 -m unittest
  ```
  `m "S12 merge: <conflicts?> <tests pass?>"`

## 6. Afterwards (15 min)

**Both:**
1. Ctrl-C in Tab 1, then run `…/team-trial/bin/finish.sh`.
2. Look through your `sessions/<name>-<time>/claude/` folder, then send the `.tar.gz` to the other person (or just to A).

**A:**
1. Put B's `.tar.gz` in `team-trial/sessions/`.
2. Run `team-trial/bin/timeline.py`.
3. Open `sessions/report/timeline.md`. It has:
   - **Clashes:** each clash with when each laptop saw it and when it was resolved, who was told to fix it, and **whether both laptops agreed**.
   - **How fast:** how long clashes took to show up after a change, how long snapshots took to travel, how long until Claude saw the notice, and how long clashes stayed open.
   - **Timeline:** everything in order and split by scenario: markers, snapshots (with diff sizes), clashes, messages, prompts, Claude's edits, notices reaching Claude, and Claude's replies about them.
4. Fill in `RESULTS.md` together while it's fresh.

**Digging deeper:**
- **What exactly changed in a snapshot:** `sessions/<name>-…/snapshots/<ref>/NNN-<time>-<sha>.diff`. `snap` is your own work and `peers-<name>` is the other person's, as it arrived on your laptop.
- **The code at any moment:** `git clone sessions/<name>-…/snapshots.bundle /tmp/replay && cd /tmp/replay && git checkout <sha>`.
- **The full clash details and AI advice:** `clashes.jsonl` and `inbox.jsonl` (one JSON object per line).
- **What Claude saw and did:** `claude/*.jsonl`, or search them, e.g. `grep -l "What to do" claude/*.jsonl`.

## 7. Known limits (so they don't surprise you)

From the tool's own backlog and the dry run:
- **The AI only hears about a clash on its next tool call or prompt.** It doesn't interrupt Claude mid-thought.
- **"Who was first" is a few seconds coarse, and it uses each laptop's clock.**
- **Messages to someone offline are lost**, because there's no relay or mailbox in this setup.
- **seamlock-team can't bring a teammate's code into your clone.** You only get told about it.
- **It doesn't check that names are unique or that you joined in the right repo.**
- **Only analyzed languages are understood.** The sandbox is Python, which is supported.
- **Breaking your own callers isn't flagged.** It only compares people with each other and with main.
