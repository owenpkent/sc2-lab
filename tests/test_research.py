"""Offline tests for pipeline/research: no network, temp sqlite and temp dirs."""

import pytest
import yaml

from pipeline.research import fetch, render, verify

PAPER = (
    "Grandmaster level in StarCraft II\n"
    "[page 1]\n"
    "The league has three agent types: main agents, main exploiters and league exploiters.\n"
    "Opponents are chosen by prioritised fictitious self-play (PFSP).\n"
)
CLAIM_TEXT = "The league has three agent types."
QUOTE = "The league has three agent types: main agents, main exploiters and league exploiters."


@pytest.fixture
def env(tmp_path, monkeypatch):
    root = tmp_path
    monkeypatch.setattr(fetch, "ROOT", root)
    monkeypatch.setattr(fetch, "DB", root / "data" / "research.sqlite")
    monkeypatch.setattr(fetch, "RUNS", root / "research" / "runs")
    monkeypatch.setattr(fetch, "QUESTIONS", root / "research" / "questions")
    monkeypatch.setattr(verify, "CLAIMS", root / "research" / "claims")
    monkeypatch.setattr(render, "ROOT", root)
    monkeypatch.setattr(render, "OUT", root / "docs" / "research")
    for d in ("questions", "claims", "runs"):
        (root / "research" / d).mkdir(parents=True)
    return root


def put(doc_id="arxiv:1901.00001", tier="primary", text=PAPER, **meta):
    meta.setdefault("title", "Grandmaster level in StarCraft II")
    meta.setdefault("first_author", "Vinyals et al.")
    meta.setdefault("year", "2019")
    meta.setdefault("url", "https://arxiv.org/abs/1901.00001")
    meta.setdefault("arxiv", doc_id.split(":", 1)[1] if doc_id.startswith("arxiv:") else None)
    doc = fetch.make_doc(doc_id, "test", tier, "fulltext", text, **meta)
    con = fetch.connect()
    fetch.store(con, doc, "q")
    return doc


def write_question(root, **over):
    q = {
        "slug": "q",
        "title": "Test question",
        "question": "What?",
        "scope": {"in": ["a"], "out": ["b"]},
        "tiers_allowed": ["primary", "preprint"],
        "exclusions": ["none"],
        "seeds": [{"source": "arxiv", "query": "x"}],
    }
    q.update(over)
    (root / "research" / "questions" / "q.yaml").write_text(yaml.safe_dump(q), encoding="utf-8")


def write_claims(root, claims, open_questions=None):
    data = {"slug": "q", "open_questions": open_questions or [], "claims": claims}
    (root / "research" / "claims" / "q.yaml").write_text(yaml.safe_dump(data), encoding="utf-8")


def claim(cid="c1", doc_id="arxiv:1901.00001", **over):
    c = {
        "id": cid,
        "section": "League",
        "claim": CLAIM_TEXT,
        "doc_id": doc_id,
        "quote": QUOTE,
        "entailed": "yes",
    }
    c.update(over)
    return c


# ---------- quote normalisation ----------


def test_norm_whitespace_and_case():
    assert verify.norm("  The   League\n has\tthree ") == "the league has three"


def test_norm_dashes_and_quotes():
    a = verify.norm("self\u2011play \u2014 it\u2019s \u201cPFSP\u201d \u2212 3")
    assert a == "self-play - it's \"pfsp\" - 3"


def test_norm_soft_hyphen_and_nfkc():
    assert verify.norm("league\u00adexploiter \ufb01x") == "leagueexploiter fix"


# ---------- tier rule ----------


def test_tier_for():
    assert fetch.tier_for(book=True, venue=True) == "book"
    assert fetch.tier_for(venue=True, preprint=True) == "primary"
    assert fetch.tier_for(preprint=True) == "preprint"
    assert fetch.tier_for() == "grey"


