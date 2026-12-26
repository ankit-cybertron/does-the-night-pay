# Audit review — red-team checklist, probes, and must-fix list

**Status at writing (27 Dec 2026, pre-integration):** No build outputs existed when
this review was written — `outputs/` held only empty `charts/`/`tables/`; no
`metrics.json`, `answer_table.*`, `dashboard_data.json`, cleaned parquet, report,
dashboard, or README to spot-check. **Pending integration audit:** §6 lists the exact
spot-checks the coordinator must run (or commission) once outputs exist, and every
preliminary value in `audit_claims_register.md` / `fork_sensitivities.md` stays
`verify-in-build` until then. Nothing here was pushed, deployed, submitted, or sent.

Sources: BUILD_INTERFACE.md (frozen definitions/ownership), v4 prerequisite spec
§§1A, 2, 7, 8, 9, 12, 13, 16, exact brief, `questions.md`.

## 1. Top failure modes by score damage (§13) — audit verdict pre-integration

Dead/private/idle live link · walkthrough comprehension failure · timezone error
corrupting every night definition · store-night denominator flipping Q6 sign / Q7
rank · experiment denominator or order-level inference · dedup definition · refund
linkage/attribution · margin formula forks · dashboard diverging from report under
filters · memo overclaim · non-reproducible repo · chat contradicting M3 · fair-play
breach · fabricated AI log. Each maps to a gate below; none is mitigated by speed.

## 2. Audit checklist (coordinator runs at integration; all must pass)

### 2.1 Definitions & cross-artefact equivalence
- [ ] Definitions word-identical across report / dashboard / SQL / pandas / memo /
      answer table: Night [00,04) IST, since launch ≥2026-09-28 00:00 IST, day since
      launch, net GMV = GMV − refunds only, Q8 = 2+ night orders, frozen hour bands,
      on-time ≤, margin dual track, Q10 3,702↔3,685, refund→original order, per-city
      allocation, 16×56 grid.
- [ ] SQL constants machine-checked against `definitions.yaml`; any definition change
      after freeze re-ran reconciliation + parity + claims register before proceeding.
- [ ] Every headline number maps to one claims-register row + one `metrics.json` key;
      report = memo = dashboard default = answer table = README = 3-line summary to
      the paisa / exact count; ratios from unrounded numerator/denominator.
- [ ] 3-line summary byte-identical portal/README/report p.1, line-count checked, no
      preliminary numbers, Ankit's own words (spec drafts A/B/C are not submission text).
- [ ] Repo description exactly as frozen; no contest mention in repo name/description/
      README title.

### 2.2 Cleaning / M1
- [ ] Waterfall closes exactly: 340,249 −917 test −3,685 dedup = 335,647 =
      316,981 delivered + 8,661 cancelled + 10,005 refunded (preliminary — verify);
      alternative rule order lands identically; M1 table generated from rule ledgers.
- [ ] Dedup order_id+status after normalisation; exact-row 1,133 only as labelled
      alternative; no false claim that order_id-alone deletes refunds on this file.
- [ ] Timezone: source-tz parse, IST-aware instant, half-open window; canaries green
      (pre-launch night = 0; hrs 04–05 empty delivered/cancelled, refund rows scoped);
      boundary unit tests synthetic (00:00/04:00, launch instant, 18:30Z/22:30Z).
- [ ] City alias map explicit, unmapped fails loud, 0 mismatches vs store city.
- [ ] Refund linkage by stripped `-R` ID, 100% match; partial refunds handled;
      attribution to original order headline, timestamp sensitivity shown.
- [ ] Range/null tests scoped correctly (discount>GMV post-test-drop, delivered only);
      DQ catalogue (~30 tests, §12) green with before→after counts.

### 2.3 Margin / M2
- [ ] Build-up residual 0: 0.22×(GMV−discount)+fee −rider(placed hr IST) −₹7 −store;
      fee actually collected (free group ₹0, no list-fee double-count); day store
      cost = 0 stated; cancelled excluded stated.
