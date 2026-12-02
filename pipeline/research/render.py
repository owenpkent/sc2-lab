"""Render docs/research/<slug>.md from a question file, the latest run record and the claims."""

import hashlib
import json
import re

import yaml

from . import fetch, verify

ROOT = fetch.ROOT
OUT = ROOT / "docs" / "research"
TIER_LABEL = {
    "preprint": "PREPRINT, not peer reviewed",
    "grey": "grey literature (blog, web page, slides or talk)",
}


FOOTER = re.compile(r"<!-- page sha256: ([0-9a-f]{64}) -->")
DIGEST = re.compile(r"<!-- claims sha256: ([0-9a-f]{64}) -->")


def claims_digest(facts):
    """sha256 over the id and verdict fingerprint of every claim a page shows. The page records
    it; tools/check_records.py recomputes it from the claims file, so a claim corrected and
    approved again under the same id fails the gate until the page is rendered again."""
    lines = sorted(f"{c['id']} {c.get('entailed_for')}" for c in facts)
    return hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()


def page_digest(body):
    """The claims digest recorded on the last line of a page body, or None."""
    lines = body.rstrip("\n").splitlines()
    m = DIGEST.fullmatch(lines[-1]) if lines else None
    return m.group(1) if m else None


def page_hash(body):
    return hashlib.sha256(body.encode("utf-8")).hexdigest()


def split_page(page):
    """(body, recorded sha256 or None). The last line of a rendered page records the sha256 of
    everything above it, so a hand edit shows up as a mismatch (tools/check_records.py)."""
    body, _, last = page.rstrip("\n").rpartition("\n")
    m = FOOTER.fullmatch(last)
    return (body + "\n", m.group(1)) if m else (page, None)


def stale_claims(claims, docs, allowed, manifest):
    """Ids of claims marked verified and entailed whose marks no longer hold: the claim or quote
    was edited after the verdict, the quote is not in the cached text, the tier rule fails, or
    the cached text or tier is not the one the last `verify` recorded (a fetch for another
    question can lift a shared document from preprint to primary without changing its text,
    which changes how this page would cite it)."""
    stale = []
    for c in claims:
        if not (c.get("verified") and c.get("entailed") == "yes"):
            continue
        doc = docs[c["doc_id"]]
        pin = manifest.get(c["doc_id"]) or {}
        ok = (
            doc
            and all(v == "ok" for v in verify.local_checks(c, doc, allowed).values())
            and c.get("entailed_for") == verify.claim_hash(c)
            and pin.get("sha256") == doc["sha256"]
            and pin.get("tier") == doc["tier"]
        )
        if not ok:
            stale.append(c["id"])
    return stale


def text(s):
    """Sanitise for the no-em-dash rule."""
    return " ".join(str(s).replace("\u2014", " - ").split())


def link(doc):
    """Public link for a doc: arXiv abstract page, DOI resolver, else the stored URL."""
    if doc.get("arxiv"):
        return f"https://arxiv.org/abs/{doc['arxiv']}"
    if doc.get("doi"):
        return f"https://doi.org/{doc['doi']}"
    return doc.get("url") or ""


def citation(doc):
    who = doc.get("first_author") or doc["source"]
    parts = [f"{who} {doc['year']}" if doc.get("year") else who]
    if doc.get("journal"):
        parts.append(doc["journal"])
    out = text(", ".join(parts))
    url = link(doc)
    ident = doc["arxiv"] and f"arXiv:{doc['arxiv']}" or doc.get("doi") and f"DOI {doc['doi']}"
    if url:
        out += f". [{ident or url}]({url})"
    if doc["tier"] in TIER_LABEL:
        out += f" **[{TIER_LABEL[doc['tier']]}]**"
    return f"{out} (`{doc['id']}`)"


def short_error(err):
    """Drop the request URL from a failed seed's error."""
    return err.split(" for url:")[0].strip().rstrip(":")


def latest_run(slug):
    runs = sorted((fetch.RUNS / slug).glob("2*.json"))
    return json.loads(runs[-1].read_text(encoding="utf-8")) if runs else {}


def check_strings(slug, q, data):
    """An unquoted ": " inside a YAML list item parses as a dict and would reach the page as
    a raw repr. Fail here instead, naming the file and the offending entry."""
    scope_q = q.get("scope") or {}
    checks = (
        ("questions", q, "exclusions"),
        ("questions", scope_q, "in"),
        ("questions", scope_q, "out"),
        ("claims", data, "open_questions"),
    )
    for where, src, key in checks:
        for item in src.get(key) or []:
            if not isinstance(item, str):
                raise TypeError(
                    f"research/{where}/{slug}.yaml: {key} entry is {type(item).__name__}, "
                    f"not a string: {item!r}. "
                    'A ": " inside a list item needs the whole item quoted.'
                )


