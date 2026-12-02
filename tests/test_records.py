"""Offline tests for tools/check_records.py: LEARNINGS entries and rendered pages."""

from pipeline.research import render, verify
from tools import check_records as cr

REPORT = "# Adversary report: A1\n\n## Overall verdict\n\n{verdict}\n\n## Checks\n"
ENTRY = "### {n}. A FINDING ({eid}, 2026-12-01): scope\nAdversary: [report]({link}). Grade MOVED.\n"
HEAD = "# LEARNINGS\n\n```\n### N. UPPERCASE FINDING: scope\n```\n\n## Experimental findings\n\n"
A1_REPORT = "a/_a1_macro_vs_builtin_adversary.md"


def learnings(tmp_path, verdict="PASS", link=A1_REPORT, n=1, eid="a1_macro_vs_builtin"):
    (tmp_path / "a").mkdir(exist_ok=True)
    (tmp_path / "a" / "_a1_macro_vs_builtin_adversary.md").write_text(
        REPORT.format(verdict=verdict), encoding="utf-8"
    )
    (tmp_path / "a" / "_a1_macro_vs_builtin_preRun_adversary.md").write_text(
        REPORT.format(verdict="PASS"), encoding="utf-8"
    )
    return cr.learnings_problems(HEAD + ENTRY.format(n=n, link=link, eid=eid), tmp_path)


def test_learnings_empty_and_template_fence_pass(tmp_path):
    assert cr.learnings_problems(HEAD + "(none yet)\n", tmp_path) == []


def test_learnings_entry_with_passing_report(tmp_path):
    assert learnings(tmp_path) == []
    assert learnings(tmp_path, eid="a1") == []  # the short id names the same experiment
    assert learnings(tmp_path, verdict="PASS_WITH_FIXES (fixes 1 to 3 applied).") == []
    # The explanation after the verdict may hold a fraction, a path or the word FAIL.
    assert learnings(tmp_path, verdict="PASS (8/8 checks passed).") == []
    assert learnings(tmp_path, verdict="PASS_WITH_FIXES. Would FAIL without fix 2.") == []


def test_learnings_entry_needs_a_passing_final_report(tmp_path):
    assert any("not a pass" in p for p in learnings(tmp_path, verdict="FAIL"))
    assert any("not a pass" in p for p in learnings(tmp_path, verdict="FAIL (1/8 checks)."))
    template = "PASS / PASS_WITH_FIXES / FAIL"
    assert any("not a pass" in p for p in learnings(tmp_path, verdict=template))
    assert any("not a pass" in p for p in learnings(tmp_path, verdict=""))
    # Removing one option from the template still leaves a report that has not chosen.
    for undecided in ("PASS_WITH_FIXES / FAIL", "PASS / FAIL", "PASS/PASS_WITH_FIXES",
                      "**PASS_WITH_FIXES** / FAIL", "PASS_WITH_FIXES** / **FAIL", "PASS or FAIL",
                      "PASS | FAIL"):
        assert any("not a pass" in p for p in learnings(tmp_path, verdict=undecided)), undecided
    assert any("not a pass" in p for p in learnings(tmp_path, verdict="PASSED"))
    missing = "a/_a1_macro_vs_builtin_final_adversary.md"
    assert any("missing" in p for p in learnings(tmp_path, link=missing))
    # A pre-run report or an ordinary link is not an adversary pass on the result.
    prerun = "a/_a1_macro_vs_builtin_preRun_adversary.md"
    assert any("links no" in p for p in learnings(tmp_path, link=prerun))
    assert any("links no" in p for p in learnings(tmp_path, link="a/a1_macro_vs_builtin.md"))


def test_learnings_report_must_be_for_the_same_experiment(tmp_path):
    # A B0 entry copied from the A1 entry, link left in place: the A1 pass does not bank B0.
    bad = learnings(tmp_path, eid="b0_smax_ippo_vs_mappo")
    assert len(bad) == 1 and "no adversary report for b0_smax_ippo_vs_mappo" in bad[0]
    assert A1_REPORT in bad[0]
    assert learnings(tmp_path, eid="a10") != []  # a1 is not a10
    assert cr.report_is_for("a/_a1_adversary.md", "a1")
    assert not cr.report_is_for("a/_a10_x_adversary.md", "a1")
    no_id = HEAD + "### 1. A FINDING: scope\n[r](" + A1_REPORT + ")\n"
    assert any("does not name" in p for p in cr.learnings_problems(no_id, tmp_path))


def test_learnings_numbering(tmp_path):
    assert any("numbered" in p for p in learnings(tmp_path, n=2))
    two = HEAD + ENTRY.format(n=1, link=A1_REPORT, eid="a1") * 2
    assert any("numbered" in p for p in cr.learnings_problems(two, tmp_path))


