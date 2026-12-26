# <img src="../assets/owl.svg" alt="Night owl" width="56" align="absmiddle" /> Walkthrough defence — does-the-night-pay

Preparation for a 15–20 minute, one-attempt walkthrough. Expected probes: how the code is structured, a cleaning decision, the margin computation, whether the experiment result could be wrong, what broke and how it was fixed, and where AI helped / was not used.

**Opening 30 seconds (say this first, then let them probe):** "Zippto
launched midnight-to-4 AM delivery and waived the fee for half its users.
The CFO said nights burn cash; Growth said they build a habit. My answer:
both are half right. A night order earns about ₹48.71 before store cost
and loses about ₹21.52 after it, so the problem is density, not demand.
The waiver lifts orders about 14.9% pooled, but the lift decays across
weeks and each incremental order loses money. So: shrink the footprint
from 16 night stores toward 10 as a retention-gated pilot, end the blanket
waiver, exit no city. Every number was computed twice, in SQL and pandas,
and I can trace any of them live."

**Answer structure for every probe:** definition → formula/method → validation → alternative considered → limitation. Say the definition first; most traps in this dataset are definition traps, not arithmetic traps.

**Honesty rule:** anything marked `[ANKIT: reproduce/own]` is a genuine example from the build process that Ankit must re-run with his own hands and be able to reproduce live before claiming it as his story. Do not narrate a marked item from memory of this document; reproduce it, then rewrite the marker away.

---

## 1. Code structure (30-second version)

- `definitions.yaml` + `zippto/config.py` — every frozen definition in one place: night `[00,04)` IST, since launch `>= 2026-09-28 00:00 IST`, hour bands, cost rules. SQL, pandas and dashboard all read the same definitions; nothing redefines "night" locally.
- `zippto/cleaning.py` — fixed-order waterfall with a ledger per rule (rows in, rows removed, rows out). Nothing is silently dropped.
- `zippto/margin.py`, `zippto/experiment.py`, `zippto/answers.py`, `zippto/bonus.py` — analysis modules. `answers.py` recomputes the 12 questions in pandas independently of the SQL in `sql/q01.sql`–`q12.sql`.
- `zippto/pipeline.py` + `scripts/run_pipeline.py` — orchestration; writes `outputs/metrics.json` (single source for headline numbers), answer table, aggregate tables/charts, `dashboard_data.json`.
- `app/streamlit_app.py` — dashboard over committed aggregates only. No raw or row-level data in the repo.
- `tests/` + `scripts/check_parity.py` — boundary tests, waterfall closure, reconciliation identities, SQL-vs-pandas parity.

One sentence if pressed: "Definitions in one file, values in one file, two independent implementations of every answer, and a dashboard that can only read aggregates."

## 2. Cleaning decision (named probe)

Pick **one** primary story and know the others as backup. Recommended primary: deduplication, because it has a wrong-but-plausible alternative with a very different number.

### Primary: what counts as a duplicate?

- **Definition:** duplicate = same `order_id + status` after normalisation (city spelling mapped, timestamp converted to an IST instant). Headline removed count reconciles the raw-file count to the waterfall step; both numbers are shown and the difference explained, not hidden.
- **Why not exact-row dedup:** the same order exists as an app copy and a legacy copy of the same instant that differ in city spelling, source system and timestamp format. Exact-row matching catches only a minority of the duplicates (preliminary profile: about 1,133 exact rows vs about 3,702 by `order_id + status` — `[ANKIT: reproduce/own]` re-derive both counts from the raw file and state the final numbers from `outputs/metrics.json`). Exact-row dedup would leave roughly two-thirds of the duplicates in, inflating orders, GMV and repeat rate.
- **Why `order_id + status`, not `order_id` alone:** on this file both happen to remove the same count, because refund rows carry an `-R` suffix on the ID, so a refund never collides with its original order. Say this honestly: `order_id + status` is the safer semantics (an order and its refund are different events and must never dedup against each other), but do **not** claim the alternative would delete refunds on this dataset — it would not, and a marker who checks will catch the overclaim.
- **Validation:** waterfall closes exactly (raw − test − duplicates = delivered + cancelled + refunds); alternative rule order lands on the same final population; canaries hold (zero pre-launch night orders; hours 04–05 empty for delivered/cancelled once scoped by status).
- **Limitation:** dedup keeps one copy; if the copies disagreed on GMV/fees rather than only on formatting, keeping either would be a judgment call. Checked: copies differ in representation, and the kept-copy rule is deterministic and stated in the code.

### Backup stories (know the one-liners)