def removed_ids(slug, data, claims):
    """Ids of claims deleted during checking, from the claims file's optional `removed` list.

    They no longer have rows, so without this the method line would count only retained claims
    as extracted. Each id must be a string, listed once, and not an id still in use.
    """
    removed = data.get("removed") or []
    live = {c.get("id") for c in claims}
    for i in removed:
        if not isinstance(i, str):
            raise TypeError(f"research/claims/{slug}.yaml: removed entry {i!r} is not a string")
        if i in live:
            raise SystemExit(
                f"research/claims/{slug}.yaml: {i} is listed as removed but is a claim"
            )
    if len(set(removed)) != len(removed):
        raise SystemExit(f"research/claims/{slug}.yaml: an id is listed twice under removed")
    return list(removed)


def render(slug):
    q = yaml.safe_load((fetch.QUESTIONS / f"{slug}.yaml").read_text(encoding="utf-8"))
    _, data = verify.load_claims(slug)
    check_strings(slug, q, data)
    run = latest_run(slug)
    claims = data.get("claims", [])
    docs = {c["doc_id"]: fetch.get_doc(c["doc_id"]) for c in claims}
    stale = stale_claims(claims, docs, verify.allowed_tiers(slug, q), verify.load_manifest(slug))
    if stale:
        raise SystemExit(
            f"research/claims/{slug}.yaml: {len(stale)} claims are marked verified and entailed "
            f"but changed since the last verify (claim, quote, cached text or tier): "
            f"{', '.join(stale)}. Run `verify {slug}` first; nothing rendered."
        )
    facts = [c for c in claims if c.get("verified") and c.get("entailed") == "yes"]
    excluded = len(claims) - len(facts)
    removed = removed_ids(slug, data, claims)
    cached = fetch.slug_docs(fetch.connect(), slug)  # current cache, including later `add`s
    kinds = {k: sum(d[3] == k for d in cached) for k in {d[3] for d in cached}}
    scope = q.get("scope") or {}
    seeds = "\n".join(
        f"- {s['source']}: `{s['query']}`"
        + (f", FAILED: {short_error(s['error'])}" if s.get("error") else "")
        for s in run.get("seeds", q["seeds"])
    )
    L = [
        f"# {text(q['title'])}",
        "",
        "*Generated by `pipeline/research`; never hand-edit. Change the claims file and"
        " re-render.*",
        "",
        "Every claim below is a verified quote from a cached source, and a separate"
        " entailment check judged that the quote supports the claim as written. Claims that"
        " failed either check are not shown. Claims from preprints are labelled as preprints.",
        "",
        f"Question: {text(q['question'])}",
        "",
        "## Method",
        "",
        f"Run date: {run.get('date', 'unknown')}. Question file:"
        f" `research/questions/{slug}.yaml`. Tiers allowed:"
        f" {', '.join(q.get('tiers_allowed', []))}.",
        "",
        "Sources and queries:",
        "",
        seeds,
        "",
        f"- Documents cached for this question: {len(cached)}"
        f" ({kinds.get('fulltext', 0)} full text, {kinds.get('abstract', 0)} abstract only,"
        f" {len(cached) - kinds.get('fulltext', 0) - kinds.get('abstract', 0)} other)",
        f"- In scope: {text('; '.join(scope.get('in', [])))}",
        f"- Out of scope: {text('; '.join(scope.get('out', [])))}",
        f"- Exclusion rules: {text('; '.join(q.get('exclusions', [])))}",
        (
            f"- Claims: {len(claims) + len(removed)} extracted, {len(removed)} removed during"
            f" checking ({', '.join(removed)}; reasons under Open questions), {len(claims)}"
            f" retained: {len(facts)} shown, {excluded} excluded"
            if removed
            else f"- Claims: {len(claims)} extracted, {len(facts)} shown, {excluded} excluded"
        )
        + " (failed verification or entailment, or not yet checked)",
        "",
    ]

    for sec in dict.fromkeys(c.get("section", "General") for c in facts):
        rows = [c for c in facts if c.get("section", "General") == sec]
        L += [f"## {text(sec)}", ""]
        valued = [c for c in rows if c.get("value") is not None]
        if valued:
            L += ["| Claim | Value | Unit | Source | Tier |", "| --- | --- | --- | --- | --- |"]
            for c in valued:
                d = docs[c["doc_id"]]
                L.append(
                    f"| {text(c['claim']).replace('|', '/')} | {c['value']} | {c.get('unit', '')} "
                    f"| {citation(d).replace('|', '/')} | {d['tier']} |"
                )
            L.append("")
        for c in rows:
            if c.get("value") is None:
                L.append(f"- {text(c['claim'])} ({citation(docs[c['doc_id']])})")
        L += [""] if any(c.get("value") is None for c in rows) else []
        for c in rows:
            tag = ", preprint" if docs[c["doc_id"]]["tier"] == "preprint" else ""
            L += [f"> {text(c['quote'])} ({c['id']}{tag})", ""]

    L += ["## Open questions", ""]
    items = [text(i) for i in data.get("open_questions") or []]
    L += [f"- {i}" for i in items] or ["- None recorded."]

    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"{slug}.md"
    body = "\n".join(L) + f"\n\n<!-- claims sha256: {claims_digest(facts)} -->\n"
    path.write_text(f"{body}<!-- page sha256: {page_hash(body)} -->\n", encoding="utf-8")
    print(f"wrote {path.relative_to(ROOT)} ({len(facts)} facts, {excluded} excluded)")