def make(cid, **over):
    c = {"id": cid, "claim": f"Claim {cid}.", "doc_id": "arxiv:1", "quote": f"quote {cid}",
         "verified": True, "entailed": "yes"}
    c.update(over)
    c.setdefault("entailed_for", verify.claim_hash(c))
    return c


def page(shown, counts, extra=""):
    """A page as `render` lays it out: body, claims digest line, sha256 footer."""
    body = "\n".join(
        ["# T", "", "- Claims: %d extracted, %d shown, %d excluded (x)" % counts, ""]
        + [f"> {c['quote']} ({c['id']})\n" for c in shown]
        + ["## Open questions", "", f"- None recorded.{extra}", ""]
    ) + f"\n<!-- claims sha256: {render.claims_digest(shown)} -->\n"
    return f"{body}<!-- page sha256: {render.page_hash(body)} -->\n"


def test_page_matches_claims():
    c1, c2, c3 = make("c1"), make("c2", entailed="no"), make("c3")
    data = {"claims": [c1, c2, c3]}
    assert cr.page_problems("q", data, page([c1, c3], (3, 2, 1))) == []


def test_page_counts_claims_removed_during_checking():
    c1, c2 = make("c1"), make("c2")
    data = {"claims": [c1, c2], "removed": ["c3"]}
    line = "4 extracted, 1 removed during checking (c3; reasons under Open questions), 2 retained:"
    good = page([c1, c2], (2, 2, 0)).replace("2 extracted,", line, 1)
    # page() hashes the body it builds, so rebuild the footer after the substitution
    body = good.rsplit("<!-- page", 1)[0]
    assert any("counts" in p for p in cr.page_problems("q", data, body + (
        f"<!-- page sha256: {render.page_hash(body)} -->\n")))
    line = "3 extracted, 1 removed during checking (c3; reasons under Open questions), 2 retained:"
    body = page([c1, c2], (2, 2, 0)).replace("2 extracted,", line, 1).rsplit("<!-- page", 1)[0]
    fixed = body + f"<!-- page sha256: {render.page_hash(body)} -->\n"
    assert cr.page_problems("q", data, fixed) == []
    plain = page([c1, c2], (2, 2, 0))  # the old format no longer fits once ids are removed
    assert any("counts" in p for p in cr.page_problems("q", data, plain))
    swapped = dict(data, removed=["c9"])  # same count, different id
    assert any("removed claims c3" in p for p in cr.page_problems("q", swapped, fixed))


def test_page_text_that_looks_like_a_claim_id_is_not_one():
    c1 = make("c1")
    with_control = page([c1], (1, 1, 0), extra=" Was a baseline run (control)")
    assert cr.page_problems("q", {"claims": [c1]}, with_control) == []


def test_page_hand_edit_or_missing_footer_is_caught():
    c1 = make("c1")
    data = {"claims": [c1]}
    good = page([c1], (1, 1, 0))
    assert any("footer" in p for p in cr.page_problems("q", data, good.replace("# T", "# T2")))
    no_footer = good.rsplit("<!-- page", 1)[0]
    assert any("no sha256 footer" in p for p in cr.page_problems("q", data, no_footer))


def test_page_out_of_step_with_claims_is_caught():
    c1, c2 = make("c1"), make("c2")
    shown = page([c1, c2], (2, 2, 0))
    unchecked = {"claims": [c1, make("c2", entailed="unchecked")]}
    assert any("not rendered from the 1 claims" in p
               for p in cr.page_problems("q", unchecked, shown))
    stale = {"claims": [c1, dict(c2, quote="a different quote")]}  # fingerprint no longer current
    assert any("not rendered from" in p for p in cr.page_problems("q", stale, shown))
    assert any("counts" in p for p in cr.page_problems(
        "q", {"claims": [c1, c2]}, page([c1, c2], (3, 2, 1))))


def test_corrected_claim_with_the_same_id_needs_a_re_render():
    # The page was rendered from "10 trials". The claim is then corrected to "12 trials",
    # verified and approved again under the same id; the old page must not pass.
    old = make("c1", claim="The study ran 10 trials.", quote="we ran 10 trials")
    stale_page = page([old], (1, 1, 0))
    new = make("c1", claim="The study ran 12 trials.", quote="we ran 12 trials")
    assert cr.page_problems("q", {"claims": [old]}, stale_page) == []
    bad = cr.page_problems("q", {"claims": [new]}, stale_page)
    assert len(bad) == 1 and "not rendered from" in bad[0]
    assert cr.page_problems("q", {"claims": [new]}, page([new], (1, 1, 0))) == []


def test_pages_need_a_claims_file(tmp_path):
    pages, claims = tmp_path / "pages", tmp_path / "claims"
    pages.mkdir()
    claims.mkdir()
    (pages / "orphan.md").write_text(page([], (0, 0, 0)), encoding="utf-8")
    assert "no claims file" in cr.pages_problems(pages, claims)["orphan"][0]
