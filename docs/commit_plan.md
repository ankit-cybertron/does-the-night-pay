# Commit plan — does-the-night-pay

Commit history will be read. It should tell the true story of the build, in the order the work actually happened, with messages that narrate decisions — not a single dump, and not a cosmetically rewritten history.

## Rules

- **No backdating.** Commit timestamps are when the work was done. The repo is created after the brief unlock (21 Dec 2026); the first commit is after that, honestly dated.
- **No squashing the story away, no force-push** to rewrite published history. Fix-forward with a new commit that says what it fixes.
- **Never commit:** raw dataset files, row-level outputs (`outputs/*.parquet`), `.venv`, secrets/keys, customer-level records. `.gitignore` lands in the first commit, before any data-adjacent work.
- **One decision per commit** where practical: a commit that freezes definitions should not also change margin logic.
- **Messages narrate why, not just what.** Format: imperative subject line; body with the decision, the alternative rejected, and the evidence/check. Example subjects below.
- **AI log entries are contemporaneous**, interleaved with the work they describe — not one retrospective commit at the end pretending to be a log.
- **Coordinator commits locally; push/deploy/submit are separate approval gates** (see `docs/pre_submit_checklist.md`). This plan authorises no external action by itself.

## Intended sequence

Dependency order; each step's done-criterion is the gate for committing it.

1. **Repo scaffold + ignore rules**
   `chore: scaffold repo, gitignore raw data and row-level outputs`
   Done: `.gitignore`, `pyproject.toml`/`requirements.txt`, package skeleton, README stub with exact title/description. Clean tree contains no data.
2. **Definitions freeze**
   `feat: freeze definitions (night window, launch, hour bands, costs) in definitions.yaml`
   Body records the fork bets: night `[00,04)` IST, since launch 2026-09-28, on-time `<=`, dual-track margin, per-city store allocation. Done: `definitions.yaml` + `zippto/config.py` + `docs/architecture.md`; coverage validator partitions 24h.
3. **Raw profile**
   `analysis: profile raw files, capture Q10/Q11 on raw, census the traps`
   Done: schema contracts; duplicate/timezone/city/test/refund magnitudes recorded as hypotheses with the queries that produced them.
4. **AI judgment log opened** (contemporaneous, then updated throughout)
   `docs: open AI judgment log with evaluation-phase disclosure`
5. **Cleaning waterfall (M1)**
   `feat: cleaning waterfall with per-rule ledgers (test, dedup, city, timezone, refunds)`
   Body: dedup on `order_id + status` after normalisation and why exact-row dedup is wrong; refund `-R` linkage; refund attribution to original order. Done: waterfall closes exactly; alternative rule order lands identically; canaries green.
6. **Marts and store-night grid**
   `feat: canonical marts, 16x56 store-night grid, experiment facts`
   Done: reconciliation identities close (counts exact, money to the paisa); grid completeness tested, including zero-order store-night handling on the synthetic fixture.
7. **Margin (M2)**
   `feat: contribution margin by hour band and city, dual-track (literal + refund-adjusted)`
   Body: store cost aggregate-only over the grid; per-city allocation; break-even in orders/store-night. Done: both tracks trace to `metrics.json`; flip conditions stated.
8. **Answer table (M3) + SQL**
   `feat: answer the 12 questions in SQL with pandas recomputation and parity check`
   One commit may split as SQL first, parity second — the parity commit message should state the result (all 12 agree), not just add the script. Done: `outputs/answer_table.md`/`.csv`, `sql/q01.sql`–`q12.sql`, `scripts/check_parity.py` green.
9. **Experiment readout (M4)**
   `analysis: free-delivery experiment, ITT per assigned user, novelty by week`
   Body: estimand boundary (waiver effect, not night-service effect), balance/SRM checks, primary method declared, MDE for any null. Done: intervals and weekly decay in `metrics.json`; no pooled-only claim.
10. **Dashboard (M5)**
    `feat: Streamlit dashboard over committed aggregates, single-select filters`
    Body: why single-select (exact repeat/store-cost semantics), aggregates-only data contract, drill-down stops at store-night. Done: defaults reconcile to answer table; filter parity green; logged-out/mobile checked locally.
11. **Bonuses behind gates** (only if each passes its gate; a documented skip is also a commit)
    `feat: day-halo readout with money bound on the null`
    `feat: 4-week night demand forecast, scenario form with backtest protocol`
    `docs: ask-the-data gate outcome (ship with per-class scores / documented skip)`
    Bonus failure never blocks or rewrites core commits.
12. **CFO memo (M6) + report assembly**
    `docs: one-page CFO memo, programme and waiver decisions separated`
    `docs: assemble report, claims register, fork-sensitivity appendix`
    Done: memo verbatim in report; every number traces to `metrics.json`; overclaim audit clean.
13. **Manager docs**
    `docs: README with 3-line summary, walkthrough defence, pre-submit checklist, commit plan`
    README headline placeholders filled from `metrics.json` in a follow-up commit whose diff shows placeholder → value, so the fill is auditable:
    `docs: fill README headline findings from metrics.json`
14. **Verification pass**
    `test: end-to-end verification, clean-clone reproduction, link checks`
    Any fix found here is its own commit naming the defect (`fix: ...`), never folded silently into a docs commit.
15. **Submission freeze** (only after Ankit's push/deploy/submit approvals)
    Tag `v1.0-submitted` on the exact submitted commit; freeze the deploy branch at the same commit (Streamlit deploys a branch, not a tag). Post-submission changes, if an incident forces one, are fix-forward commits with the incident logged — the tag never moves.

## Message examples (decision-narrating)

```
feat: dedup on order_id+status after normalisation, not exact rows

App and legacy copies of the same order differ in city spelling,
source system and timestamp format, so exact-row dedup removes only
about a third of duplicates. Normalise first, then dedup; Q10
headline reconciles raw duplicate count to the waterfall step.
```

```
fix: link refunds by stripped -R suffix, assert join match rate

Joining refunds on order_id matched 0 rows (refund IDs carry an -R
suffix) and silently produced a 0% refund rate. Strip the suffix,
attribute refunds to the original order, and fail the suite if any
refund does not link to exactly one original.
```

## What a reader should be able to reconstruct from history alone

Definitions before analysis; profile before cleaning; cleaning before margin; answers checked by a second implementation; experiment estimand stated before results; dashboard bound to aggregates; memo written from traced numbers; AI log growing alongside the work; submission as a tagged freeze, not a moving target.
