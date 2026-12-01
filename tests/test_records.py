"""Offline tests for tools/check_records.py: LEARNINGS entries and rendered pages."""

from pipeline.research import render, verify
from tools import check_records as cr

REPORT = "# Adversary report: A1\n\n## Overall verdict\n\n{verdict}\n\n## Checks\n"
ENTRY = "### {n}. A FINDING (a1, 2026-12-01): scope\nAdversary: [report]({link}). Grade MOVED.\n"
HEAD = "# LEARNINGS\n\n```\n### N. UPPERCASE FINDING: scope\n```\n\n## Experimental findings\n\n"


def learnings(tmp_path, verdict="PASS", link="a/_a1_x_adversary.md", n=1):
    (tmp_path / "a").mkdir(exist_ok=True)
    (tmp_path / "a" / "_a1_x_adversary.md").write_text(
        REPORT.format(verdict=verdict), encoding="utf-8"
    )
    (tmp_path / "a" / "_a1_x_preRun_adversary.md").write_text(
        REPORT.format(verdict="PASS"), encoding="utf-8"
    )
    return cr.learnings_problems(HEAD + ENTRY.format(n=n, link=link), tmp_path)


def test_learnings_empty_and_template_fence_pass(tmp_path):
    assert cr.learnings_problems(HEAD + "(none yet)\n", tmp_path) == []


def test_learnings_entry_with_passing_report(tmp_path):
    assert learnings(tmp_path) == []
    assert learnings(tmp_path, verdict="PASS_WITH_FIXES (fixes 1 to 3 applied).") == []


def test_learnings_entry_needs_a_passing_final_report(tmp_path):
    assert any("not a pass" in p for p in learnings(tmp_path, verdict="FAIL"))
    template = "PASS / PASS_WITH_FIXES / FAIL"
    assert any("not a pass" in p for p in learnings(tmp_path, verdict=template))
    assert any("not a pass" in p for p in learnings(tmp_path, verdict=""))
    assert any("missing" in p for p in learnings(tmp_path, link="a/_a9_none_adversary.md"))
    # A pre-run report or an ordinary link is not an adversary pass on the result.
    assert any("links no" in p for p in learnings(tmp_path, link="a/_a1_x_preRun_adversary.md"))
    assert any("links no" in p for p in learnings(tmp_path, link="a/a1_x.md"))


def test_learnings_numbering(tmp_path):
    assert any("numbered" in p for p in learnings(tmp_path, n=2))
    two = HEAD + ENTRY.format(n=1, link="a/_a1_x_adversary.md") * 2
    assert any("numbered" in p for p in cr.learnings_problems(two, tmp_path))


def make(cid, **over):
    c = {"id": cid, "claim": f"Claim {cid}.", "doc_id": "arxiv:1", "quote": f"quote {cid}",
         "verified": True, "entailed": "yes"}
    c.update(over)
    c.setdefault("entailed_for", verify.claim_hash(c))
    return c


def page(ids, counts):
    body = "\n".join(
        ["# T", "", "- Claims: %d extracted, %d shown, %d excluded (x)" % counts, ""]
        + [f"> quote ({i})\n" for i in ids]
    ) + "\n"
    return f"{body}<!-- page sha256: {render.page_hash(body)} -->\n"


def test_page_matches_claims():
    data = {"claims": [make("c1"), make("c2", entailed="no"), make("c3")]}
    assert cr.page_problems("q", data, page(["c1", "c3, preprint"], (3, 2, 1))) == []


def test_page_hand_edit_or_missing_footer_is_caught():
    data = {"claims": [make("c1")]}
    good = page(["c1"], (1, 1, 0))
    assert any("footer" in p for p in cr.page_problems("q", data, good.replace("# T", "# T2")))
    no_footer = good.rsplit("<!--", 1)[0]
    assert any("no sha256 footer" in p for p in cr.page_problems("q", data, no_footer))


def test_page_out_of_step_with_claims_is_caught():
    shown = page(["c1", "c2"], (2, 2, 0))
    unchecked = {"claims": [make("c1"), make("c2", entailed="unchecked")]}
    assert any("differing ids: ['c2']" in p for p in cr.page_problems("q", unchecked, shown))
    edited = {"claims": [make("c1"), make("c2")]}
    edited["claims"][1]["quote"] = "a different quote"  # verdict fingerprint no longer matches
    assert any("differing ids: ['c2']" in p for p in cr.page_problems("q", edited, shown))
    assert any("counts" in p for p in cr.page_problems(
        "q", {"claims": [make("c1"), make("c2")]}, page(["c1", "c2"], (3, 2, 1))))


def test_pages_need_a_claims_file(tmp_path):
    pages, claims = tmp_path / "pages", tmp_path / "claims"
    pages.mkdir()
    claims.mkdir()
    (pages / "orphan.md").write_text(page([], (0, 0, 0)), encoding="utf-8")
    assert "no claims file" in cr.pages_problems(pages, claims)["orphan"][0]
