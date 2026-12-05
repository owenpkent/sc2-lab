# Research workflow

Agents read and extract claims. Scripts fetch, verify and render. An agent may only cite a document that is in the cache, and every claim carries an exact quote from the cached text.

The procedure and the failure-mode list are adapted from the author's synapse repo. Nothing here is specific to one subject. To run a new question, copy `research/questions/TEMPLATE.yaml`, change the seeds, and work through the steps. The agent briefs in [Briefs](#briefs) are templates: fill in the slug and the subject and send them as they stand.

This is the literature layer. It feeds the prior-art sweep in [../docs/prior-art.md](../docs/prior-art.md) and the citation discipline in [../CLAUDE.md](../CLAUDE.md). A rendered claim counts as `[VERIFIED-AT-SOURCE]`: the quote was checked against the cached source text, and a second agent judged that it supports the claim.

All commands run from the repo root: `uv run python -X utf8 pipeline/research/run.py <command>`. `-X utf8` stops a Greek letter or minus sign in a cached text from crashing the Windows console.

Commands: `fetch`, `add`, `show <doc_id> [--find TERM] [--context N] [--width N]`, `find-all TERM [--slug SLUG] [--limit N]`, `verify`, `render`, `status`.

## Steps

1. **Question.** Copy `research/questions/TEMPLATE.yaml`. Set `slug`, `title`, `question`, `scope` (in, out), `tiers_allowed`, `exclusions` and `seeds`. A seed is `{source, query, max_docs}` with source one of `arxiv`, `openalex`, `semanticscholar`, `crossref`. Free words in an arXiv query are ANDed; use `all:"exact phrase"`, `ti:`, `abs:` or `au:` for precision. Put `arxiv` seeds first: when the same paper arrives twice, the first copy wins unless a later copy has more text (full text over abstract over metadata). A later full-text copy replaces the stored row and `fetch` or `add` prints a warning naming the old id; repoint any claims citing it, since `verify` fails on them until you do. A later copy with a better tier (a venue found for an arXiv paper) lifts the stored tier.
2. **Fetch.** `fetch research/questions/<slug>.yaml`. Fills the `research_docs` table in `data/research.sqlite`, writes `research/runs/<slug>/<date>.json` (queries, counts, doc ids, hashes) and `research/runs/<slug>/reading-list.md`. It prints a flushed `seed i/n` line as each seed finishes and rewrites the run record after every seed, so an interrupted fetch still leaves a usable log with `complete: false`. A failed seed (for example a persistent 429 from Semantic Scholar) is recorded with its error and the fetch carries on. Requests are rate limited per host and run one at a time, so start a long fetch in the background and use `status <slug>` to see how far it got.
3. **Read (agent).** Open the reading list. Use `show <doc_id> --find TERM --context 1 --width 300` to read only the text around each match. `--width` is the window in characters centred on each match (overlapping windows in one paragraph are merged) and `--context` adds neighbouring paragraphs. To learn which cached documents mention a term, run `find-all TERM [--slug SLUG] [--limit N]`: one line per document (id, tier, kind, title, match count, snippet), most matches first. Never dump whole papers. Found a paper yourself? `add <slug> arxiv:<id>` (stores the PDF full text of the current version, and the stored URL names that version), `add <slug> doi:<doi>`, `add <slug> <URL>` (stored as grey), or `add <slug> pdf:<path> --as doi:<doi>` for a PDF you hold locally (see [Local PDFs](#local-pdfs)). Then cite it.
4. **Extract (agent).** Write `research/claims/<slug>.yaml`:

   ```yaml
   slug: <slug>
   open_questions: [what is still unsourced]
   claims:
     - id: c1
       section: League structure
       claim: one plain-language statement
       value: 3              # optional, numbers only here
       unit: agent roles     # optional
       doc_id: arxiv:1234.56789
       quote: exact words copied from the cached text
       entailed: unchecked
   ```

5. **Verify.** `verify <slug>`. Checks per claim: the doc is cached; the quote is in the stored text (whitespace, case, dashes and quotes normalised); a stored DOI resolves via Crossref to a matching title and year (arXiv-only docs have no DOI check); the tier rule holds, and the doc's tier is in the question's `tiers_allowed` (a missing question file or an empty list stops `verify` before it checks anything). Results are written back as `checks` and `verified`. Exit code is nonzero if any claim fails. Fix the claim or fetch a better source, then re-run. `verify` also keeps two records. It stamps each `yes` or `no` verdict with `entailed_for`, a fingerprint of the claim, value, unit, doc id and quote; when a later run finds the fingerprint no longer matches, the verdict goes back to `unchecked` and a `RESET` line names the claim. And it writes `research/runs/<slug>/cited-docs.json` (tracked): the sha256, text kind, tier, fetch time and URL of every cited document as it was matched, with a `NOTE` line when a cached text has changed since the last run. A cited document that is not in the cache (a fresh checkout) keeps its last recorded pin. Never write `entailed_for` by hand.
6. **Entailment (a different agent).** A second agent reads each quote and decides whether the claim follows from it, then sets `entailed: "yes"` or `"no"` and leaves a `note` saying why for each "no". Re-run `verify` straight away, before anything else touches the file: that run is what ties each verdict to the text it judged. Only `verified` and `entailed: "yes"` claims render as facts. The checker must not be the agent that wrote the claims: an agent handed its own work waves it through, because it reads the quote with the claim already in mind and fills the gaps without noticing. Every quote in a claims file is a real passage from a real paper, so the mechanical checks pass; this step is where over-reach is caught. Brief the checker to be sceptical rather than confirmatory, and give it the specific faults listed below.
7. **Repair.** Send the rejected claims back, with the checker's notes. Often the source does support the claim and the fix is a wider quote, not a changed claim. Where no single passage carries it, narrow the claim and move the dropped part to `open_questions`; where nothing supports it, delete it and record the gap. Never keep a claim alive by making it vacuous. Set `entailed: unchecked` on everything touched, then run `verify <slug>` before the claims go to the next agent. That run fixes mechanical failures and clears the old verdict's fingerprint from each repaired claim. Without it, the re-checker's new verdict would be read as an old verdict on changed text and reset to `unchecked` (a `RESET` line says so). `verify` also resets any verdict whose claim or quote changed, so a forgotten `unchecked` does not survive.
8. **Re-check (a third agent).** Judge the repairs on their merits, because a quote widened until it merely surrounds the claim is still a failure. Stop after this round: delete anything still failing and record it as an open question.
9. **Render.** `render <slug>` writes `docs/research/<slug>.md`. Never hand-edit it: the last line records the sha256 of the page above it, and the gate (`tools/check_records.py`) fails a page that no longer matches, or that shows a different set of claims from its claims file. `render` recomputes the local checks itself and refuses, naming the claims, if any claim marked verified and entailed was edited since its verdict, no longer matches the cached text or the allowed tiers, or cites a document whose cached text or tier differs from `cited-docs.json`; run `verify` first. The page also records a digest of the ids and verdict fingerprints of the claims it shows, and the gate recomputes that digest from the claims file, so a claim corrected under the same id fails until the page is rendered again. The page shows only verified and entailed claims, grouped by section with source links, states how many claims were excluded, and ends with the open questions. Claims from preprints carry a visible preprint label. `status <slug>` shows counts of docs, claims, verified and entailed, and whether the last fetch finished.

Budget three rounds of agent work per question, not one. Expect a repair round: a first pass of claims routinely loses a meaningful share at the entailment step, and naming the failure modes in the extraction brief reduces that share without removing it.

## Runs so far

**alphastar-league (2026-11-30).** 20 documents cached (7 full text). 53 claims extracted; 12 failed
entailment on first pass (23 per cent), mostly unstated specifics (an abbreviation expanded outside
the quote, a unit, a descriptor) and quotes stopping short of their subject. The orchestrator sent
two more back: one stated a step count garbled by the PDF text layer, one leaned on context just
outside its quote. Repair widened 11 quotes, narrowed 2 claims and deleted 1 out-of-scope claim; the
re-check passed all 13 repairs and agreed with all 12 of a random audit of first-pass "yes" verdicts.
52 claims render. Both checkers first tried to set verdicts with one bulk edit; auto mode blocked it
and each then judged claim by claim. Expect that, and keep the audit of a sample of "yes" verdicts in
the re-check brief. Semantic Scholar refused every request (HTTP 429) without an API key.

**Semantic Scholar addition (2026-12-01).** With the key, both questions were re-fetched (seeds added
to `smac-testbeds` as a dated amendment). 18 documents were new to the run records; 14 were out of
scope, 2 already cited, and 2 abstract-only papers gave 6 claims (Huang et al. 2023 on an
opponent-aware league, Li 2025 on a SMAC meta-analysis). The checker passed all 6; the orchestrator
sent back 2 for a phrase outside the quote, both narrowed and passed on re-check, which also agreed
with 4 audited passes. 55 and 54 claims render. Occasional 429s still arrive with a key, and the
backoff in `get` absorbs them.

**Full text of the two new papers (2026-12-01).** Neither had an arXiv copy, so their open-access
PDFs were added with `add pdf: --as doi:` and the abstract claims repointed to the DOI ids. 22 new
claims (11 each). The checker failed 6 (1 of 11 Huang, 5 of 11 Li), all a term or antecedent just
outside the quote; the orchestrator sent back 4 more (a system name not in the quote or title, an
ambiguous "AlphaStar" that was the authors' own 10-day run, an unstated "win-rate", a table label
from the caption). All were repaired by widening or narrowing and passed re-check, which agreed with
6 audited passes. 66 and 65 claims render. Most table numbers were too garbled to quote.

**Second addition and two new questions (2026-12-01).** `smac-testbeds` gained SMAClite, MAPPO, SMAC+,
HLSMAC and StarCraft+ (27 claims); `sc2-full-game-builtin` (50 claims) and `marl-evaluation` (37)
were new. Full texts were cached by the orchestrator before extraction so the three extractors ran
in parallel without touching the network. First-pass rejections: 3 of 27, 8 of 50 and 1 of 37,
plus 7 orchestrator send-backs (a gloss outside the quote, a game count the paper contradicts, a
cited year differing from the quote). The re-check failed 4 of 17 repairs and disagreed with 2 of 8
audited passes, all for a subject (SMAC, TStarBot1, TStarBot2) named only outside the quote; those 6
were deleted and recorded as open questions. 92, 45 and 35 claims render. The checker for
`marl-evaluation` passed 36 of 37 on first pass, and the re-check still found two faults, so a high
first-pass rate is a reason to audit more, not less.

**AlphaStar pseudocode (2026-12-01).** The Nature Supplementary Data ZIP was unpacked in a scratch
folder; its four pseudocode files and the detailed architecture text were appended to the Nature doc
with the new `supp:` source, and the replays were discarded. 18 claims; the checker failed 17, all
for one fault: a class or function named in the claim (MainPlayer, MainExploiter, loss_function)
that the mid-function quote did not show. Repair widened 11 quotes to start at the class or def line,
narrowed 4 claims to the method the quote names, and merged one duplicate. The re-check passed all
16. 83 claims render. For code, brief the extractor to start every quote at the enclosing def or
class line.

**gm-reduced-compute (2026-12-01).** 31 documents cached (9 full text, 5 web pages). The arXiv
API answered HTTP 403 to every request all session, so the eight arXiv seeds returned nothing and
`add arxiv:` could not be used; the papers cited were already cached or came through OpenAlex and
Semantic Scholar. 65 claims extracted; the checker failed 11 (17 per cent), every one a label
outside the quote (seven were a location word such as "in their abstract" or "in a footnote", the
rest a system name or an expansion). Its report said 12; count from the file, not from the
report. The orchestrator sent back 2 more (an antecedent outside the quote, a quote starting
mid-sentence). Repair narrowed 11 claims and widened 2 quotes; the re-check failed 2 of the 13 (a
subject in the sentence before the quote, a comparator the quote never names) and agreed with all
14 audited passes. Those 2 were deleted and recorded as open questions. 63 claims render. The
repair agent removed the stale `entailed_for` lines from the claims it touched with a script;
`verify` would have cleared them anyway and the file state was checked afterwards, but brief the
repair agent to leave that field alone. For the extraction brief: forbid location words ("in
their abstract", "in the appendix") in a claim unless the quote shows them.

**gm-reduced-compute, review round (2026-12-02).** A code review of pull request 5 raised five
points against the page (checkpoint ages, hardware scopes, the one-map conclusion, Ma et al.'s
human matches, human exhibitions of ladder bots). `add arxiv:2312.11865` worked this time and
upgraded Ma et al. to full text (arXiv v3, which has the human-match table); three web pages were
added (AI Arena 2025 tournament, a ProBots Patreon post, and a YouTube page cached as an empty
shell and not cited). The full text no longer holds c17's abstract sentence, so c17 failed
`verify` and was deleted. 12 claims were added and 4 changed; the checker failed 8 of the 16
(50 per cent: details outside the quote again, plus two absences written as claims); repair
widened 3 quotes and narrowed 5 claims; the re-check passed all 8 and agreed with 5 audited
passes. One reviewer pointer did not hold (ROA-Star's appendix gives training hardware only, not
match hardware). 74 claims render. The claims file now lists deleted ids under `removed`, and the
method line reports them (77 extracted, 3 removed, 74 shown). For briefs: put absences ("not
stated", "paywalled") in open questions, never in a claim.

**smac-testbeds (2026-11-30).** 23 documents cached (5 full text). 52 claims; 9 failed entailment
on first pass (17 per cent), again mostly unstated specifics and quotes missing their antecedent.
The orchestrator sent five borderline passes back too. All 14 were repaired by widening or
narrowing; the re-check failed one (an unstated "normalised"), which was deleted, and agreed with
all 12 audited first-pass verdicts. 51 claims render. With the brief forbidding a bulk first try,
neither checker attempted one this run. A JaxMARL speed table was too garbled in the PDF text to
quote, so its numbers stay out of the claims.

**training-vs-execution (2026-12-04).** 39 documents cached (15 full text). The seeds found most
method papers only as abstracts, so the key ones were added as arXiv full text by hand, and
Semantic Scholar answered 429 on the AlphaStar seed. 31 claims; 5 failed entailment on first pass
(16 per cent), each a subject or setting just outside the quote. The orchestrator sent two
borderline passes back too (a paradigm described as background, claimed as "defined"). All seven
were repaired by widening or narrowing; the re-check passed all seven and agreed with three
audited first-pass verdicts. 31 claims rendered at first. The online-adaptation side is thin: no cached
source reports in-game learning by a StarCraft bot, and the AlphaStar Nature paper was first cached as
metadata only.

**training-vs-execution, final state after two review rounds (2026-12-04).** 33 claims, all 33 verified and rendered. Round one (pull request 18) found the AlphaStar full text already in the project (same DOI, same sha256 as the alphastar-league pin), SMAC and JaxMARL tagged preprint where `smac-testbeds` records them as primary, and an adaptation search count given as one paper when the fetcher returned 6 records and stored 1. The Nature text was taken from the project's existing cache (hash checked against the pin) and two AlphaStar claims (c32, c33) were added on its three Battle.net evaluation snapshots and the anonymous, blind match conditions. Five venue seeds (OpenAlex, Crossref, Semantic Scholar) lifted SMAC and JaxMARL from preprint to primary, the tier change the pipeline sets. A separate checker then passed c32 and c33 (`entailed: yes`, fingerprints matching), so the check is complete and none is pending. Round two found the stored venue labels wrong: the pipeline cannot set better ones (no DOI exists for either proceedings version, and the stored venue changes only when a tier is lifted), so the correct details are recorded here and in the page's open questions. SMAC was published at the International Conference on Autonomous Agents and Multiagent Systems (AAMAS 2019), arXiv posting 2019; JaxMARL at NeurIPS 2024 (Datasets and Benchmarks Track), arXiv posting 2023. The page shows the stored labels (Adaptive Agents and Multi-Agents Systems, neural information processing systems) with the arXiv year.

## Tiers

| Tier | What | May carry a numeric `value` |
| --- | --- | --- |
| `primary` | Peer-reviewed journal or conference paper | yes |
| `book` | Book or chapter | yes |
| `preprint` | arXiv with no matched venue | yes, and the page labels it a preprint |
| `grey` | Blogs, web pages, slides, talk transcripts | no, text claims only |

A claim from a `grey` doc must say "reported by". OpenAlex, Semantic Scholar and Crossref set `primary` when they find a journal or conference venue; an arXiv copy found without one is `preprint`. Do not relabel the tier by hand.

## Semantic Scholar key

Without a key, Semantic Scholar shares one rate-limited pool among all keyless users and often
answers HTTP 429. With a free key, put `S2_API_KEY=<key>` in a `.env` file at the repo root
(gitignored), or set it as a user environment variable, which wins if both are set. Never commit
it, never paste it in chat; `fetch` sends it as `x-api-key`. Request one at
https://www.semanticscholar.org/product/api#api-key-form.

## Supplementary files

For a paper's supplementary text (pseudocode, a plain-text appendix): `add <slug> supp:<path> --as <doc id>`, where the doc id is the paper already cached as full text (for example `doi:10.1038/s41586-019-1724-z`). The file is appended to that doc after a `[supplementary file <name>]` line, so a claim quotes it under the paper's own id, tier and DOI. Only the base name is stored; keep the publisher's file name. Appending the same file twice is refused. Unpack archives in a scratch folder and never run code from them. Do not keep replays or other data files from a supplement.

## Local PDFs

For a paper you hold as a file (an author manuscript, say): `add <slug> pdf:<path> --as doi:<doi>` or `--as arxiv:<id>`. The text is extracted with pypdf, one paragraph per line with a `[page N]` line before each page. The doc is stored under the DOI or arXiv id given to `--as`, never under the local path, and the path is not written to any tracked file (run records, reading lists, rendered pages). Keep the PDFs in `research/pdfs/`, which is gitignored. A PDF with no text layer is refused: read page images yourself and keep the notes outside the claims workflow, because `verify` can only check quotes against cached text.

## Rules for agents

- Cite only documents in the cache. No claims from search snippets, memory or guessed DOIs; the verifier cannot check what is not cached.
- The quote must be copied from `show` output, not paraphrased. Keep it short and specific.
- Grey sources support text claims only, and the claim text must say "reported by". Do not mix blog posts or talks in with papers; the tier field keeps them apart.
- One claim per fact. State the condition (map, race, opponent pool, training budget, game version) in the claim.
- Put every gap in `open_questions` rather than softening a claim. Unsourced claims are removed, not hedged.
- No em dashes, including inside a quote: where a source prints one, use a hyphen, which the verifier normalises.
- Quote any YAML list item containing `": "`, in `open_questions`, `exclusions` or `scope`. Unquoted, YAML parses it as a dict: either the file fails to load, or the entry would reach the page as a raw repr. `render` refuses rather than printing one.
- A claim cannot assert what a document does NOT say. An absence needs text outside the quote, so no quote can carry it. Record absences in `open_questions`.
- Name a paper by author and year. Any other label in the claim (a paper title, a named agent, "the large-scale setting") must be in the quote.
- A system name that appears in the cited paper's own title (TStarBot-X, mini-AlphaStar, SCC) identifies the study, like author and year, so it may sit outside the quote. A system named only elsewhere still needs to be in the quote.
- Never state a number the PDF text layer has garbled. Superscripts are lost in extraction, so 10^10 reads as "1010" and 2x10^9 as "2x109". Leave the number out of the claim and record it in `open_questions`.
- `tiers_allowed` in the question file is enforced. To cite a tier it does not list, add the tier there with a dated amendment line; do not relabel the document.
- Checkers set `entailed` one claim at a time. A script that sets "yes" in bulk is a rubber stamp, not a check. A verdict that arrives faster than the claims could be read is not a verdict.
- Run one command at a time. Requests are rate limited per host, and carry no name or email.
- A paper reports its own setup. An abstract states the headline result; the caveats (single map, one race, a particular opponent pool, a fixed seed count) are usually in the body. Prefer full text.

### The failure modes that get claims rejected

Put them in the extraction brief, not just the checker's.

1. **The quote stops one sentence short.** The claim leans on the next sentence for a condition, a sample size, a caveat or a subject. The single most common fault, and it survives being warned about.
2. **A dropped hedge.** The source says "may", "approximately", "in our experiments", "estimated"; the claim states it flat.
3. **Citing presented as reporting.** The quote is the paper summarising someone else's result (related work, background), but the claim reads as that paper's finding.
4. **Unstated specifics.** A number, unit, map, race, opponent, game version or hyperparameter that is in the paper somewhere but not in the quoted span.
5. **Generalising past the condition.** The quote names one experiment; the claim speaks generally.
6. **Asserting an absence.** No quote can show that a document does not say something.
7. **A quote spanning a topic change.** The words are all present but the part carrying the claim is about something else.

## Briefs

Templates for the three agent rounds. Replace `<slug>` and the bracketed parts.

**Extract.** Read CLAUDE.md and research/README.md first; the README is the procedure. Write `research/questions/<slug>.yaml`, run `fetch`, read with `show --find --width 200` and `find-all`, then write `research/claims/<slug>.yaml` with `entailed: unchecked` on every claim. Do not set `entailed` yourself; a different agent does that. Quote discipline: the quote alone must carry the claim, including every number, unit, map, race, opponent and hedge. Read the failure-mode list in the README and avoid all seven. A claim that fails entailment is worse than one you did not write. Put every gap in `open_questions`. Run `verify <slug>` and fix mechanical failures. Do not edit any page.

**Check.** You are the second, independent agent. A different agent wrote these claims; judge them sceptically and do not rewrite them to pass. Run `verify <slug>` before you start and again as soon as you finish; never edit `entailed_for`. For each claim ask only: reading the quote alone, does it support the claim exactly as written? Set `entailed: "yes"` or `"no"` and leave a `note` on every "no". Mark "no" for any of the seven failure modes in the README. Use `show <doc_id> --find TERM --context 1` to test attribution where a quote reads like related work. Report the counts, every "no" with its reason in one line, and whether any section was systematically over-reaching. Be blunt; a report that says everything is fine is only useful if it is true.

**Repair.** An independent checker rejected these claims and left a note on each. Often the source does support the claim and the fix is a wider quote, not a changed claim. In order of preference: widen or replace the quote; narrow the claim and move the dropped part to `open_questions`; split a claim that bundles two findings; delete it and record the gap. Never keep a claim alive by making it vacuous, and do not hunt for a quote that nearly fits. Set `entailed: unchecked` on everything you touch, then run `verify <slug>` and fix any mechanical failure: the re-check must start from a verified file with no old verdict fingerprints on the repaired claims.

## Where things live

| Path | Role |
| --- | --- |
| `research/questions/` | Question files (input); `TEMPLATE.yaml` to copy |
| `research/claims/` | Claims files (agents write, `verify` annotates) |
| `research/runs/<slug>/` | Run records, reading list, and `cited-docs.json` (the cited documents as last verified) |
| `research/pdfs/` | Local PDFs for `add pdf:`. Gitignored. Cite the paper, never the local path |
| `docs/research/<slug>.md` | Rendered page (generated, never hand-edited) |
| `data/research.sqlite`, table `research_docs` | The document cache (gitignored) |
| `pipeline/research/` | `fetch.py`, `verify.py`, `render.py`, `run.py` |

The `slug` column of `research_docs` holds a comma-separated list, so one cached document can serve several questions.

Dependencies: `requests`, `pyyaml` and `pypdf` (dev group). No accounts, no paid services. The only key is the optional `S2_API_KEY` (see above).