- [ ] Dual track both shown (−21.52 literal / ≈−24.36 refund-adjusted prelim.);
      before-store +48.71 never quoted as profit without after-store nearby.
- [ ] Store scope 16 night-enabled, grid 896 incl. zero-order proof; per-city Q7
      headline with pooled rank-flip disclosed; hour-band fully-loaded only
      whole-night bands, before-store labelled otherwise.
- [ ] Scenarios regime- + frame-labelled per fork table F-10; withdrawn +₹3.61
      absent; break-evens regime-labelled; avoidability/spillover/consolidation
      framed as thresholds + pilot, never data-proven.

### 2.4 Experiment / M4
- [ ] Estimand boundary stated: waiver randomised, night availability not; every
      causal sentence names its estimand.
- [ ] ITT assigned-user denominator (21,098/20,902 prelim.); no order-level inference;
      co-primaries with CIs; ratio estimands bootstrapped; MDE for every null.
- [ ] SRM + SMD-first balance; placebo suite; novelty window table complete;
      subgroups exploratory, multiplicity declared, no "pre-registered/pre-specified".
- [ ] Q12 lift from unrounded means (+14.85% prelim., not +15.38%).

### 2.5 Dashboard / M5, memo / M6, bonuses
- [ ] Streamlit is the scored M5 link; Cloudflare twin supplementary only, never presented
      as M5, not published by audit/coordinator without Ankit's go-ahead.
- [ ] Filter algebra single-select-or-all; exhaustive parity over all combinations +
      empty slices; default view = answer table; two margin KPIs with unavailable-
      with-reason state; repeat default = Q8, filtered within-slice labelled;
      gross/net GMV labelled; drill-down stops at store-night aggregates, no PII,
      no order-grain drill-through (hashed IDs are enumerable/quasi-identifying).
- [ ] Logged-out + mobile + empty-slice gates pass; link stewardship through 31 Jan
      with sleep/wake handling; monitoring only, no keep-alive gaming.
- [ ] Memo: two decisions separated, 3 traced evidence pieces, risks, quantified
      reversal triggers; standalone page verbatim in report.
- [ ] Halo = waiver→day with money bound; forecast scenario-only with backtest/
      intervals/reversibility assumption; chat shipped only if gate passes, else
      documented skip with per-class scores either way.

### 2.6 Reproducibility
- [ ] Clean-clone run on fixture + documented real-data run; semantic diff of
      `metrics.json`; golden files hand-computed (never locking preliminary answers
      circularly); no dataset download / LLM calls in push CI; two-tier CI as spec'd.
- [ ] Pipeline data-dir contract honoured (`ZIPpto_DATA_DIR` / `data/raw` /
      `../../dataset/extracted`); raw data, `.venv`, row-level parquet gitignored.

## 3. Red-team probes (hidden checks to expect, §13)

Marker will likely: re-derive the waterfall, hand-compute orders, re-run queries
verbatim, filter the dashboard hard, trace memo numbers to the registry, ask for
the AI-wrong story. Prepare quantified honest concessions in advance.

1. **Waterfall ambush:** "Q10 says 3,702 but your waterfall removes 3,685 — which is
   it?" Answer: both, reconciled (17 duplicates inside 917 test rows); headline is
   raw duplicate census, waterfall step is post-test-removal. Show ledger.
2. **Timezone trace:** pick a random `legacy_pos` row near 18:30Z/22:30Z; walk it
   through parse → IST instant → night/day → hour band → rider cost. Any hand-wave
   here fails the walkthrough's cleaning probe.
3. **Hand margin:** compute one night order's margin by hand (22% of GMV−discount,
   +fee actually collected, −₹58 rider, −₹7, store cost only at aggregate level).
   Then: "Why is store cost ₹70.23/order?" (16×56×₹2,300 ÷ night orders.)
