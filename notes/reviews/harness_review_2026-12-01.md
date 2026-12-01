# Harness review, 2026-12-01

A read-only review of the research harness at commit `854fe39`: the literature pipeline, the gate
tools and CI, the agent definitions, the process documents, and the A1 and B0 experiment harnesses.
No code was changed and no game, GPU job or network fetch was run. Open items are tracked in
[TODO.md](../../TODO.md#open-harness-review-2026-12-01).

**Result.** One bug blocks the B0 freeze (H1). Three more sit in front of the A1 and B0 freezes
(H2 to H4). Three gaps weaken the `[VERIFIED-AT-SOURCE]` guarantee of the literature pipeline (H5 to
H7). Three are process gaps (H8 to H10). Four lower-ranked items were reported by a subagent and
checked against the code (H11 to H14). Both registrations are still drafts, so every item can be
fixed before a freeze without an amendment.

## Process

How the review was done, so it can be repeated or audited.

1. **Scope.** Everything that enforces or records a discipline gate: `pipeline/research/`,
   `tools/`, `.github/workflows/ci.yml`, `.pre-commit-config.yaml`, `.claude/agents/`,
   [OPERATIONS.md](../../OPERATIONS.md), [research/README.md](../../research/README.md), the
   experiment templates, and the A1 and B0 harnesses with their registrations and tests.
2. **Main loop read.** The pipeline (`fetch.py`, `verify.py`, `render.py`, `run.py`), both gate
   tools, CI, pre-commit, the four agent definitions and the process documents were read in full.
3. **Subagent read.** One Sonnet subagent read the A1 and B0 harnesses against the hard discipline
   gates, with the two pre-run adversary reports as the list of what not to repeat. It was asked
   for at most 8 findings, each with file, line and a verbatim quote. It ran nothing.
4. **Confirmation.** Every subagent finding kept here was checked by opening the cited lines in
   the main loop. H1 to H4 and H11 to H14 are confirmed on that basis. Nothing was confirmed by
   running the harness: H1 in particular is read from the code, not observed on pilot output,
   because no pilot has run.
5. **Audit script.** The pipeline findings H6 and H7 were measured with a read-only script,
   [harness_review_2026-12-01_audit.py](_evidence/harness_review_2026-12-01_audit.py); its output
   is [harness_review_2026-12-01_audit.txt](_evidence/harness_review_2026-12-01_audit.txt). It
   compares each claims file with the local cache, the latest tracked run record, the question
   file and the rendered page.
6. **Not done.** The test suite was not run as part of the review itself (the gate was run after
   this note was written, see the end). No adversary pass was made on this note. The two
   registrations and `tests/test_a1_harness.py` were read only at the cited lines. The vendored
   JaxMARL trainers, the bots and the runner scripts were not reviewed.

## Findings: experiment harnesses

### H1. B0 pilot evidence can never pass the freeze gate (blocks the freeze)

`pilot_plan` gives the repeat run the role `C3_repeat`
([b0_logic.py:108](../../experiments/b/b0_logic.py#L108)) and `pilot` writes that role as the
first token of the evidence line
([b0_smax_ippo_vs_mappo.py:425](../../experiments/b/b0_smax_ippo_vs_mappo.py#L425)). `parse_pilot`
only accepts lines starting `P0` or `C3` ([b0_logic.py:453](../../experiments/b/b0_logic.py#L453)),
so `pilot_problems` would report "does not have exactly 1 C3 line" on real pilot output. The test
passes because its fixture writes a `C3` line by hand
([test_b0_logic.py:213](../../tests/test_b0_logic.py#L213)). The gate fails closed, so no false
result can come of it, but `--full` would refuse a genuine pilot, and the tempting workaround is a
hand edit of the evidence file.

Fix: one role name in both places, and a test that feeds `pilot_line` output for every
`pilot_plan` role into `pilot_problems`.

### H2. B0 kill criterion K2 in code differs from the registration

The registration says K2 fires when neither method beats the random policy on 2s3z
([b0_smax_ippo_vs_mappo.md:178](../../experiments/b/b0_smax_ippo_vs_mappo.md)). The code fires
when both methods are at or below random on more than half of the 14 scenarios
([b0_logic.py:321](../../experiments/b/b0_logic.py#L321)). The registration is the authority, so
the code should change, unless the 14-scenario rule is preferred, in which case the draft is
reworded before freeze.

### H3. A1 `--full` accepts a failed determinism check

`full` only tests that the determinism file exists
([a1_macro_vs_builtin.py:604](../../experiments/a/a1_macro_vs_builtin.py#L604)). `determinism`
writes that file before it returns exit code 4 for a run that did not reproduce
([line 594](../../experiments/a/a1_macro_vs_builtin.py#L594)). The file is not read back and its
commit is not checked, so a failed or stale D0 satisfies the gate.

Fix: read the file, require `reproducible: True`, and require it to name the freeze commit.

### H4. Neither freeze gate protects the registration text

B0 treats every `.md` change since the freeze commit as ignorable
([b0_logic.py:390](../../experiments/b/b0_logic.py#L390)). A1 diffs only `bots/` and the harness
file ([a1_macro_vs_builtin.py:414](../../experiments/a/a1_macro_vs_builtin.py#L414)). Kill
criteria, margins or the pools could be edited after the freeze and the harness would run against
the new text. The dossier does have to change after the freeze (the freeze line itself, status,
results), so a blanket diff cannot work.

Fix: hash the registered sections (question through kill criteria) at freeze, record the hash on
the freeze line, and have `--full` recompute it. Dated amendments go below a marker outside the
hashed span.

## Findings: literature pipeline

### H5. An entailment verdict is not tied to the claim it judged

`verify` carries a stored `entailed` value forward unchanged
([verify.py:97](../../pipeline/research/verify.py#L97)), and `render` trusts the stored `verified`
flag instead of recomputing it ([render.py:83](../../pipeline/research/render.py#L83)). If a claim
or quote is edited after the check and the agent forgets to set `entailed: unchecked`, the old
"yes" still renders. If `render` runs without a fresh `verify`, a stale `verified: true` renders
too. Both rules exist only as instructions in the repair brief.

Fix: stamp each verdict with a hash of (claim, value, unit, doc id, quote); `verify` resets a
verdict whose hash no longer matches; `render` recomputes the local checks (doc, quote, tier)
itself.

### H6. The cache is not pinned to anything tracked

`data/research.sqlite` is gitignored, and `add` and `supp:` change documents without writing a
run record. Measured: of 31 cited documents, 13 have a cache sha256 that differs from the latest
tracked run record and 2 are absent from it
([audit output](_evidence/harness_review_2026-12-01_audit.txt)). The cause is benign: 12 were
recorded as abstracts and later upgraded to full text with `add`, and one is the Nature paper
after its supplement was appended. Every verified quote still matches the current cache. But
`[VERIFIED-AT-SOURCE]` can only be reproduced on this machine, CI cannot check a single quote,
and arXiv PDFs are fetched without a version
([fetch.py:652](../../pipeline/research/fetch.py#L652)), so a re-fetch after a lost cache may
return different text.

Fix: `add`, `supp:` and `verify` write a tracked manifest per slug (doc id, sha256, text kind,
tier, arXiv version, fetch time); `verify` stamps each claim with the sha256 it matched against
and fails when the cache no longer matches the manifest.

### H7. `tiers_allowed` is printed but never enforced

The field appears only in the rendered header
([render.py:111](../../pipeline/research/render.py#L111)); `verify` never loads the question
file. Live case: [sc2-full-game-builtin](../../docs/research/sc2-full-game-builtin.md) states
"Tiers allowed: primary, book, preprint" and renders three claims (c51, c52, c53) from a grey web
source. The claims themselves follow the grey rule ("reported by"); the page header is what is
wrong.

Fix: `verify` fails a claim whose doc tier is not in `tiers_allowed`, and the question file for
`sc2-full-game-builtin` gets `grey` added as a dated amendment (or the three claims go).

## Findings: process

### H8. The surveyor agent cannot run the pipeline

The surveyor's tools are Read, Grep, Glob, Write, Edit, WebFetch and WebSearch
([surveyor.md](../../.claude/agents/surveyor.md)): no Bash. Its first task is to follow
[research/README.md](../../research/README.md), which is entirely CLI commands. It does have
WebFetch, the route the pipeline exists to replace. The four questions so far were run by
general-purpose agents.

Fix: give the surveyor Bash, and say in its brief that WebFetch is for sweeps of code and
releases, not for literature claims.

### H9. Two gates have no mechanical check

- Gate 11 (adversary before banking): nothing checks that a LEARNINGS entry links an adversary
  report with a PASS verdict. LEARNINGS is empty, so the check is cheap to add before entry #1.
- "Never hand-edit a rendered page": nothing compares a page with its claims file. All four
  pages match today (page claim ids equal the renderable set in every case). A cache-free
  comparison of claim ids and counts could run in CI.

### H10. The frameless-window guard contradicts the work done

[OPERATIONS.md](../../OPERATIONS.md) says only standing lanes run when no frame is registered.
[PHASE_STATE.md](../../PHASE_STATE.md) says the guard is in force and [TODO.md](../../TODO.md)
lists A1 and B0 as candidate frames, not registered, yet four literature questions and two
harnesses were built. Either a setup frame is registered (Owen's call) or the guard is reworded
to allow sweeps and pre-registration drafting.

## Lower-ranked items (subagent, lines checked in the main loop)

- **H11. A1 has no harness path for the registered restart.** The registration says a restart
  replays the affected level in full with the same seeds, as a manual, logged step
  ([a1_macro_vs_builtin.md:116](../../experiments/a/a1_macro_vs_builtin.md)). The harness has
  only `--quick`, `--full` and `--determinism`, and `--full` refuses when the results file exists
  ([line 607](../../experiments/a/a1_macro_vs_builtin.py#L607)), so the only restart it can do is
  the whole batch. The number of restarts is not bounded or recorded by code.
- **H12. B0 frozen provenance is checked for format only.** `FROZEN_FIELDS`
  ([b0_logic.py:364](../../experiments/b/b0_logic.py#L364)) requires a 64-hex pip freeze hash and
  a date, but nothing computes the hash or compares it with the live environment. `gpu_gate`
  accepts any `--mem-fraction` in (0, 1]
  ([b0_smax_ippo_vs_mappo.py:394](../../experiments/b/b0_smax_ippo_vs_mappo.py#L394)), not the
  frozen value.
- **H13. B0 result rows differ from the registration.** The registration lists a `restarts`
  column ([line 200](../../experiments/b/b0_smax_ippo_vs_mappo.md)); `RESULT_COLUMNS` has none
  ([b0_logic.py:61](../../experiments/b/b0_logic.py#L61)), and restarts go only to the restart
  log. `full` writes the freeze commit into every row
  ([line 490](../../experiments/b/b0_smax_ippo_vs_mappo.py#L490)), not the HEAD that ran, so
  `resume_problems` cannot see a changed HEAD.
- **H14. B0 determinism (C3) gates nothing.** The repeat comparison is appended to the evidence
  line as `repeats=exactly` or `approximately`
  ([line 441](../../experiments/b/b0_smax_ippo_vs_mappo.py#L441)) and `pilot_problems` does not
  read it. The registration only asks for it to be reported, so this is a weak gate, not a
  violation.

## Checked and clean

- Crash and draw accounting: A1 `tally` and `level_interval`, and B0 `score_matrix` and
  `validate_row`, keep crashes in the denominator (subagent read, not rechecked).
- Wilson interval, stratified bootstrap and IQM (subagent read, not rechecked).
- Quote matching fails closed: a missing doc, a quote not in the cached text, or a DOI that does
  not resolve all fail the claim ([verify.py:68](../../pipeline/research/verify.py#L68)).
- No cited doc is missing from the cache, no verified quote has drifted from it, and no claims
  file has duplicate ids ([audit output](_evidence/harness_review_2026-12-01_audit.txt)).
- The style gate reads tracked and untracked files and CI runs the same three jobs as the local
  gate.

## Limits of this review

It is one reviewer's read plus one subagent, with no independent adversary pass, and nothing was
executed except the audit script. The experiment findings are static readings of code that has
never run against a game or a GPU. Treat H1 to H4 as confirmed defects in the code as written,
and the suggested fixes as proposals.

Gate after writing this note (`uv run python tools/run_all_checks.py`, 2026-12-01): ruff, pytest
and style all passing, 3/3. The note, the audit script and the TODO and PHASE_STATE entries are
the only changes.

## Fixes (2026-12-01, branch `harness-review-fixes`)

H1 to H9 were fixed the same day. The findings above are left as written; this section records
what changed, and one correction to the review itself.

**Correction to H3.** The finding said `--full` "accepts a failed determinism check". That
overstated it. The A1 registration (control D0) says a D0 that differs is reported, with seeds
then treated as labels; it is not a refusal. The real defect was narrower: the file was never
read, so a D0 where a game crashed, or one recorded from different code, satisfied the gate. The
fix follows the registration, not the finding.

| Id | Fix | Tests |
|---|---|---|
| H1 | One role name, `C3`, in the plan, the writer and the parser. | A round trip from `pilot_plan` through `pilot_line` to `pilot_problems`; the fixture is built the same way. |
| H2 | K2 fires when both methods' means on 2s3z are at or below the random control on 2s3z; a missing 2s3z control row raises. | True, false, exactly-at-random and missing-row cases. |
| H3 | `--full` reads the D0 file: both games must have finished (`completed: True`), with one `reproducible:` outcome, at a commit whose `bots/` and harness equal the freeze commit's. `reproducible: False` is accepted. | `test_determinism_gate`, and the `--quick` self-check. |
| H4 | The text from the first `## ` heading to `## Post-freeze record` is hashed; the header records it; `--registration-hash` prints it; `--full` refuses on a mismatch. The freeze checklists moved below the heading, so ticking them off does not break the hash. | Stability under line endings and trailing spaces, change on any edit in the span, no change from the header or the post-freeze part, refusals. |
| H5 | `verify` stamps each verdict with `entailed_for` and resets a verdict whose claim or quote changed. `render` recomputes the local checks and refuses on any stale claim. | Reset on edit, no reset on re-wrapping, four `render` refusals. |
| H6 | `verify` writes a tracked `research/runs/<slug>/cited-docs.json`; `render` refuses when the cache differs from it. New arXiv full texts are fetched at a named version and the stored URL carries it. | Manifest contents, change note, version pin. |
| H7 | `verify` fails a claim whose doc tier is not in `tiers_allowed`, and stops if the question file or the list is missing. `sc2-full-game-builtin` gained `grey` as a dated amendment. | Enforcement and both fail-closed cases. |
| H8 | The surveyor has Bash, and its brief says a claim about a paper comes from the cache. | None (agent definition). |
| H9 | New [check_records.py](../../tools/check_records.py) in the gate and CI: a LEARNINGS entry needs a linked, passing, non-pre-run adversary report and gap-free numbering; a rendered page must match its sha256 footer and show exactly the verified and entailed claims. | [test_records.py](../../tests/test_records.py). |

All four claims files were re-verified (258 claims, 0 failed, no verdict reset) and all four pages
re-rendered. The only page changes are the sha256 footer and, for `sc2-full-game-builtin`, the
tiers and amendment lines in the header.

**What is still not verified.**

- No fix has run against a game, a GPU or WSL. B0 `--quick` (WSL, with `rliable`) was not re-run
  after the changes to `b0_logic.py`; A1 `--quick` passes.
- The arXiv version pin is tested with a stubbed API response, not against arXiv. The 30 cited
  arXiv and DOI documents cached before this change keep an unversioned URL; only their sha256
  and fetch time are pinned.
- The registration hash catches an edit that leaves the recorded hash alone. An edit that also
  replaces the hash is visible only in git history, which adversary check A3 reads.
- A verdict is tied to its claim from the first `verify` after it is set. An edit made between
  the verdict and that run is not caught, so the README tells checkers to run `verify` at once.
- H1 to H4 were written by a subagent to a design fixed in the main loop. Its harness diffs for A1
  and B0 were read there line by line; its test changes were run, not read in full.
- H10 is open (Owen's call).

Gate after the fixes (2026-12-01): ruff, pytest (119 tests), style and records all passing, 4/4.

## Fixes, second round: H11 to H14 (2026-12-01, same branch)

**Correction to H12.** The finding listed the memory fraction as unchecked provenance. The B0
registration says the fraction is given on the command line and recorded per run because it
limits memory, not results. It is not a frozen value, so nothing was missing; only the refusal
text in `gpu_gate`, which called it a registered value, was wrong and is reworded.

| Id | Fix | Tests |
|---|---|---|
| H11 | A1 `--full --restart`: a pure `restart_split` keeps every complete stage (C1, C1b, each level) of the partial file and names the affected one, which is replayed in full with the same seeds. The partial file moves to `_evidence/a1_partial_<n>.csv`, each restart is logged, and the final line prints the count. Refused when a row does not match the plan, a kept control is void, the batch is already finished, or kept rows disagree with the current run on versions or code. | Stage-boundary cases, every refusal, a mocked end-to-end restart, refusals that move nothing, two `--quick` checks. |
| H12 | The frozen "`uv pip freeze` hash" became an environment hash the harness recomputes: sha256 of the sorted `name==version` list of every installed distribution, printed by `--env-hash`. `--full` refuses when the live hash differs from the frozen one. | Ordering, normalisation, mismatch, the registered wording. |
| H13 | Result rows gained `restarts` (0 to 2) and `head_commit` (the HEAD that ran); `commit` stays the freeze commit, which identifies the frozen code. `validate_row` checks both. | Row validation; the `--quick` synthetic row now asserts it has exactly the result columns. |
| H14 | `pilot()` always writes `repeats=exactly`, `approximately` or `not_compared` on the C3 line, and the freeze gate refuses unless the comparison ran. An exact repeat is still not required. | The three values, a missing field, the H1 round trip. |

Both registrations were reworded to match (drafts, so no amendment): the A1 stopping rule and
modes, and the B0 frozen values, modes and freeze step.

**Still not verified, in addition to the list above.** The A1 restart path was exercised with
a mocked game loop, never with StarCraft II. B0 `--quick` was edited (new columns, new
self-checks); it was then run in the WSL venv on CPU only (2026-12-01) and passed every check, with
output identical to the tracked [b0_quick.txt](../../experiments/b/_evidence/b0_quick.txt). The
environment hash was computed only in the Windows environment, as a smoke test of the flag.
The subagent's harness diffs were read line by line in the main loop; its tests were run, not
read in full. `resume_problems` still compares `commit` only, which is the frozen code
identity; `head_commit` is recorded, not gated.

Gate after the second round (2026-12-01): ruff, pytest (140 tests), style and records all
passing, 4/4.

## Fixes, third round: PR review findings (2026-12-01, same branch)

A review of pull request 2 reproduced eleven defects in the first two rounds of fixes, offline,
and found one error in this note. All twelve are addressed. They are listed here by the fix they
correct, because every one was a gap in work this note had called fixed.

**Correction to this note.** The first round said 238 claims were re-verified. The four claims
files hold 83, 35, 48 and 92 claims: 258. The count above is corrected.

| Corrects | Defect found by the review | Fix | Tests |
|---|---|---|---|
| H11 | `--full --restart` moved the active results file before the log was written. A failure there left no active file, and the next restart refused. | The log is opened first, the partial file is copied (not moved) to `_evidence/`, the kept rows are staged and swapped in atomically, then the log line is written. A retry reuses the archive a failed attempt left. A file with other columns is refused. | A failed log and a failed swap, each followed by a retry that keeps the same stages. |
| H2 | A 2s3z random control that crashed (zero episodes, win rate 0) was used as the K2 baseline. | A control counts only with flag `ok` and the registered 1,024 episodes; otherwise K2 raises, and other scenarios' failed controls are reported in `c1_failed`, not used as a floor. | A crashed control, a short control, a failed control elsewhere. |
| H14 | `pilot()` wrote `repeats=not_compared` and still exited 0. | `pilot()` runs the freeze gate's own validator on the evidence it wrote and exits 1 on any problem. | A mocked pilot with a passing and a crashed C3. |
| H5 | A repaired claim kept its old verdict fingerprint, so the re-checker's new verdict was reset. | The README and the repair and check briefs now require `verify` after a repair and before a re-check; the `RESET` message names this cause. | The repair round with and without that `verify`. |
| H6 | `verify` on a checkout without the cache replaced the tracked pins with nothing. | A cited document missing from the cache keeps its last recorded pin. | Empty cache, then a changed refetch that is noticed. |
| H6 | A fetch for another question could lift a shared document from preprint to primary; `render` then cited the journal against a manifest that still said preprint. | `render` compares the tier with the manifest as well as the hash. | A tier lifted after `verify`. |
| H9 | A claim corrected and approved again under the same id passed the gate against the old page. | Each page records a digest of the ids and verdict fingerprints of the claims it shows; the gate recomputes it from the claims file. | The 10 trials to 12 trials case. |
| H9 | A LEARNINGS entry for B0 passed with a link to a passing A1 report. | The entry heading must name its id as `(id, date)` and the report must be for that id. | A B0 entry with an A1 report; `a1` against `a10`. |
| H9 | Claim ids were read from any line ending in parentheses, so an open question ending "(control)" failed the gate. | Ids are no longer scraped from the page; the digest replaces the comparison. | An open question ending in "(control)". |
| H9 | "PASS (8/8 checks passed)." was rejected for its slash. | The leading verdict token is parsed; only the unfilled template list is rejected. | Fractions, paths, and FAIL in the explanation. |

**H15, from a second review of the research design.** The B0 registration registers an effect size
D (the mean over scenarios of MAPPO mean win rate minus IPPO mean win rate, with a stratified
bootstrap interval) and a reading against a 0.05 margin. `summarise` did not compute either. It
now returns `d_mappo_minus_ippo` and `reading` (`meaningful_difference`, `practically_equivalent`
or `small_or_uncertain`), with tests. The same review made three design suggestions that are
Owen's to decide; they are in [TODO.md](../../TODO.md) and nothing was changed for them.

**What this round says about the first two.** The gates added there were tested on their intended
path and not on failure in the middle of a step, on a missing cache, or on a second question
sharing a document. Treat any gate in this note as tested only for the cases its tests name.

Still not verified: as listed above. Nothing has run against StarCraft II or a GPU.

Gate after the third round (2026-12-01): ruff, pytest (154 tests), style and records
all passing, 4/4. B0 `--quick` was run again in the WSL venv on CPU only and passed.

## Fixes, fourth round: follow-up review (2026-12-01, same branch)

The follow-up review confirmed the eleven third-round fixes and found four more defects, three
of them in those fixes.

| Corrects | Defect found | Fix | Tests |
|---|---|---|---|
| H2, round 3 | The measured-control check ran only in `summarise`, after all 280 training runs; a resume skipped every saved row and failed again. | `--full` checks the saved 2s3z control right after C1 and stops before any training run, on a fresh run and on a resume. The registration says so under "Modes". | A mocked batch with a failed 2s3z control: 14 controls run, 0 training runs, twice. |
| H11, round 3 | A log write that failed after the swap left the kept rows active; the retry archived and logged those, so the only archive holding the discarded rows was not in the log. | A pending record (the log line and both file hashes) is written before the swap and removed after the log line. A retry that finds the swapped file finishes that same entry and archives nothing new. | A log failure after the swap; a pending record that matches nothing is refused. |
| H9, round 3 | `PASS_WITH_FIXES / FAIL` and `PASS / FAIL` passed as verdicts. | A second verdict straight after the first (`/`, `|` or "or", with or without emphasis marks) is a report that has not chosen. | Six undecided forms; `PASS (8/8 checks passed).` still passes. |
| H11 | A run that stopped before writing the CSV header left an empty file that neither `--full` nor `--full --restart` would accept. | An empty results file holds no games: both modes start the batch from C1, with a note, and archive nothing. | Both modes on a zero-byte file. |

Gate after the fourth round (2026-12-01): ruff, pytest (160 tests), style and records all passing,
4/4. B0 `--quick` was run again in the WSL venv on CPU only and passed.

## Fixes, fifth round: third review, and the design decisions (2026-12-01, same branch)

The third review confirmed the fourth-round fixes and held the merge for one more A1 recovery
defect, with a second, nonblocking one beside it.

| Corrects | Defect found | Fix | Tests |
|---|---|---|---|
| H11, round 4 | Any error reading the pending record was treated as "no record". A transient permission error on an intact record made the retry delete it and log a new archive of the five kept rows, losing the link to the seven original rows. | Only a missing file, or one whose JSON is incomplete (the write before the swap was interrupted), counts as absence. Any other read error stops the restart and leaves the record alone. | A locked read after the swap, then a clean retry that logs archive 1 and seven rows once. |
| H11, round 4 | A log write that got part of the entry onto disk before failing left a torn line; the retry appended the full line to it. | The pending record stores where in the log the entry starts. The retry cuts the log back to that point and writes the whole entry. The log is now written as bytes. | A prefix written before the error; the log ends as the earlier entry plus exactly the saved line. |

**Design decisions.** Owen's review decided the three proposals in
[design_proposals_2026-12-01.md](design_proposals_2026-12-01.md), which records each decision and
what was applied: per-map reporting in A1 (approved; registration paragraph, `per_map_table` and
`format_per_map`), a decision rule for B0 (revised so that the sign of D picks the trainer, only
when the pipeline is fit; registration section "What the result decides", `decide` in the
summary), and the A2 and B1 direction (approved; TODO reworded). The B0 case the review built,
where MAPPO has a probability of improvement of 0.80 and a mean win rate 13 points below IPPO's,
is a test.

Gate after the fifth round (2026-12-01): ruff, pytest (166 tests), style and records all passing,
4/4. A1 `--quick` passes; B0 `--quick` was run again in the WSL venv on CPU only and passed.

## Merged (2026-12-01)

All five rounds were merged to `main` in pull request 2 (merge commit `0cf6011`) after a
fourth review found only two documentation points, both fixed before the merge. The branch
named in the headings above no longer exists. Open from this review: H10.