def test_openalex_tier():
    def loc(t):
        return {"source": {"type": t}}

    assert fetch.oa_tier({"type": "article", "locations": [loc("journal")]}) == "primary"
    assert fetch.oa_tier({"type": "proceedings-article", "locations": [loc("conference")]}) == (
        "primary"
    )
    assert fetch.oa_tier({"type": "article", "locations": [loc("repository")]}) == "preprint"
    assert fetch.oa_tier({"type": "preprint", "locations": [loc("journal")]}) == "preprint"
    assert fetch.oa_tier({"type": "book", "locations": [loc("book series")]}) == "book"
    assert fetch.oa_tier({"type": "dataset", "locations": []}) == "grey"


def test_other_source_tiers():
    assert fetch.crossref_tier({"type": "journal-article"}) == "primary"
    assert fetch.crossref_tier({"type": "posted-content"}) == "preprint"
    assert fetch.crossref_tier({"type": "monograph"}) == "book"
    assert fetch.s2_tier({"venue": "NeurIPS", "externalIds": {"ArXiv": "1.1"}}) == "primary"
    assert fetch.s2_tier({"venue": "arXiv.org", "externalIds": {"ArXiv": "1901.00001"}}) == (
        "preprint"
    )
    assert fetch.s2_tier({"venue": "", "externalIds": {}}) == "grey"


def test_openalex_seed_merges_by_arxiv_id(monkeypatch):
    work = {
        "id": "https://openalex.org/W1",
        "title": "T",
        "doi": "https://doi.org/10.48550/arxiv.1901.00001",
        "type": "article",
        "abstract_inverted_index": {"hello": [0], "world": [1]},
        "locations": [{"source": {"type": "repository"}, "landing_page_url": ""}],
        "primary_location": {"source": {"type": "repository", "display_name": "arXiv"}},
        "authorships": [{"author": {"display_name": "Ada Lovelace"}}],
        "publication_year": 2019,
    }

    class R:
        def json(self):
            return {"results": [work]}

    monkeypatch.setattr(fetch, "get", lambda *a, **k: R())
    found, docs = fetch.seed_openalex("q", 1)
    assert found == 1 and docs[0]["id"] == "arxiv:1901.00001"
    assert docs[0]["doi"] is None and docs[0]["tier"] == "preprint"
    assert docs[0]["text"] == "T\nhello world"


def test_store_upgrades_tier_on_dup(env):
    put(tier="preprint", text="Title\nabstract", journal=None)
    con = fetch.connect()
    better = fetch.make_doc(
        "arxiv:1901.00001", "oa", "primary", "abstract", "Title\nabstract", arxiv="1901.00001",
        journal="Nature",
    )
    assert fetch.store(con, better, "q2")[1] == "dup"
    row = fetch.get_doc("arxiv:1901.00001")
    assert row["tier"] == "primary" and row["journal"] == "Nature"
    assert set(row["slug"].split(",")) == {"q", "q2"}


# ---------- verify ----------


def test_verify_pass_and_fail(env, monkeypatch):
    put()
    write_question(env)
    write_claims(
        env,
        [
            claim("c1"),
            claim("c2", quote="The league has four agent types."),
            claim("c3", doc_id="arxiv:0000.00000"),
            claim("c4", value=3, unit="roles"),
        ],
    )
    monkeypatch.setattr(fetch, "get", lambda *a, **k: pytest.fail("network"))
    assert verify.verify("q") == 1
    _, data = verify.load_claims("q")
    by_id = {c["id"]: c for c in data["claims"]}
    assert by_id["c1"]["verified"] is True and by_id["c1"]["checks"]["doi"] == "n/a"
    assert by_id["c2"]["checks"]["quote"] == "fail" and not by_id["c2"]["verified"]
    assert by_id["c3"]["checks"]["doc"] == "fail"
    assert by_id["c4"]["verified"] is True


