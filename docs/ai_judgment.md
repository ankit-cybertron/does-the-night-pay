# <img src="../assets/owl.svg" alt="Night owl" width="56" align="absmiddle" /> AI judgment log (M7)

The honest version, in three parts: where AI helped, how it was checked,
and where it was wrong. The wrong parts are the point. A log with no
failures in it is marketing; this one names the traps AI walked into, what
caught them, and the guard that now exists. Written to be read by a marker and defended live: every claim below should be one Ankit can reproduce or point to in the repo. Items marked `[ANKIT: rewrite]` are drafts of his judgment, not his words yet — he must rewrite them in his own voice, correct anything that does not match what he actually did, and delete anything he cannot defend. A polished log he cannot defend is worse than a shorter honest one.

> **ANKIT TO COMPLETE BEFORE SUBMISSION — this log is not final yet.**
> - [ ] Reproduce personally: exact-row dedup counts (1,133 vs 3,702), refund `-R` join (0 vs 100% linkage), scenario double-count, one hand margin, Q12 denominators.
> - [ ] Rewrite every `[ANKIT: rewrite]` item in your own first-person words; delete anything you did not actually do/check.
> - [ ] Pick the one AI-wrong example to lead with in the walkthrough and own it from your reproduction.
> - [ ] Confirm/delete each line under "Where AI was not used"; add anything done unaided.
> - [ ] Only then delete the markers. Until then they stay visible on purpose — do not submit with them unresolved, and do not delete them pretending this is done.

## Disclosure: how this was built

This project was built with extensive AI assistance, in the open:

- **Evaluation phase:** a multi-agent AI evaluation of the brief and dataset (several AI "teams" producing prerequisite reports), followed by an external critique/feedback loop in which those reports were attacked claim by claim and revised (v1 → v4). Preliminary numbers from that phase were treated as hypotheses, not answers.
- **Build phase:** a multi-agent build under a frozen interface (`docs/BUILD_INTERFACE.md`): separate AI agents owned separate parts of the repo (architecture/definitions, engineering/pipeline, analysis, SQL/testing, frontend/dashboard, research/report drafting, manager/docs, audit), with a coordinator integrating. Ownership boundaries were explicit so no agent silently rewrote another's files.
- **What that means for trust:** no number in this repo is trustworthy because an AI produced it. Trust comes from the checks: definitions frozen in one file, headline values in `outputs/metrics.json`, every one of the 12 answers computed twice by independent implementations (hand-written SQL and pandas) with a parity check, reconciliation identities (counts exact, money to the paisa), boundary tests, and a claims register tracing each headline claim to its source query.

`[ANKIT: rewrite]` — In my own words: what I personally did vs delegated (e.g. which definitions I settled after re-deriving them, which numbers I reproduced by hand, the final CFO decision, portal/deadline verification, and the decision to push/deploy/submit). If a sentence in this log says "I checked" and I did not, it comes out.

## Where AI helped

1. **Trap census and profiling breadth.** AI agents profiled the raw files quickly and enumerated the mess systematically: duplicate copies differing by source system, UTC/IST mixing tied to `source_system`, 13 city spellings, test orders, refund rows as negatives with `-R` IDs, status mix. Breadth is where AI is strong; a human alone under time pressure misses a trap class entirely.
2. **Adversarial review of definitions.** The feedback loop attacked definitional forks — dedup key, refund attribution, on-time boundary (`<=` vs `<`), margin with/without refunds, Q10 headline vs waterfall reconciliation — and forced each headline choice to be argued from the brief/cost-sheet wording, with the alternative kept as a labelled sensitivity. This is the single most valuable AI contribution: it converted silent assumptions into stated bets.
3. **Parallel implementation.** Cleaning pipeline, SQL answers, pandas recomputation, dashboard, tests and docs were built in parallel under the frozen interface. The interface (schema, definitions, file ownership) is what made parallelism safe instead of chaotic.
4. **Test and reconciliation design.** Waterfall closure, canaries (zero pre-launch night orders; 04–05 empty for delivered/cancelled), store-night spine completeness (16 × 56), boundary unit tests, exhaustive dashboard filter parity under the single-select algebra.
5. **Drafting.** Report structure, memo structure, this log's skeleton, walkthrough drills. Drafts, not decisions: structure and wording were revised against the numbers, and the CFO decision itself was not delegated.

## How AI output was checked