- **Timezone:** `legacy_pos` rows carry UTC timestamps (`Z` suffix); app rows are IST. Parse with source timezone, convert to IST, then apply the half-open night window. Ignoring this flips a five-figure number of night/day classifications and moves night share by several percentage points. Boundary canaries: 18:30Z = 00:00 IST (night, included), 22:30Z = 04:00 IST (excluded).
- **Test orders:** removed first in the waterfall (`C_TEST_QA`, GMV ₹1). Range checks like discount > GMV must be scoped after test-drop and to delivered orders, or refund rows pollute the count.
- **City spellings:** 13 variants → 4 cities via an explicit alias map, validated against the stores dimension (zero mismatches after mapping); an unmapped value fails loud instead of being bucketed as "other".
- **Refunds as negative rows:** see §5, story 1. Attributed to the original order's city and night/day for headline Q2/Q9, with refund-timestamp attribution shown as a sensitivity.

## 3. Margin computation (named probe)

Write this on the whiteboard without notes:

```
net_revenue(order)        = 0.22 × (GMV − discount) + delivery_fee
margin_before_store(order)= net_revenue − packaging ₹7 − rider_cost(placed hour IST)
rider_cost: 00–03 → ₹58 | 04–05, 22–23 → ₹42 | 06–21 → ₹34
night store cost          = ₹2,300 × 16 night-enabled stores × 56 nights
                            (full store-night grid, including any zero-order store-night)
margin per night order    = (Σ margin_before_store over night orders since launch
                             − night store cost) / night orders since launch
```

Points that earn marks, in order:

1. **Store cost is aggregate, never a per-order column.** It enters once, over the whole 16 × 56 = 896 store-night grid. The grid is the proof for the brief's "including store-nights with no orders" clause — even if every store-night happens to have orders, the denominator is the grid, not the observed store-nights. Calendar-end choice is stated; ±1 night moves margin by roughly ∓₹1.25/order (re-derive the final sensitivity from `metrics.json`).
2. **Per-city allocation for Q7:** a city's night margin carries that city's own store-nights (4 stores × 56 nights), not a pooled share. Pooling would let a dense city subsidise a sparse one on paper and can change which city ranks worst.
3. **Dual track, labelled:** headline margin is cost-sheet-literal (what the brief's formula says). The decision track additionally subtracts linked refunds, because a CFO deciding whether nights lose money cannot ignore money handed back. Two numbers, two labels, never blended; the memo's decision uses the decision track and says so.
4. **Never average averages:** margin per order is total margin ÷ total orders. Averaging per-order or per-city margins gives a materially different (wrong) number because order volumes differ. Ratios are stored as numerator/denominator and divided once at render.
5. **Day margin** carries no night store cost; fully-loaded margin is a Night-band concept, other hour bands are before-store and labelled as such. No hour band straddles the night window or a rider-cost step, so band margins are exact, not interpolated.
6. **Break-even form:** state it as orders per store-night needed for margin ≥ 0 at current basket/fee, per city. Density, not basket size alone, is the lever — that is the sentence the memo is built on.
7. **Avoidability caveat:** ₹2,300/store/night is treated as avoidable if nights close. If part of it is sunk (rent, salaried staff), the closure saving is smaller; the memo decision is conditional on the avoidable fraction, with the flip threshold quantified. Do not present the cost sheet as if avoidability were known.

Hand-computation drill: given GMV ₹500, discount ₹50, delivery fee ₹0 (waiver), placed 01:30 IST → net revenue = 0.22 × 450 + 0 = ₹99; minus packaging ₹7, minus rider ₹58 → ₹34 before store. Store allocation per order = 2,300 ÷ orders that store-night; at 40 orders that is ₹57.50, so the order is margin-negative after store cost despite a healthy basket. `[ANKIT: reproduce/own]` — redo with a real order row from the cleaned data and the real orders-per-store-night for its city.

## 4. Could the experiment result be wrong? (named probe)

**Estimand first:** the experiment randomises the **fee waiver**, not night delivery itself. It estimates the effect of free delivery given nights exist. It cannot estimate the effect of nights existing (there is no no-nights control group), so it must never be quoted as "nights build a habit" evidence. The day-halo bonus has the same boundary: it identifies a waiver effect on day ordering, not a night-availability habit effect.

**Design as analysed:**

- Intention-to-treat: night orders per **assigned** user since launch; denominator from `experiment_assignment.csv` (all assigned users, including those who never ordered). Conditioning on ordering would break randomisation.
- Randomisation check: group sizes, standardised mean differences on pre-launch behaviour and signup cohort, sample-ratio-mismatch check. Balance is judged by SMD magnitude, not by p-value fishing.
- Inference at the assignment unit (user), not the order. Order-level tests would pretend repeat orders from one user are independent and shrink standard errors dishonestly.
- One primary method per estimand, declared in advance; permutation/bootstrap as sensitivity, not as a menu to pick the prettiest p-value from.
- Novelty: week-by-week lift since launch, not only the pooled 8-week lift. A pooled number over a decaying effect overstates the steady state; the memo prices the waiver on the late-window / steady-state reading and shows the pooled figure for reconciliation with Q12.

**Ways it could still be wrong (concede these before being pushed):**

1. **Novelty / steady state:** 8 weeks may not reveal the long-run effect in either direction — decay may continue, or habit may compound after the window. The forecast is scenario-based for exactly this reason.
2. **Interference:** treated and control users share stores and riders. If waiver-driven volume congested operations, control outcomes are contaminated (checked via on-time by group; state the final result from `metrics.json`). SUTVA is an assumption, not a fact.
3. **Assignment integrity:** if assignment correlates with pre-launch activity beyond chance (balance flags), adjusted estimates are shown as sensitivity; unobserved confounding cannot be ruled out from balance on observables alone.
4. **Ratio estimands:** "% lift" is a ratio of means; its interval comes from bootstrap/Fieller-style reasoning, not from dividing two confidence limits.
5. **Multiplicity:** conversion, frequency, AOV, margin, halo — a family of outcomes. One primary, the rest labelled secondary/exploratory; a single significant secondary among many is weak evidence.
6. **External validity:** effect at current footprint, fees, promo (NIGHT15 interaction checked) and season. Removing the waiver everywhere at once is a bigger change than the experiment's partial waiver; reversion behaviour is assumed in scenarios, not identified.
7. **Margin translation:** extra orders are not extra profit. Incremental margin nets out forgone fees on orders that would have happened anyway, rider/packaging on induced orders, and refunds. A positive order lift with negative incremental margin is a coherent, possible result — be ready to say which one the data shows.

Quantified concession to prepare: the minimum detectable effect for the primary estimand, and the money bound on any null (e.g. halo): "the data rule out effects larger than X; smaller effects remain possible and would be worth at most ₹Y." A bounded null is a result; an unbounded "no effect" claim is not.

## 5. What broke — story structure and genuine examples

Structure for each story: **symptom → wrong assumption → evidence → fix → guard** (the test/check that now prevents recurrence). Keep each under 90 seconds. All three examples below are genuine from this build's process; each is marked for Ankit to reproduce personally before telling it as his own.

### Story 1 — The refund join that matched nothing `[ANKIT: reproduce/own]`

- **Symptom:** joining refund rows to orders on `order_id` matched 0 rows; refund rate computed from the join was zero, which contradicted the obvious negative rows in the raw file.
- **Wrong assumption:** refund rows carry the original order's ID.
- **Evidence:** refund IDs are the original ID plus an `-R` suffix; stripping the suffix matches 100% of refunds. Refund timestamp sits exactly +6.00h after the original order, which also explains why refund-timestamp attribution moves refunds across the night boundary.
- **Fix:** link refunds by stripped ID into a separate refunds table keyed to the original order; attribute refund city/night/day from the original order for headline Q2/Q9; show timestamp attribution as sensitivity.
- **Guard:** test asserting every refund links to exactly one delivered original, and refund totals reconcile between the refunds table and the raw negative rows. A silent zero-match join now fails the suite.

### Story 2 — The exact-dedup trap `[ANKIT: reproduce/own]`

- **Symptom:** a first-pass `drop_duplicates()` on full rows removed only about a third of the duplicates the order IDs implied (preliminary: ~1,133 exact vs ~3,702 by `order_id + status`).
- **Wrong assumption:** duplicate copies of an order are identical rows.
- **Evidence:** app and legacy copies of the same instant differ in city spelling, source system and timestamp format (IST string vs UTC `Z`), so exact matching misses them. Profiling duplicate `order_id`s and diffing their rows exposed the pattern.
- **Fix:** normalise first (city alias map, IST instant), then dedup on `order_id + status` with a deterministic keep rule; reconcile the raw duplicate count to the waterfall step so the two headline numbers explain each other.
- **Guard:** waterfall-closure test plus a duplicate-profile test (no `order_id + status` appears twice in the cleaned population); Q10 answer is generated from the ledger, not typed.

### Story 3 — Scenario double-count `[ANKIT: reproduce/own]`

- **Symptom:** an early scenario table made removing the waiver look better than any single coherent branch of the future — the improvement was larger than the total waiver cost it was supposed to recover.
- **Wrong assumption:** scenario components estimated separately (fees recovered on retained orders, margin saved on orders that disappear, volume held at waiver-era levels) can simply be added.
- **Evidence:** adding the components double-counts: an order cannot both pay the restored fee **and** be an avoided loss-making order; and holding volume at the treated level while charging the fee assumes away the very lift the experiment measured. The components belong to mutually exclusive branches (order retained-and-pays vs order lost), weighted by the experiment's lift, not summed at full value.
- **Fix:** rebuild scenarios as regime-labelled branches — retrospective 8-week actuals, no-waiver counterfactual with pooled lift removed, forward run-rate at late-window volume — each internally consistent, never summed across branches. Removing the waiver helps in all branches and fixes nights in none; that sentence only survives if the branches are not double-counted.
- **Guard:** every scenario figure carries its regime and frame label, traces to `metrics.json`, and passes a sanity bound (no scenario improvement may exceed the total cost pool it acts on).

`[ANKIT: reproduce/own]` — for story 3, rebuild the double-counted version in a scratch notebook, show the impossible total, then the branch-consistent version. If the reproduction does not produce the impossibility, replace this story with whatever actually breaks during reproduction; do not tell a story that does not reproduce.

## 6. Live trace drills (practise out loud, timed)

1. **Random row trace (2 min):** pick a raw order row; narrate its path — source timezone → IST instant → night/day → city mapping → dedup/test/refund handling → margin components → which answers it feeds.
2. **Hand margin (1 min):** §3 drill with fresh numbers, including store allocation at a stated orders-per-store-night.
3. **Store-night arithmetic (1 min):** 16 stores × 56 nights = 896; total night store cost; per-order allocation at two densities; break-even orders/store-night for one city.
4. **Q12 whiteboard (2 min):** assigned denominators → orders per assigned user by group → lift → interval → why user-level, why ITT, novelty caveat.
5. **Filter slice reconciliation (2 min):** set dashboard filters (one city, Night band, one week); state which KPIs are exact under the slice, which are labelled within-slice (repeat), and why fully-loaded margin only appears for whole store-night unions.
6. **Cold code navigation (2 min):** from a question ("where is night defined?") to the exact file/line in under 30 seconds, for: night window, rider cost, dedup rule, refund link, experiment denominator, dashboard data source.
7. **Sensitivity flip (1 min):** name one fork that could flip a headline (on-time `<=` vs `<`, refund attribution, store-cost avoidability, ±1 store-night) and state both values and whether the decision changes.
8. **AI-wrong story (90 sec):** one story from §5, ending with the guard test. Then: where AI was **not** used (final decision, portal/deadline verification, submission approval — see `docs/ai_judgment.md`; Ankit to confirm this list is true for him before the walkthrough).

Pass bar: each drill completed without opening notes, numbers consistent with `outputs/metrics.json`, and every "we" replaced by what Ankit personally did, checked, or decided.

## 7. Rapid Q&A

- **Why is Early `[04,06)` in the bands if it's empty?** Because bands must partition 24h with no gaps and no band may straddle the night window or a rider-cost step. An explicitly empty, labelled band is honest; silently merging it into Morning would hide the post-night dead zone.
- **Why single-select filters?** Repeat rate and store-cost allocation are exact only under single-select-or-all. Multi-select would make the dashboard show numbers with silently changing meaning. Testable state space beats filter richness.
- **Why is the dashboard on aggregates?** Raw/row-level data is not redistributed; aggregates also make the hosted app reproducible from a clean clone and remove PII risk. Drill-down stops at store-night for the same reason.
- **Why two margin tracks?** The brief's formula is the answer-key headline; refunds are real money for the decision. One blended number would be wrong for both purposes.
- **Night repeat rate looks very high — habit proven?** No. Q8 is descriptive and cohort-censored (early cohorts had 8 weeks to repeat, late cohorts days). Habit is a causal claim; the randomised evidence speaks to the waiver, and the halo bound is stated in money, not adjectives.
- **On-time at night vs day?** Headline uses `<=` promised minutes, sensitivity with `<` shown; the promise itself differs (15 min night, 10 min day) and mean delivered minutes are worse at night, so the headline travels with those facts or it misleads.
- **What would change your decision?** Pre-stated reversal triggers: orders/store-night threshold, fee level, avoidable fraction of store cost. Quote them from the memo; do not improvise new thresholds live.
- **What did AI do / not do?** Short version from `docs/ai_judgment.md`, then offer the log. Never claim a check that was not run.