def test_verify_quote_matches_after_normalisation(env):
    put(text="Self\u2011play\nworks \u201cwell\u201d")
    write_question(env)
    write_claims(env, [claim(quote='self-play WORKS "well"')])
    assert verify.verify("q") == 0


def test_verify_value_tier_rule(env):
    put("arxiv:1.1", tier="preprint", arxiv="1.1")
    put("web:abc", tier="grey", url="https://example.com/a", arxiv=None)
    write_question(env, tiers_allowed=["primary", "preprint", "grey"])
    write_claims(
        env,
        [
            claim("c1", doc_id="arxiv:1.1", value=3),
            claim("c2", doc_id="web:abc", value=3),
            claim("c3", doc_id="web:abc", claim="A blog post says there are three agent types."),
            claim("c4", doc_id="web:abc", claim="Reported by a blog: three agent types."),
        ],
    )
    verify.verify("q")
    _, data = verify.load_claims("q")
    tiers = {c["id"]: c["checks"]["tier"] for c in data["claims"]}
    assert tiers == {"c1": "ok", "c2": "fail", "c3": "fail", "c4": "ok"}


def test_verify_doi_check(env, monkeypatch):
    put("doi:10.1/x", doi="10.1/x", arxiv=None)

    class R:
        def json(self):
            return {"message": {"title": ["Grandmaster level in StarCraft II"],
                                "issued": {"date-parts": [[2019]]}}}

    monkeypatch.setattr(fetch, "get", lambda *a, **k: R())
    write_question(env)
    write_claims(env, [claim(doc_id="doi:10.1/x")])
    assert verify.verify("q") == 0


def test_verify_enforces_tiers_allowed(env):
    put("web:abc", tier="grey", url="https://example.com/a", arxiv=None)
    write_claims(env, [claim(doc_id="web:abc", claim="Reported by a blog: three agent types.")])
    write_question(env)  # primary and preprint only
    assert verify.verify("q") == 1
    assert verify.load_claims("q")[1]["claims"][0]["checks"]["tier"] == "fail"
    write_question(env, tiers_allowed=["primary", "grey"])
    assert verify.verify("q") == 0


def test_verify_fails_closed_without_question_or_tiers(env):
    put()
    write_claims(env, [claim()])
    with pytest.raises(SystemExit, match="is missing"):
        verify.verify("q")
    write_question(env, tiers_allowed=[])
    with pytest.raises(SystemExit, match="tiers_allowed"):
        verify.verify("q")
    assert "checks" not in verify.load_claims("q")[1]["claims"][0]  # nothing was written


def test_verdict_is_tied_to_the_claim_it_judged(env, capsys):
    put()
    write_question(env)
    write_claims(env, [claim("c1"), claim("c2", entailed="no"), claim("c3", entailed="unchecked")])
    verify.verify("q")
    path, data = verify.load_claims("q")
    c1, c2, c3 = data["claims"]
    assert c1["entailed_for"] == verify.claim_hash(c1) and c2["entailed_for"]
    assert "entailed_for" not in c3
    # Re-wrapping the quote is not an edit; changing the claim or the quote is.
    c1["quote"] = c1["quote"].replace(" ", "\n  ")
    c2["claim"] = "The league has exactly three agent types."
    path.write_text(yaml.safe_dump(data), encoding="utf-8")
    capsys.readouterr()
    verify.verify("q")
    out = capsys.readouterr().out
    c1, c2, _ = verify.load_claims("q")[1]["claims"]
    assert c1["entailed"] == "yes"
    assert c2["entailed"] == "unchecked" and "entailed_for" not in c2
    assert "RESET" in out and "c2" in out.split("RESET")[1]