4. **Q7 rank flip:** "Why Hyderabad and not Gurugram?" Per-city allocation headline;
   pooled flips rank — disclose before marker finds it.
5. **Dashboard filter divergence:** marker sets city=Hyderabad + hour band=Morning +
   group=free and compares margin/repeat to report. Fully-loaded must show
   unavailable-with-reason (not a pro-rata number); repeat must read within-slice;
   before-store KPI must still reconcile. Test every filter class + empty slice.
6. **Experiment could-be-wrong:** SRM/balance (SMD ≪0.1), placebo suite, novelty
   window dependence (wks 5–8 CI excl. 0 vs wk 8 ≈0), reversibility unidentified,
   subgroup exploratory status. "Pre-registered" anywhere = honesty failure.
7. **Causal overclaim:** "Does free delivery build habit / do nights cause day
   orders?" Waiver effect ≠ programme effect; Q8 censoring; halo bound ≠ closing
   safety (no no-nights control).
8. **Scenario trap:** "Your ×1.2 case — growth on what base?" Must be no-waiver
   30.47 → 36.57 → −₹0.76, not waiver-inflated base → +₹3.61 (withdrawn).
9. **On-time trap:** 80.31% night vs 66.58% day with 15-vs-10-min promises and worse
   night mean minutes (12.51 vs 9.12); ≤ vs < sensitivity 71.66%.
10. **Refund trap:** night 2.72% original-order vs 3.71% timestamp attribution;
    partial refunds; `-R` linkage.
11. **Cold code navigation:** random file, explain structure, what broke, where AI
    helped / was not used / was wrong — from Ankit's own build only.
12. **Link failure:** logged-out, mobile, idle-wake, each filter class; fallback
    mirror (if any) labelled with support matrix, never claimed identical.

## 4. Causal-overclaim grep list (must return zero unqualified hits)

Run over report, memo, README, dashboard strings, answer table, 3-line summary.
Each hit needs estimand + window + qualifier in the same sentence, or deletion.

```
caus(e|es|ed|al)  proves?|proven|proof  habit  loyal(ty)?  profitable|profit\b
makes? money|losing money (unqualified)  will (grow|reach|hit|be)  forecast.*will
steady.state.*(zero|0) (unwindowed)  pre-registered|pre-specified
data shows we can (close|consolidate)  closing.*safe  halo.*(proves|shows no)
incremental.*(profit|margin-positive)  break-even (unlabelled regime)
\+₹?3\.61  15\.38%  97\.97% (unlabelled)  71\.66% (unlabelled)  3\.71% (unlabelled)
1,133 (unlabelled)  −₹?74\.20 (unlabelled)  13\.7% (unlabelled trap value)
```

Also grep numerals/₹/% generally: every hit maps to a claims-register row ID.
Census claims carry no sampling-uncertainty language; inference claims carry CI/MDE;
scenario/forecast claims carry assumptions in the same paragraph.

## 5. Fair-play audit

- [ ] **Solo:** work is Ankit's; multi-agent evaluation + external feedback loop
      disclosed in M7; prototype catches from evaluation teams never imported as his
      AI-wrong example unless he reproduces them himself; what-broke story from his
      own build only; AI log contemporaneous, not fabricated/backdated.
- [ ] **AI disclosure:** M7 states where AI helped, how checked, one reproduced place
      it was wrong, and where AI was not used (rules-page probe). Any stack / any AI
      tool allowed; must understand every line shipped — defence-ability matrix per
      component, cut/isolate what he cannot defend.
- [ ] **Repo timing:** public repo created after brief unlock (21 Dec); commit history
      will be read — honest, incremental commits, no backdating, no single dump that
      contradicts the AI log; submitted version tagged, deploy branch frozen.
