"""Deterministic claim checks against the research_docs cache. No judgement, only string and
metadata comparison; whether a quote entails a claim is set by a second agent (`entailed`).
"""

import re
import unicodedata

import yaml

from . import fetch

ROOT = fetch.ROOT
CLAIMS = ROOT / "research" / "claims"
VALUE_TIERS = {"primary", "book", "preprint"}
_DASHES = dict.fromkeys(map(ord, "\u2010\u2011\u2012\u2013\u2014\u2015\u2212"), "-")
_QUOTES = {ord(c): "'" for c in "\u2018\u2019\u201a\u2032"} | {
    ord(c): '"' for c in "\u201c\u201d\u201e\u2033"
}


def norm(s):
    """Normalise for quote matching: unicode form, dashes, quotes, case, whitespace.

    Soft hyphens are dropped: publisher titles and PDF text carry them as invisible
    line-break hints, so a quote typed without them would otherwise never match.
    """
    s = unicodedata.normalize("NFKC", s or "").replace("\u00ad", "")
    s = s.translate(_DASHES).translate(_QUOTES)
    return re.sub(r"\s+", " ", s).strip().lower()


def tokens(s):
    # Join hyphenated fragments before splitting, so a title hyphenated across a line
    # break yields the same tokens as the unbroken form.
    return set(re.findall(r"[a-z0-9]+", re.sub(r"(?<=\w)-(?=\w)", "", norm(s))))


def resolve_doi(doi, cache):
    """Return (title, year) for a DOI from Crossref, or None."""
    if doi in cache:
        return cache[doi]
    result = None
    try:
        msg = fetch.get(f"https://api.crossref.org/works/{doi}").json()["message"]
        year = ((msg.get("issued") or {}).get("date-parts") or [[None]])[0][0]
        result = ((msg.get("title") or [""])[0], year)
    except Exception:
        pass
    cache[doi] = result
    return result


def check_doi(doc, cache):
    if not doc.get("doi") or fetch.is_arxiv_doi(doc["doi"]):
        return "n/a"
    found = resolve_doi(doc["doi"], cache)
    if not found:
        return "fail"
    title, year = found
    a, b = tokens(doc.get("title")), tokens(title)
    if not a or not b or len(a & b) / min(len(a), len(b)) <= 0.8:
        return "fail"
    if doc.get("year") and year and abs(int(doc["year"]) - int(year)) > 1:
        return "fail"
    return "ok"


def check_claim(claim, cache):
    doc = fetch.get_doc(claim.get("doc_id") or "")
    checks = {"doc": "ok" if doc else "fail", "quote": "fail", "doi": "fail", "tier": "fail"}
    if doc:
        quote = norm(claim.get("quote"))
        checks["quote"] = "ok" if quote and quote in norm(doc["text"]) else "fail"
        checks["doi"] = check_doi(doc, cache)
        if claim.get("value") is not None:
            checks["tier"] = "ok" if doc["tier"] in VALUE_TIERS else "fail"
        elif doc["tier"] == "grey":
            checks["tier"] = "ok" if "reported by" in claim.get("claim", "").lower() else "fail"
        else:
            checks["tier"] = "ok"
    return checks


def load_claims(slug):
    path = CLAIMS / f"{slug}.yaml"
    return path, yaml.safe_load(path.read_text(encoding="utf-8"))


def verify(slug):
    path, data = load_claims(slug)
    cache, bad = {}, 0
    print(f"{'id':<12} {'doc':<5}{'quote':<7}{'doi':<5}{'tier':<5}{'verified':<9}entailed")
    for claim in data.get("claims", []):
        checks = check_claim(claim, cache)
        claim["checks"] = checks
        claim["verified"] = all(v in ("ok", "n/a") for v in checks.values())
        claim["entailed"] = {True: "yes", False: "no"}.get(
            claim.get("entailed"), claim.get("entailed", "unchecked")
        )
        bad += not claim["verified"]
        print(
            f"{claim['id']:<12} {checks['doc']:<5}{checks['quote']:<7}{checks['doi']:<5}"
            f"{checks['tier']:<5}{str(claim['verified']):<9}{claim['entailed']}"
        )
    path.write_text(
        yaml.safe_dump(data, sort_keys=False, allow_unicode=True, width=100), encoding="utf-8"
    )
    print(f"{len(data.get('claims', [])) - bad} verified, {bad} failed")
    return 1 if bad else 0