def test_verify_writes_manifest_of_cited_docs(env, capsys):
    doc = put()
    put("arxiv:2002.00002", arxiv="2002.00002", text="Never cited\nbody")
    write_question(env)
    write_claims(env, [claim("c1"), claim("c2", doc_id="arxiv:0000.00000")])
    verify.verify("q")
    manifest = verify.load_manifest("q")
    assert set(manifest) == {"arxiv:1901.00001"}  # cited and cached; not the uncited doc
    assert manifest["arxiv:1901.00001"]["sha256"] == doc["sha256"]
    assert manifest["arxiv:1901.00001"]["text_kind"] == "fulltext"
    # The cached text changes (a supplement, an upgrade): the next verify says so and re-pins.
    con = fetch.connect()
    con.execute("UPDATE research_docs SET text = text || 'more', sha256 = 'f00d'")
    con.commit()
    capsys.readouterr()
    verify.verify("q")
    assert "NOTE cached text of arxiv:1901.00001 changed" in capsys.readouterr().out
    assert verify.load_manifest("q")["arxiv:1901.00001"]["sha256"] == "f00d"


def test_verify_without_the_cache_keeps_the_recorded_pins(env, capsys):
    doc = put()
    write_question(env)
    write_claims(env, [claim("c1")])
    assert verify.verify("q") == 0
    pins = verify.load_manifest("q")
    assert pins["arxiv:1901.00001"]["sha256"] == doc["sha256"]
    # A fresh checkout: the tracked manifest is there, the gitignored cache is not.
    con = fetch.connect()
    con.execute("DELETE FROM research_docs")
    con.commit()
    assert verify.verify("q") == 1
    assert verify.load_manifest("q") == pins
    # The refetched source differs: the kept pin is what makes the change visible.
    put(text=PAPER + "A sentence added in a later version.\n")
    capsys.readouterr()
    assert verify.verify("q") == 0
    assert "NOTE cached text of arxiv:1901.00001 changed" in capsys.readouterr().out
    # A document that is no longer cited leaves the manifest.
    put("arxiv:2002.00002", arxiv="2002.00002", text="Other\nPFSP picks opponents.")
    write_claims(env, [claim("c1", doc_id="arxiv:2002.00002", claim="PFSP picks opponents.",
                             quote="PFSP picks opponents.")])
    verify.verify("q")
    assert set(verify.load_manifest("q")) == {"arxiv:2002.00002"}


def _set(path, cid, **fields):
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    next(c for c in data["claims"] if c["id"] == cid).update(fields)
    path.write_text(yaml.safe_dump(data), encoding="utf-8")


def test_repair_round_keeps_the_new_verdict_when_verify_runs_after_the_repair(env):
    put()
    write_question(env)
    write_claims(env, [claim("c1", entailed="no", quote="The league has three agent types")])
    verify.verify("q")  # stamps the "no"
    path = verify.load_claims("q")[0]
    # Repair as the README says: widen the quote, set unchecked, then run verify.
    _set(path, "c1", quote=QUOTE, entailed="unchecked")
    verify.verify("q")
    assert "entailed_for" not in verify.load_claims("q")[1]["claims"][0]
    # Re-check: the third agent approves, then runs verify. The verdict stands and renders.
    _set(path, "c1", entailed="yes")
    verify.verify("q")
    c1 = verify.load_claims("q")[1]["claims"][0]
    assert c1["entailed"] == "yes" and c1["entailed_for"] == verify.claim_hash(c1)
    render.render("q")
    assert "1 extracted, 1 shown" in (env / "docs" / "research" / "q.md").read_text(
        encoding="utf-8")


def test_repair_round_without_that_verify_fails_closed_and_says_why(env, capsys):
    put()
    write_question(env)
    write_claims(env, [claim("c1", entailed="no", quote="The league has three agent types")])
    verify.verify("q")
    path = verify.load_claims("q")[0]
    _set(path, "c1", quote=QUOTE, entailed="unchecked")  # no verify here
    _set(path, "c1", entailed="yes")
    capsys.readouterr()
    verify.verify("q")
    out = capsys.readouterr().out
    assert verify.load_claims("q")[1]["claims"][0]["entailed"] == "unchecked"
    assert "RESET" in out and "after every repair" in out


# ---------- render ----------


