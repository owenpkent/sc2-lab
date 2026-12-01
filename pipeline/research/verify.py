"""Deterministic claim checks against the research_docs cache. No judgement, only string and
metadata comparison; whether a quote entails a claim is set by a second agent (`entailed`).
"""

import hashlib
import json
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


def claim_hash(claim):
    """Fingerprint of what an entailment verdict judged: the claim, its value and unit, the doc
    and the quote (whitespace collapsed). A verdict is only valid for the fingerprint it was
    stamped with; `verify` resets one that no longer matches."""
    parts = [claim.get(k) for k in ("claim", "value", "unit", "doc_id", "quote")]
    parts = [" ".join(p.split()) if isinstance(p, str) else p for p in parts]
    blob = json.dumps(parts, ensure_ascii=False, default=str)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()[:16]


def allowed_tiers(slug, q=None):
    """`tiers_allowed` of the question file. Fails closed: no file or no list, nothing checked."""
    if q is None:
        path = fetch.QUESTIONS / f"{slug}.yaml"
        if not path.is_file():
            raise SystemExit(f"research/questions/{slug}.yaml is missing; nothing checked.")
        q = yaml.safe_load(path.read_text(encoding="utf-8"))
    tiers = q.get("tiers_allowed")
    if not tiers or not isinstance(tiers, list):
        raise SystemExit(f"research/questions/{slug}.yaml has no tiers_allowed; nothing checked.")
    return set(tiers)


def local_checks(claim, doc, allowed):
    """The checks that need no network: doc cached, quote in its text, tier rule."""
    checks = {"doc": "ok" if doc else "fail", "quote": "fail", "tier": "fail"}
    if doc:
        quote = norm(claim.get("quote"))
        checks["quote"] = "ok" if quote and quote in norm(doc["text"]) else "fail"
        if doc["tier"] not in allowed:
            checks["tier"] = "fail"
        elif claim.get("value") is not None:
            checks["tier"] = "ok" if doc["tier"] in VALUE_TIERS else "fail"
        elif doc["tier"] == "grey":
            checks["tier"] = "ok" if "reported by" in claim.get("claim", "").lower() else "fail"
        else:
            checks["tier"] = "ok"
    return checks


def check_claim(claim, cache, allowed, doc):
    local = local_checks(claim, doc, allowed)
    doi = check_doi(doc, cache) if doc else "fail"
    return {"doc": local["doc"], "quote": local["quote"], "doi": doi, "tier": local["tier"]}


def load_claims(slug):
    path = CLAIMS / f"{slug}.yaml"
    return path, yaml.safe_load(path.read_text(encoding="utf-8"))


def manifest_path(slug):
    return fetch.RUNS / slug / "cited-docs.json"


def load_manifest(slug):
    """Tracked record of the cited documents as they were at the last `verify`: doc id to
    sha256, text kind, tier, fetch time and URL. Empty if `verify` has not written one."""
    path = manifest_path(slug)
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}


def manifest_entry(doc):
    return {k: doc[k] for k in ("sha256", "text_kind", "tier", "fetched_at", "url")}


def write_manifest(slug, docs):
    """Re-pin every cited document that is in the cache. A cited document the cache does not
    hold (a fresh checkout, a lost cache) keeps its last recorded pin, so a later refetch is
    still compared with what the claims were verified against."""
    old = load_manifest(slug)
    new = {}
    for did, d in sorted(docs.items()):
        if d:
            new[did] = manifest_entry(d)
        elif did in old:
            new[did] = old[did]
    for did in sorted(set(old) & set(new)):
        if old[did]["sha256"] != new[did]["sha256"]:
            print(
                f"NOTE cached text of {did} changed since the last verify "
                f"({old[did]['sha256'][:12]} to {new[did]['sha256'][:12]})"
            )
    if new != old:
        path = manifest_path(slug)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(new, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def verify(slug):
    allowed = allowed_tiers(slug)
    path, data = load_claims(slug)
    cache, docs, bad, reset = {}, {}, 0, []
    print(f"{'id':<12} {'doc':<5}{'quote':<7}{'doi':<5}{'tier':<5}{'verified':<9}entailed")
    for claim in data.get("claims", []):
        did = claim.get("doc_id") or ""
        if did not in docs:
            docs[did] = fetch.get_doc(did)
        checks = check_claim(claim, cache, allowed, docs[did])
        claim["checks"] = checks
        claim["verified"] = all(v in ("ok", "n/a") for v in checks.values())
        claim["entailed"] = {True: "yes", False: "no"}.get(
            claim.get("entailed"), claim.get("entailed", "unchecked")
        )
        # A verdict belongs to the claim text it judged. The first verify after a verdict stamps
        # the fingerprint; a later edit to the claim or quote sends the verdict back to unchecked.
        if claim["entailed"] in ("yes", "no"):
            if claim.get("entailed_for") in (None, claim_hash(claim)):
                claim["entailed_for"] = claim_hash(claim)
            else:
                claim["entailed"] = "unchecked"
                reset.append(claim["id"])
        if claim["entailed"] not in ("yes", "no"):
            claim.pop("entailed_for", None)
        bad += not claim["verified"]
        print(
            f"{claim['id']:<12} {checks['doc']:<5}{checks['quote']:<7}{checks['doi']:<5}"
            f"{checks['tier']:<5}{str(claim['verified']):<9}{claim['entailed']}"
        )
    path.write_text(
        yaml.safe_dump(data, sort_keys=False, allow_unicode=True, width=100), encoding="utf-8"
    )
    write_manifest(slug, docs)
    if reset:
        print(
            f"RESET entailed to unchecked on {len(reset)} claims edited since their verdict: "
            f"{', '.join(reset)}. They need a fresh entailment check. (A verdict set on a "
            "repaired claim is also reset if `verify` did not run between the repair and the "
            "verdict: run `verify` after every repair, before the re-check.)"
        )
    print(f"{len(data.get('claims', [])) - bad} verified, {bad} failed")
    return 1 if bad else 0