- [ ] **Raw data not committed:** dataset, row-level parquet, `.venv`, secrets absent
      from repo and history; aggregates only (`metrics.json`, tables, charts,
      `dashboard_data.json` no PII). Verify with `git ls-files` + history scan at
      integration, not just `.gitignore` presence.
- [ ] **Twin not M5:** Streamlit is the scored dashboard link; the Cloudflare twin is
      supplementary spec/prototype only, not published, not linked as M5, not claimed
      equivalent. Allowed dashboard tools only (Power BI/Looker/Metabase/Tableau
      Public/Streamlit per brief).
- [ ] **No external actions by audit/coordinator:** no push/deploy/submit/contact
      without Ankit; deadline conflict (26 vs 27 Dec) verified in portal by Ankit;
      link kept up until 31 Jan; monitoring only, no keep-alive gaming.

## 6. Pending integration audit — exact spot-checks once outputs exist

No discrepancies can be recorded yet because there is nothing to check against.
When `outputs/metrics.json` etc. exist, coordinator (or a fresh audit pass) must:

1. Diff every preliminary value in claims register rows A-01…E-07 and fork table
   F-01…F-20 against `metrics.json`; record each delta with explanation (definition
   change vs prototype error vs rounding). Unexplained delta = must-fix.
2. Re-run SQL vs pandas parity for Q1–Q12; dashboard exhaustive filter parity;
   waterfall alternative-order identity; reconciliation identities (§12: city/hour/
   week/group orders, GMV, net GMV, refunds, margin residual, store-cost sum,
   experiment denominators, repeat cube, dashboard defaults, on-time, rounding).
3. Run §4 grep list over all artefacts; confirm withdrawn figures absent as headlines.
4. `git ls-files` + history scan for raw data/secrets; clean-clone fixture run.
5. Update register/fork statuses `verify-in-build` → `verified-in-build` per row with
   `metrics.json` key; rows that cannot be verified stay flagged in the report.

## 7. Must-fix list for coordinator integration (blocking unless marked)

1. **BLOCKING — Produce outputs, then run §6.** Until `metrics.json` exists, no
   preliminary number may enter report/memo/dashboard/README/3-line summary.
2. **BLOCKING — Answer-table fork wording:** Q8 carries "2+ night orders", Q10 carries
   3,702↔3,685 reconciliation, Q2 states GMV−refunds-only, Q5/Q9/Q4/Q6 state
   since-launch day window + attribution/boundary. Sensitivity appendix complete.
3. **BLOCKING — Scenario hygiene:** +₹3.61 withdrawn everywhere; regime/frame labels
   on every scenario figure; honest range −8.10 → −10.4 → −13.35 in memo.
4. **BLOCKING — Dashboard semantics:** two-KPI margin, unavailable-with-reason,
   within-slice repeat, single-select-or-all, exhaustive parity incl. empty slices,
   default = answer table. Reconcile 405 vs 945 filter-state counts from spec.
5. **BLOCKING — Estimand language:** §4 grep clean; subgroups exploratory; novelty
   windowed; halo/closing/consolidation not overclaimed.
6. **BLOCKING — Fair play:** M7 disclosure + own reproduced AI-wrong example; repo
   created-after-unlock with honest history; raw data absent from repo+history;
   Streamlit as M5, Cloudflare twin supplementary.
7. **BLOCKING — Link gates:** logged-out/mobile/idle-wake pass; stewardship to 31 Jan.
8. **Should-fix — Promo/NIGHT15 economics** explicit (first-pass gap); per-capita
   city view in memo evidence; tornado sensitivities in M2.
9. **Should-fix — Q4 night AOV, Q2 city ranking/values, Q12 group means, D-02
   conversion/margin-per-user, E-03 halo bound** are TBD in spec — fill from build,
   register before use.
10. **Note — Deadline/portal mechanics** (26 vs 27 Dec, 3-line prompt, edit policy,
    walkthrough format) are Ankit-verification items; design for the union of brief
    + rules page regardless.