def test_render_output(env, monkeypatch):
    class R:
        def json(self):
            return {"message": {"title": ["Journal paper"], "issued": {"date-parts": [[2019]]}}}

    monkeypatch.setattr(fetch, "get", lambda *a, **k: R())
    put()
    put("arxiv:2002.00002", tier="preprint", arxiv="2002.00002", year="2020",
        text="A preprint\nPFSP picks opponents by win rate.")
    put("doi:10.9/y", tier="primary", doi="10.9/y", arxiv=None, journal="JMLR",
        title="Journal paper",
        text="Journal paper\nThe z statistic conditions the policy.",
        url="https://doi.org/10.9/y")
    write_question(env)
    write_claims(
        env,
        [
            claim("c1"),
            claim("c2", doc_id="arxiv:2002.00002", claim="PFSP picks opponents by win rate.",
                  quote="PFSP picks opponents by win rate."),
            claim("c3", doc_id="doi:10.9/y", claim="z conditions the policy.",
                  quote="The z statistic conditions the policy."),
            claim("c4", entailed="no"),
            claim("c5", quote="not in the paper at all"),
        ],
        ["Is z used at test time?"],
    )
    verify.verify("q")
    render.render("q")
    page = (env / "docs" / "research" / "q.md").read_text(encoding="utf-8")
    assert "\u2014" not in page
    assert "https://arxiv.org/abs/1901.00001" in page
    assert "https://doi.org/10.9/y" in page
    assert "PREPRINT, not peer reviewed" in page
    assert page.count("PREPRINT, not peer reviewed") == 1
    assert "(c2, preprint)" in page and "(c1)" in page
    assert "5 extracted, 3 shown, 2 excluded" in page
    assert "Is z used at test time?" in page
    assert "not in the paper at all" not in page
    body, recorded = render.split_page(page)
    assert recorded == render.page_hash(body) and page.endswith(f"{recorded} -->\n")
    shown = [c for c in verify.load_claims("q")[1]["claims"] if c["id"] in ("c1", "c2", "c3")]
    assert render.page_digest(body) == render.claims_digest(shown)
    edited, still = render.split_page(page.replace("Test question", "Edited"))
    assert still == recorded and render.page_hash(edited) != recorded


def _rendered(env):
    put()
    write_question(env)
    write_claims(env, [claim("c1"), claim("c2")])
    verify.verify("q")
    render.render("q")
    return verify.load_claims("q")


def _rewrite(path, data):
    path.write_text(yaml.safe_dump(data), encoding="utf-8")


def test_render_refuses_claim_edited_after_verdict(env):
    path, data = _rendered(env)
    data["claims"][1]["claim"] = "The league has exactly three agent types, always."
    _rewrite(path, data)
    with pytest.raises(SystemExit, match="c2"):
        render.render("q")
    verify.verify("q")  # resets c2 to unchecked
    render.render("q")
    page = (env / "docs" / "research" / "q.md").read_text(encoding="utf-8")
    assert "2 extracted, 1 shown, 1 excluded" in page


def test_render_counts_claims_removed_during_checking(env):
    path, data = _rendered(env)
    data["removed"] = ["c7", "c9"]
    _rewrite(path, data)
    render.render("q")
    page = (env / "docs" / "research" / "q.md").read_text(encoding="utf-8")
    assert "4 extracted, 2 removed during checking (c7, c9;" in page
    assert "2 retained: 2 shown, 0 excluded" in page


def test_render_refuses_a_removed_id_still_in_use(env):
    path, data = _rendered(env)
    data["removed"] = ["c2"]
    _rewrite(path, data)
    with pytest.raises(SystemExit, match="c2 is listed as removed"):
        render.render("q")


def test_render_refuses_stale_verified_flag(env):
    path, data = _rendered(env)
    data["claims"][0]["quote"] = "not in the paper at all"
    data["claims"][0]["entailed_for"] = verify.claim_hash(data["claims"][0])
    _rewrite(path, data)  # verified: true is now stale, even with a matching fingerprint
    with pytest.raises(SystemExit, match="c1"):
        render.render("q")