- **Independent recomputation:** SQL and pandas implementations of all 12 answers, compared by `scripts/check_parity.py`. Agreement between two implementations written from the same definitions catches coding errors; it does not catch a wrong definition, which is why forks are argued separately.
- **Reconciliation identities:** orders by city/hour/week/group, GMV and net GMV sums, refund totals, margin build-up residual, store-cost sum, experiment denominators, waterfall closure. Counts must match exactly; money to the paisa; ratios recomputed from numerator/denominator.
- **Canaries and boundary tests:** pre-launch nights = 0; 18:30Z = 00:00 IST included, 22:30Z = 04:00 IST excluded; launch instant; zero-order store-night handled by the grid (synthetic fixture), not assumed away.
- **Source-text verification:** definition claims checked against the actual brief, `questions.md` and cost sheet text — after an early round in which AI reviewers asserted things about the brief that the brief does not say (see "where AI was wrong", item 4).
- **Overclaim audit:** grep-style review of causal/profit/habit/forecast language against the estimand actually identified (waiver effect, not night-service effect).
- **Human reproduction:** `[ANKIT: rewrite]` list the specific numbers/traces Ankit re-derived personally (at minimum: one hand margin, the dedup counts, the refund-link match rate, Q12 denominators, one dashboard slice reconciled to the answer table).

## Where AI was wrong (specific, reproduced)

Each item: what AI produced, why it was wrong, how it was caught, what guard now exists. `[ANKIT: reproduce/own]` items must be re-run by Ankit before he tells them as his story.

1. **Exact-row deduplication.** `[ANKIT: reproduce/own]` A natural first AI pass — `drop_duplicates()` on full rows — removed only about a third of the duplicates (preliminary profile: ~1,133 exact rows vs ~3,702 by `order_id + status`). Duplicate copies of the same order differ in city spelling, source system and timestamp format, so exact matching silently leaves most duplicates in. Caught by profiling duplicate `order_id`s and diffing their rows. Guard: normalise-then-dedup on `order_id + status`, waterfall-closure test, Q10 generated from the ledger. Lesson: AI reaches for the idiomatic one-liner; the dataset was designed so the idiomatic one-liner is wrong.
2. **Refund join matching zero rows.** `[ANKIT: reproduce/own]` Joining refunds to orders on `order_id` matched nothing, because refund IDs carry an `-R` suffix. An AI pipeline that does not assert join match rates would have reported a 0% refund rate with a straight face. Caught because the negative rows were visibly present in the raw data while the join said zero. Guard: every join asserts its match rate; refund-link test requires 100% linkage to exactly one original order.
3. **Scenario double-count.** `[ANKIT: reproduce/own]` AI-drafted scenario arithmetic summed components from mutually exclusive branches (fees recovered on retained orders + losses avoided on disappearing orders + waiver-era volume held fixed), producing an improvement larger than the total waiver cost pool it acted on — arithmetically impossible. Caught by a sanity bound, not by reading the prose. Guard: regime-labelled branches, each internally consistent, never summed across branches; no scenario gain may exceed the cost pool it acts on.
4. **Confident claims about source text it had not verified.** In the evaluation phase, AI critique asserted definitional gaps and absences that did not survive checking against the brief/`questions.md` wording, while its arithmetic verified to the paisa. Same system, opposite reliability by claim type. Guard adopted: quote-check every criticism against source text; numeric claims re-run on data before acceptance; brief wording beats reviewer preference.
5. **Pseudo-quantification.** Early AI passes attached cardinal scores (e.g. a dashboard design scored "94/100") with no measurement behind them. Withdrawn in favour of loss-mode reasoning: what breaks, how badly, how we would know. Guard: no score without a stated measurement; intervals and bounds instead of adjectives.
6. **Over-engineering.** AI proposals repeatedly added architecture with no rubric reward and real defence cost (extra schema machinery, generated SQL that would destroy independent-implementation evidence, mirror dashboards whose equivalence could not be verified). Several were cut on review. Lesson: AI optimises for completeness; the walkthrough optimises for what one person can defend line by line. Anything that cannot pass the defence test gets cut or isolated, however elegant.

`[ANKIT: rewrite]` — Pick the ONE wrong-example to lead with in the walkthrough (recommendation: exact-dedup or refund join — both reproduce in under a minute live), rewrite it in first person from the reproduction, and keep the others as backup.

## Where AI was not used

`[ANKIT: rewrite — confirm each line is true before submission; delete any that is not]`

- The final CFO decision (programme footprint, waiver, promo levers) and its reversal triggers: mine, from the re-derived numbers.
- Portal verification: deadline, form fields, edit/resubmit policy — checked by me in the portal, not taken from AI summaries (public pages conflicted on the deadline).
- Approval to push, deploy and submit: mine, item by item. Nothing external was sent by an agent.
- `[ANKIT: add]` anything else done unaided (e.g. hand computations, specific code written/reviewed line by line).

## Judgment rules that came out of this

1. AI for breadth (trap census, fork enumeration, parallel drafts); humans for bets (headline definitions, decision, submission).
2. Every AI number is a hypothesis until an independent implementation or a hand trace reproduces it.
3. Assert join match rates, waterfall closure and reconciliation identities in code — silent zeros are AI's favourite failure mode in data work.
4. Prefer a bounded claim ("rules out effects larger than X, worth at most ₹Y") over a confident adjective.
5. If I cannot explain a component live, it does not ship, whoever wrote it.
