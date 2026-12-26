# Pre-submit checklist — does-the-night-pay

Nothing on this list is done until it is checked in the actual artefact (portal, live link, clean clone), not in a summary of it. Three separate approval gates — **push**, **deploy**, **submit** — each needs Ankit's explicit go-ahead for the exact version. Approving one does not approve the others.

## 0. Portal verification (Ankit, first — before anything external)

Public pages conflicted on the deadline (rules page: 26 Dec 11:59 PM IST; main/register page: Round 2 to 27 Dec). The portal is the only ground truth.

- [ ] Log in to the portal; screenshot the submission deadline (date, time, timezone) and save the screenshot with the build records.
- [ ] Screenshot every form field: repo link, report link, dashboard link, 3-line summary prompt (exact wording/character limit), any other required field.
- [ ] Confirm edit/resubmit policy: can a submission be edited after submitting, until when, and does resubmitting reset anything?
- [ ] Confirm walkthrough scheduling: how/when it is booked, duration, format.
- [ ] Confirm link-retention requirement and date (expected: keep live link up until 31 Jan; verify year and exact wording in the portal).
- [ ] Record all of the above in the decision log. If the portal deadline has already passed, stop and decide with Ankit before any push/deploy — do not submit late on assumption.

## 1. Artefact correctness (local, before push)

- [ ] Full chain runs end-to-end from the raw dataset: `make pipeline-full` completes clean (not `run_pipeline.py` alone — that is stage 1 only).
- [ ] Tests green: `.venv/bin/python tests/run_tests.py` (26/26; pytest is not a dependency).
- [ ] Parity green: `scripts/check_parity.py` — SQL vs pandas vs dashboard defaults agree on all 12 answers.
- [ ] `outputs/metrics.json` regenerated in the same run as the report/dashboard data; no stale aggregates.
- [ ] README headline placeholders (`{{...}}`) all replaced from `metrics.json`; grep for `{{` returns nothing in README/report/memo.
- [ ] Answer table: one headline answer per question, query per answer, fork sensitivities in appendix — no hedging inside the table itself.
- [ ] Definitions word-identical across README, report, SQL, dashboard, memo (night window, launch date, hour bands, on-time `<=`, dual-track margin labels).
- [ ] CFO memo is one page standalone and reproduced verbatim in the report; every memo number traces to `metrics.json`.
- [ ] Claims register complete; overclaim grep audit clean (causal/habit/profit/forecast language matches the identified estimand: waiver effect, not night-service effect).
- [ ] `docs/ai_judgment.md`: all `[ANKIT: rewrite]` / `[ANKIT: reproduce/own]` markers resolved by Ankit personally; nothing claimed that he did not do or check.
- [ ] `docs/walkthrough_defence.md`: drills practised out loud; numbers match final `metrics.json`.
- [ ] 3-line summary byte-identical in `docs/three_line_summary.txt`, README top, report page 1, and the portal field; exactly 3 lines in the `.txt`.
- [ ] No raw dataset, no row-level parquet, no customer identifiers, no secrets in the repo: `git status` + `git ls-files` reviewed file by file; `.gitignore` covers raw data, `.venv`, `outputs/*.parquet`.
- [ ] Clean-clone check: fresh clone installs from `requirements.txt`, dashboard runs on committed aggregates without raw data, tests pass on the synthetic fixture.

## 2. Push gate (GitHub)

- [ ] Repo name `does-the-night-pay`; description exactly: "Are midnight-to-4 AM grocery orders making or losing money? Unit economics, a free-delivery experiment readout, and a live dashboard on 340k messy orders."
- [ ] No contest/organiser mention in repo name, description or README title.
- [ ] Repo created after the brief unlock (21 Dec); commit history is the real build history — no backdating, no squashing away the story, no force-push (see `docs/commit_plan.md`).
- [ ] Repo is public; open it logged-out (private window) and confirm README renders, links resolve, SQL files visible.
- [ ] **Ankit approves the exact commit to push.** Push only that. Verify on GitHub that HEAD matches the approved commit.

## 3. Deploy gate (dashboard + report link)

- [ ] Streamlit dashboard deployed from the frozen deploy branch (Streamlit deploys a branch, not a tag — freeze both).
- [ ] Live link opened logged-out and on mobile: loads, default view reconciles to the answer table exactly.
- [ ] Every filter class exercised live (city, hour band, week, experiment group, drill-down city → store → store-night, empty slice); no slice shows a number with silently changed meaning; filtered repeat labelled within-slice.
- [ ] Wake/sleep behaviour understood: if the app sleeps after inactivity, the dashboard carries a wake note; sleeping is not dead, and the wake path is tested.
- [ ] Report link public and opens logged-out; PDF renders correctly (₹ glyphs, tables, page count, memo page intact).
- [ ] README live-link placeholders replaced with the real URLs in the same commit that is pushed; links clicked from the GitHub README itself, not from a draft.
- [ ] Supplementary frontend (if any) is labelled supplementary; the submitted dashboard link is the Streamlit one. Do not publish a supplementary build as the scored link.
- [ ] **Ankit approves deploy of the exact version.** Record the submitted URLs + commit SHA + timestamp in the decision log.

## 4. Submit gate (portal)

- [ ] Form filled with the verified URLs from §3 (repo, report, dashboard) and the byte-identical 3-line summary.
- [ ] Every field read back from the filled form before submitting; URLs clicked from the form preview if the portal offers one.
- [ ] **Ankit reviews the filled form and clicks submit himself.** Approval of the repo/dashboard is not approval to submit.
- [ ] Submission confirmation screenshotted (timestamp, submitted values) and saved with the build records.
- [ ] Tag the submitted commit `v1.0-submitted` locally and push the tag only with Ankit's approval; freeze the deploy branch — no further changes to the submitted version except a genuine incident fix, which is logged and re-verified end-to-end.

## 5. Link stewardship until 31 Jan

The live link must stay up until 31 Jan (verify exact date/year in the portal, §0). Companies open it; a dead or private link can zero the mandatory items that depend on it.

- [ ] Owner named: Ankit. Checks logged (date/time, link status, action taken) in one place.
- [ ] Manual visits twice daily (morning/evening IST) to the submitted dashboard URL: confirm it loads or wakes correctly, defaults still reconcile.
- [ ] Sparse daily health check for hard failures only (404 / 5xx / private): detection and alerting, **not** keep-alive gaming. No automated pinging to defeat hibernation, no empty commits, no undocumented resume endpoints — terms risk and dishonest traffic.
- [ ] Fallback ready: static snapshot of key views in the report PDF; if a fallback mirror exists, it is labelled, its equivalence checklist is dated, and it is unlinked if it cannot be verified.
- [ ] Incident playbook: if the link is down → check deploy branch/app status → redeploy the frozen version (no opportunistic "improvements") → re-verify logged-out + mobile + defaults → log the incident and duration.
- [ ] No changes to repo visibility, description, deploy branch or dashboard data during the stewardship window without Ankit's approval and a log entry.
- [ ] After 31 Jan (or the portal-confirmed date): stewardship ends only on Ankit's say-so; archive the check log with the build records.

## 6. Walkthrough readiness (before submit, not after)

- [ ] Mock walkthrough passed: cleaning decision, margin computation, experiment could-be-wrong, what-broke story, where AI helped/was not used — each within time, without notes.
- [ ] Live trace drills (§6 of `docs/walkthrough_defence.md`) completed at the pass bar.
- [ ] Every `[ANKIT: reproduce/own]` item actually reproduced by Ankit; markers removed only after reproduction.