def test_render_refuses_cache_changed_since_verify(env):
    _rendered(env)
    con = fetch.connect()
    con.execute("UPDATE research_docs SET text = text || ' appended', sha256 = 'beef'")
    con.commit()
    with pytest.raises(SystemExit, match="c1, c2"):
        render.render("q")
    verify.verify("q")
    render.render("q")


def test_render_refuses_a_tier_changed_since_verify(env):
    put("arxiv:2002.00002", tier="preprint", arxiv="2002.00002", year="2020",
        text="A preprint\nPFSP picks opponents by win rate.", journal=None)
    write_question(env)
    write_claims(env, [claim("c1", doc_id="arxiv:2002.00002",
                             claim="PFSP picks opponents by win rate.",
                             quote="PFSP picks opponents by win rate.")])
    verify.verify("q")
    render.render("q")
    assert "PREPRINT" in (env / "docs" / "research" / "q.md").read_text(encoding="utf-8")
    # A fetch for another question finds a venue: same text and hash, new tier and journal.
    better = fetch.make_doc("arxiv:2002.00002", "oa", "primary", "abstract", "x",
                            arxiv="2002.00002", journal="Nature")
    assert fetch.store(fetch.connect(), better, "other")[1] == "dup"
    assert verify.load_manifest("q")["arxiv:2002.00002"]["tier"] == "preprint"
    with pytest.raises(SystemExit, match="c1"):
        render.render("q")  # the page would drop the preprint label and cite the journal
    verify.verify("q")
    render.render("q")
    assert "PREPRINT" not in (env / "docs" / "research" / "q.md").read_text(encoding="utf-8")


def test_render_refuses_tier_no_longer_allowed(env):
    _rendered(env)
    write_question(env, tiers_allowed=["book"])
    with pytest.raises(SystemExit, match="changed since the last verify"):
        render.render("q")


def test_render_removes_em_dash_from_text(env):
    put(text="Alpha \u2014 beta gamma")
    write_question(env, title="A \u2014 B")
    write_claims(env, [claim(claim="Alpha \u2014 beta", quote="Alpha - beta")])
    verify.verify("q")
    render.render("q")
    assert "\u2014" not in (env / "docs" / "research" / "q.md").read_text(encoding="utf-8")


def test_render_refuses_dict_list_items(env):
    put()
    write_question(env)
    (env / "research" / "claims" / "q.yaml").write_text(
        "slug: q\nopen_questions:\n  - Unknown: what does z do?\nclaims: []\n", encoding="utf-8"
    )
    with pytest.raises(TypeError, match="open_questions"):
        render.render("q")
    write_claims(env, [])
    write_question(env, scope={"in": [{"a": "b"}], "out": []})
    with pytest.raises(TypeError, match="in entry"):
        render.render("q")


# ---------- pdf: add ----------


def test_pdf_add_never_stores_local_path(env, monkeypatch, capsys):
    secret = env / "owen_private_dir" / "manuscript_final.pdf"
    secret.parent.mkdir()
    secret.write_bytes(b"%PDF-fake")
    body = "[page 1]\n" + "League training uses exploiters to find weaknesses. " * 20
    monkeypatch.setattr(fetch, "read_pdf_file", lambda p: body)
    entry = (
        '<entry xmlns="http://www.w3.org/2005/Atom">'
        "<id>http://arxiv.org/abs/1901.00001v2</id><title>League paper</title>"
        "<summary>abs</summary><published>2019-01-01T00:00:00Z</published>"
        "<author><name>Ada Lovelace</name></author></entry>"
    )
    import xml.etree.ElementTree as ET

    monkeypatch.setattr(fetch, "_arxiv_entries", lambda params: [ET.fromstring(entry)])
    fetch.add("q", f"pdf:{secret}", "arxiv:1901.00001")
    out = capsys.readouterr().out
    assert "arxiv:1901.00001" in out and "owen_private_dir" not in out
    doc = fetch.get_doc("arxiv:1901.00001")
    assert doc["text_kind"] == "fulltext" and "[page 1]" in doc["text"]
    assert doc["url"] == "https://arxiv.org/abs/1901.00001"  # version of a local file unknown
    blob = " ".join(str(v) for v in doc.values())
    assert "owen_private_dir" not in blob and "manuscript_final" not in blob
    for f in (env / "research").rglob("*"):
        if f.is_file():
            assert "owen_private_dir" not in f.read_text(encoding="utf-8")


def test_arxiv_add_pins_the_version_read(env, monkeypatch):
    import xml.etree.ElementTree as ET

    entry = (
        '<entry xmlns="http://www.w3.org/2005/Atom">'
        "<id>http://arxiv.org/abs/1901.00001v3</id><title>League paper</title>"
        "<summary>abs</summary><published>2019-01-01T00:00:00Z</published>"
        "<author><name>Ada Lovelace</name></author></entry>"
    )
    monkeypatch.setattr(fetch, "_arxiv_entries", lambda params: [ET.fromstring(entry)])
    asked = []

    class R:
        content = b"pdf"

    monkeypatch.setattr(fetch, "get", lambda url, **k: asked.append(url) or R())
    monkeypatch.setattr(fetch, "pdf_text", lambda data: "[page 1]\n" + "League training. " * 60)
    fetch.add("q", "arxiv:1901.00001")
    assert asked == ["https://arxiv.org/pdf/1901.00001v3"]
    doc = fetch.get_doc("arxiv:1901.00001")
    assert doc["url"] == "https://arxiv.org/abs/1901.00001v3" and doc["arxiv"] == "1901.00001"
    assert render.link(doc) == "https://arxiv.org/abs/1901.00001"


def test_pdf_add_requires_identity(env, monkeypatch):
    f = env / "a.pdf"
    f.write_bytes(b"x")
    with pytest.raises(SystemExit, match="--as"):
        fetch.add("q", f"pdf:{f}")


def test_pages_to_text():
    pages = ["First para\nline two\n\nSecond para with hyphen-\nated word", "", "P3"]
    t = fetch.pages_to_text(pages)
    assert t.splitlines() == [
        "[page 1]",
        "First para line two",
        "Second para with hyphenated word",
        "[page 3]",
        "P3",
    ]


def test_norm_arxiv_id():
    assert fetch.norm_arxiv_id("arxiv:1708.04782v2") == "1708.04782"
    assert fetch.norm_arxiv_id("https://arxiv.org/pdf/1708.04782.pdf") == "1708.04782"
    assert fetch.norm_arxiv_id("hep-th/9901001") == "hep-th/9901001"
    assert fetch.norm_arxiv_id("nonsense") is None


def test_get_backs_off_on_429(monkeypatch):
    calls = []

    class R:
        def __init__(self, code):
            self.status_code, self.headers = code, {}

        def raise_for_status(self):
            if self.status_code >= 400:
                raise RuntimeError(self.status_code)

    codes = iter([429, 429, 200])
    monkeypatch.setattr(fetch.requests, "get", lambda url, **k: R(next(codes)))
    monkeypatch.setattr(fetch, "_sleep", calls.append)
    assert fetch.get("https://api.semanticscholar.org/x").status_code == 200
    assert len([c for c in calls if c >= 5]) == 2


def test_fetch_survives_failing_seed(env, monkeypatch):
    write_question(env, seeds=[{"source": "semanticscholar", "query": "a"},
                               {"source": "arxiv", "query": "b"}])

    def run_seed(seed, n):
        if seed["source"] == "semanticscholar":
            raise RuntimeError("429")
        return 1, [fetch.make_doc("arxiv:1.1", "arXiv", "preprint", "abstract", "T\nabs",
                                  arxiv="1.1", title="T", year="2020")]

    monkeypatch.setattr(fetch, "run_seed", run_seed)
    fetch.fetch(env / "research" / "questions" / "q.yaml")
    assert fetch.get_doc("arxiv:1.1")
    runs = list((env / "research" / "runs" / "q").glob("2*.json"))
    assert "429" in runs[0].read_text(encoding="utf-8")


def test_semanticscholar_seed_parsing(monkeypatch):
    papers = [
        {"paperId": "p1", "title": "A", "abstract": "abs a", "year": 2019, "venue": "Nature",
         "externalIds": {"DOI": "10.1/A"}, "authors": [{"name": "Ada Lovelace"}]},
        {"paperId": "p2", "title": "B", "abstract": "abs b", "year": 2020, "venue": "arXiv.org",
         "externalIds": {"ArXiv": "2001.00002v3"}, "authors": []},
        {"paperId": "p3", "title": "C", "abstract": None, "externalIds": {}},
    ]

    class R:
        def json(self):
            return {"data": papers}

    monkeypatch.setattr(fetch, "get", lambda *a, **k: R())
    found, docs = fetch.seed_semanticscholar("q", 3)
    assert found == 3 and [d["id"] for d in docs] == ["s2:p1", "arxiv:2001.00002"]
    assert [d["tier"] for d in docs] == ["primary", "preprint"]
    assert docs[0]["journal"] == "Nature" and docs[1]["journal"] is None


def test_env_value_reads_dotenv_and_env_wins(tmp_path, monkeypatch):
    p = tmp_path / ".env"
    p.write_text('# note\n\nOTHER=x\nexport S2_TEST_KEY = "abc123"\n', encoding="utf-8")
    monkeypatch.delenv("S2_TEST_KEY", raising=False)
    assert fetch.env_value("S2_TEST_KEY", p) == "abc123"
    assert fetch.env_value("MISSING_KEY", p) is None
    assert fetch.env_value("S2_TEST_KEY", tmp_path / "nope") is None
    monkeypatch.setenv("S2_TEST_KEY", "fromenv")
    assert fetch.env_value("S2_TEST_KEY", p) == "fromenv"


def test_supp_appends_to_cached_fulltext(env, capsys):
    put("doi:10.1/x", url="https://doi.org/10.1/x", doi="10.1/x")
    secret = env / "owen_private_dir" / "rl.py"
    secret.parent.mkdir()
    code = "def pfsp(win_rates, weighting='squared'):\n    pass\n" * 20
    secret.write_text(code, encoding="utf-8")
    fetch.add("q2", f"supp:{secret}", "doi:10.1/x")
    doc = fetch.get_doc("doi:10.1/x")
    assert doc["text"].startswith(PAPER.rstrip("\n")[:20])
    assert "[supplementary file rl.py]" in doc["text"] and "def pfsp" in doc["text"]
    assert "owen_private_dir" not in " ".join(str(v) for v in doc.values())
    assert set(doc["slug"].split(",")) == {"q", "q2"}
    with pytest.raises(SystemExit, match="already appended"):
        fetch.add("q2", f"supp:{secret}", "doi:10.1/x")
    capsys.readouterr()


def test_supp_refuses_missing_or_abstract_doc(env):
    f = env / "a.txt"
    f.write_text("x " * 400, encoding="utf-8")
    with pytest.raises(SystemExit, match="--as"):
        fetch.add("q", f"supp:{f}")
    with pytest.raises(SystemExit, match="not in cache"):
        fetch.add("q", f"supp:{f}", "doi:10.9/none")
    doc = fetch.make_doc("doi:10.2/y", "test", "primary", "abstract", "short", doi="10.2/y")
    fetch.store(fetch.connect(), doc, "q")
    with pytest.raises(SystemExit, match="not fulltext"):
        fetch.add("q", f"supp:{f}", "doi:10.2/y")
