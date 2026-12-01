"""Fetch sources into the research_docs cache (data/research.sqlite) and write run records.

Agents may only cite documents that are in this cache. Every document carries a tier
(primary, book, preprint, grey) and a text_kind (fulltext, abstract, page, metadata) so later
steps can tell what was actually read.

Doc ids: `arxiv:<id>` for anything with an arXiv id (so duplicates merge), `doi:<doi>`,
`openalex:W...`, `s2:<paper id>`, `web:<hash of url>`. A local PDF is stored under the id named
by `--as`; the local path is never stored.
"""

import datetime
import hashlib
import html
import io
import json
import os
import re
import sqlite3
import time
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import quote, urlparse

import requests
import yaml

ROOT = Path(__file__).resolve().parents[2]
DB = ROOT / "data" / "research.sqlite"
RUNS = ROOT / "research" / "runs"
QUESTIONS = ROOT / "research" / "questions"
UA = "sc2-lab-research/0.1"
INTERVAL = {
    "export.arxiv.org": 3.1,
    "arxiv.org": 3.1,
    "api.openalex.org": 0.2,
    "api.crossref.org": 0.2,
    "api.semanticscholar.org": 1.5,
}
_last = {}
_sleep = time.sleep
COLS = [
    "id",
    "slug",
    "source",
    "url",
    "doi",
    "arxiv",
    "title",
    "first_author",
    "year",
    "journal",
    "tier",
    "text_kind",
    "fetched_at",
    "sha256",
    "text",
]
ATOM = "{http://www.w3.org/2005/Atom}"
ARXIV_NS = "{http://arxiv.org/schemas/atom}"
ARXIV_ID = r"(?:[a-z\-]+(?:\.[A-Z]{2})?/\d{7}|\d{4}\.\d{4,5})"
TIER_RANK = {"primary": 3, "book": 3, "preprint": 2, "grey": 1}
TEXT_RANK = {"fulltext": 3, "abstract": 2, "page": 1, "metadata": 0}


def get(url, **kw):
    """GET with a per-host minimum interval, the generic User-Agent, and 429 backoff."""
    host = urlparse(url).netloc
    kw.setdefault("headers", {})["User-Agent"] = UA
    kw.setdefault("timeout", 60)
    resp = None
    for attempt in range(4):
        wait = INTERVAL.get(host, 0.5) - (time.monotonic() - _last.get(host, 0.0))
        if wait > 0:
            _sleep(wait)
        try:
            resp = requests.get(url, **kw)
        except requests.ConnectionError:
            _last[host] = time.monotonic()
            if attempt:
                raise
            _sleep(2)
            continue
        _last[host] = time.monotonic()
        if resp.status_code == 429 and attempt < 3:
            try:
                delay = float(resp.headers.get("Retry-After", ""))
            except ValueError:
                delay = 5 * 2**attempt
            print(f"  429 from {host}, backing off {min(delay, 60):.0f}s", flush=True)
            _sleep(min(delay, 60))
            continue
        if resp.status_code >= 500 and not attempt:
            _sleep(2)
            continue
        break
    resp.raise_for_status()
    return resp


def clean(text):
    """Strip tags and entities, collapse whitespace."""
    text = re.sub(r"<[^>]+>", "", html.unescape(text or ""))
    return re.sub(r"\s+", " ", text).strip()


def connect():
    DB.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DB)
    cols = ", ".join(f"{c} TEXT PRIMARY KEY" if c == "id" else f"{c} TEXT" for c in COLS)
    con.execute(f"CREATE TABLE IF NOT EXISTS research_docs ({cols})")
    return con


def tier_for(*, book=False, venue=False, preprint=False):
    """Tier rule. book: a book or chapter. venue: peer-reviewed journal or conference.
    preprint: only a repository (arXiv) copy. Anything else is grey."""
    if book:
        return "book"
    if venue:
        return "primary"
    return "preprint" if preprint else "grey"


def is_arxiv_doi(doi):
    return (doi or "").lower().startswith("10.48550/")


def make_doc(id, source, tier, text_kind, text, **meta):
    doc = dict.fromkeys(COLS)
    doc.update(meta, id=id, source=source, tier=tier, text_kind=text_kind, text=text)
    doc["doi"] = (doc["doi"] or "").lower() or None
    if is_arxiv_doi(doc["doi"]):  # DataCite DOI of the arXiv copy; the arxiv id is the identity
        doc["doi"] = None
    doc["fetched_at"] = datetime.datetime.now(datetime.UTC).isoformat(timespec="seconds")
    doc["sha256"] = hashlib.sha256(text.encode("utf-8")).hexdigest()
    return doc


def _insert(con, doc):
    con.execute(
        f"INSERT INTO research_docs ({', '.join(COLS)}) VALUES ({', '.join('?' * len(COLS))})",
        [doc[c] for c in COLS],
    )


def store(con, doc, slug):
    """Insert a doc, deduping by id, DOI or arXiv id. Returns (doc_id, 'new'|'dup'|'upgraded').

    The slug column holds a comma-separated set, so one cached document can serve several
    questions. The first copy stored wins and later copies only add their slug, unless the
    later copy has more text (full text over abstract over metadata): then it replaces the
    stored row, keeps every slug, and a warning names the old id when it changed so claims
    citing it can be repointed (verify fails on them until they are). A later copy with a
    better tier (a venue found for a preprint) lifts the stored tier and venue.
    """
    keys = [(k, doc[k]) for k in ("doi", "arxiv") if doc.get(k)]
    where = " OR ".join(["id = ?"] + [f"{k} = ?" for k, _ in keys])
    cur = con.execute(
        f"SELECT * FROM research_docs WHERE {where}", [doc["id"]] + [v for _, v in keys]
    )
    names = [d[0] for d in cur.description]
    rows = [dict(zip(names, r, strict=True)) for r in cur.fetchall()]
    if rows:
        old = rows[0]
        slugs = set(filter(None, old["slug"].split(",")))
        slugs.add(slug)
        better_tier = TIER_RANK[doc["tier"]] > TIER_RANK[old["tier"]]
        if TEXT_RANK.get(doc["text_kind"], 0) > TEXT_RANK.get(old["text_kind"], 0):
            con.execute("DELETE FROM research_docs WHERE id = ?", (old["id"],))
            doc["slug"] = ",".join(sorted(slugs))
            for k in ("doi", "arxiv", "journal"):
                doc[k] = doc[k] or old[k]
            if TIER_RANK[old["tier"]] > TIER_RANK[doc["tier"]]:
                doc["tier"] = old["tier"]
            _insert(con, doc)
            con.commit()
            if old["id"] != doc["id"]:
                print(
                    f"  WARN upgraded {old['id']} ({old['text_kind']}) to {doc['id']} "
                    f"({doc['text_kind']}); repoint claims citing {old['id']} "
                    f"(slugs: {doc['slug']})",
                    flush=True,
                )
            return doc["id"], "upgraded"
        if better_tier:
            con.execute(
                "UPDATE research_docs SET tier = ?, journal = COALESCE(?, journal) WHERE id = ?",
                (doc["tier"], doc["journal"], old["id"]),
            )
        con.execute(
            "UPDATE research_docs SET slug = ? WHERE id = ?", (",".join(sorted(slugs)), old["id"])
        )
        con.commit()
        return old["id"], "dup"
    doc["slug"] = slug
    _insert(con, doc)
    con.commit()
    return doc["id"], "new"


def slug_docs(con, slug):
    rows = con.execute(
        "SELECT id, slug, tier, text_kind, year, title, sha256 FROM research_docs "
        "ORDER BY tier, year DESC, id"
    ).fetchall()
    return [r for r in rows if slug in r[1].split(",")]


def first_author(names):
    """['Ada Lovelace', ...] -> 'Lovelace et al.' (family name is the last token)."""
    names = [n for n in names if n]
    if not names:
        return None
    return names[0].split()[-1] + (" et al." if len(names) > 1 else "")


# ---------- arXiv ----------


def norm_arxiv_id(s):
    """Bare arXiv id without version or prefix, or None."""
    s = re.sub(r"^(?:arxiv:|https?://arxiv\.org/(?:abs|pdf)/)", "", s.strip(), flags=re.I)
    s = re.sub(r"\.pdf$", "", s)
    m = re.fullmatch(rf"({ARXIV_ID})(?:v\d+)?", s)
    return m.group(1) if m else None


def arxiv_query(q):
    """Free words become `all:w AND all:w`; a query with a field prefix or quotes is kept."""
    if re.search(r'[:"]', q):
        return q
    return " AND ".join(f"all:{w}" for w in q.split())


def _arxiv_doc(entry, text=None, kind="abstract", version=""):
    aid = norm_arxiv_id(entry.findtext(f"{ATOM}id") or "")
    if not aid:
        return None
    title = clean(entry.findtext(f"{ATOM}title"))
    abstract = clean(entry.findtext(f"{ATOM}summary"))
    authors = [clean(a.findtext(f"{ATOM}name")) for a in entry.findall(f"{ATOM}author")]
    if text is not None:
        body = f"{title}\n{', '.join(authors)}\n{text}"
    elif abstract:
        body = f"{title}\n{abstract}"
    else:
        return None
    return make_doc(
        f"arxiv:{aid}",
        "arXiv",
        "preprint",
        kind,
        body,
        url=f"https://arxiv.org/abs/{aid}{version}",
        doi=entry.findtext(f"{ARXIV_NS}doi"),
        arxiv=aid,
        title=title,
        first_author=first_author(authors),
        year=(entry.findtext(f"{ATOM}published") or "")[:4],
        journal=clean(entry.findtext(f"{ARXIV_NS}journal_ref")) or None,
    )


def _arxiv_entries(params):
    root = ET.fromstring(get("https://export.arxiv.org/api/query", params=params).content)
    return root.findall(f"{ATOM}entry")


def seed_arxiv(query, n):
    entries = _arxiv_entries(
        {
            "search_query": arxiv_query(query),
            "start": 0,
            "max_results": n,
            "sortBy": "relevance",
        }
    )
    return len(entries), [d for d in map(_arxiv_doc, entries) if d]


# ---------- OpenAlex ----------


def _oa_abstract(inv):
    words = {p: w for w, positions in (inv or {}).items() for p in positions}
    return " ".join(words[i] for i in sorted(words))


def _oa_arxiv_id(w):
    """arXiv id of an OpenAlex work from its DOI or any location URL, else None."""
    urls = [w.get("doi") or ""]
    for loc in w.get("locations") or []:
        urls += [loc.get("landing_page_url") or "", loc.get("pdf_url") or ""]
    for u in urls:
        m = re.search(rf"(?:arxiv\.org/(?:abs|pdf)/|10\.48550/arxiv\.)({ARXIV_ID})", u, re.I)
        if m:
            return norm_arxiv_id(m.group(1))
    return None


def oa_tier(w):
    """Tier of an OpenAlex work: a journal or conference location makes it primary, a
    repository-only article is a preprint, books are books, the rest grey."""
    wtype = w.get("type") or ""
    locs = list(w.get("locations") or [])
    if w.get("primary_location"):
        locs.append(w["primary_location"])
    stypes = {(loc.get("source") or {}).get("type") for loc in locs}
    return tier_for(
        book=wtype in ("book", "book-chapter"),
        venue=wtype != "preprint" and bool(stypes & {"journal", "conference"}),
        preprint=wtype in ("preprint", "article", "review", "proceedings-article")
        or "repository" in stypes,
    )


def seed_openalex(query, n):
    works = get("https://api.openalex.org/works", params={"search": query, "per-page": n}).json()[
        "results"
    ]
    docs = []
    for w in works:
        abstract = _oa_abstract(w.get("abstract_inverted_index"))
        if not abstract or not w.get("title"):
            continue
        aid = _oa_arxiv_id(w)
        doi = (w.get("doi") or "").replace("https://doi.org/", "") or None
        loc = (w.get("primary_location") or {}).get("source") or {}
        names = [(a.get("author") or {}).get("display_name") for a in w.get("authorships") or []]
        wid = w["id"].rsplit("/", 1)[-1]
        docs.append(
            make_doc(
                f"arxiv:{aid}" if aid else f"openalex:{wid}",
                "OpenAlex",
                oa_tier(w),
                "abstract",
                f"{w['title']}\n{abstract}",
                url=f"https://arxiv.org/abs/{aid}" if aid else w["id"],
                doi=doi,
                arxiv=aid,
                title=w["title"],
                first_author=first_author(names),
                year=str(w.get("publication_year") or ""),
                journal=loc.get("display_name") if loc.get("type") != "repository" else None,
            )
        )
    return len(works), docs


# ---------- Crossref ----------


def crossref_tier(item):
    t = item.get("type") or ""
    return tier_for(
        book=t in ("book", "monograph", "edited-book", "book-chapter", "reference-book"),
        venue=t in ("journal-article", "proceedings-article"),
        preprint=t == "posted-content",
    )


def _crossref_doc(item):
    title = clean((item.get("title") or [""])[0])
    journal = (item.get("container-title") or [None])[0]
    year = str(((item.get("issued") or {}).get("date-parts") or [[None]])[0][0] or "")
    names = [
        f"{a.get('given', '')} {a['family']}".strip()
        for a in item.get("author", [])
        if a.get("family")
    ]
    text = (
        f"{title}\n{journal or ''} {year}\nDOI {item['DOI']}\n{clean(item.get('abstract'))}".strip()
    )
    doi = item["DOI"].lower()
    return make_doc(
        f"doi:{doi}",
        "Crossref",
        crossref_tier(item),
        "abstract" if item.get("abstract") else "metadata",
        text,
        url=f"https://doi.org/{doi}",
        doi=doi,
        title=title,
        first_author=first_author(names),
        year=year,
        journal=journal,
    )


def seed_crossref(query, n):
    items = get("https://api.crossref.org/works", params={"query": query, "rows": n}).json()[
        "message"
    ]["items"]
    return len(items), [_crossref_doc(i) for i in items if i.get("title")]


# ---------- Semantic Scholar ----------

S2_FIELDS = "title,abstract,year,externalIds,venue,publicationTypes,authors"


def s2_tier(p):
    types = set(p.get("publicationTypes") or [])
    venue = (p.get("venue") or "").strip()
    on_arxiv = bool((p.get("externalIds") or {}).get("ArXiv"))
    has_venue = bool(venue) and venue.lower().replace(".", "") not in ("arxiv", "arxivorg")
    return tier_for(book="Book" in types, venue=has_venue, preprint=on_arxiv)


def env_value(name, path=None):
    """`name` from the environment, else from a `NAME=value` line in the gitignored repo-root
    `.env`. Blank lines and `#` comments are skipped; surrounding quotes are stripped."""
    if os.environ.get(name):
        return os.environ[name]
    path = path or ROOT / ".env"
    if not path.is_file():
        return None
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        k = k.strip().removeprefix("export ").strip()
        if k == name:
            return v.strip().strip("'\"") or None
    return None


def seed_semanticscholar(query, n):
    """Graph API paper search. Uses `S2_API_KEY` from the environment or `.env` if set (1
    request a second), otherwise the shared keyless pool. A 429 is retried with backoff in
    `get`; if it persists the seed fails, is recorded with its error, and the fetch carries on."""
    key = env_value("S2_API_KEY")  # optional; never stored or logged
    data = get(
        "https://api.semanticscholar.org/graph/v1/paper/search",
        params={"query": query, "limit": n, "fields": S2_FIELDS},
        headers={"x-api-key": key} if key else {},
    ).json()
    papers = data.get("data") or []
    docs = []
    for p in papers:
        if not p.get("abstract") or not p.get("title"):
            continue
        ext = p.get("externalIds") or {}
        aid = norm_arxiv_id(ext.get("ArXiv") or "")
        names = [a.get("name") for a in p.get("authors") or []]
        venue = (p.get("venue") or "").strip()
        tier = s2_tier(p)
        if aid:
            url = f"https://arxiv.org/abs/{aid}"
        else:
            url = f"https://www.semanticscholar.org/paper/{p['paperId']}"
        docs.append(
            make_doc(
                f"arxiv:{aid}" if aid else f"s2:{p['paperId']}",
                "Semantic Scholar",
                tier,
                "abstract",
                f"{p['title']}\n{p['abstract']}",
                url=url,
                doi=ext.get("DOI"),
                arxiv=aid,
                title=p["title"],
                first_author=first_author(names),
                year=str(p.get("year") or ""),
                journal=venue if tier in ("primary", "book") and venue else None,
            )
        )
    return len(papers), docs


# ---------- Run ----------


def run_seed(seed, n):
    fn = {
        "arxiv": seed_arxiv,
        "openalex": seed_openalex,
        "crossref": seed_crossref,
        "semanticscholar": seed_semanticscholar,
    }[seed["source"]]
    return fn(seed["query"], n)


def write_reading_list(con, slug):
    d = RUNS / slug
    d.mkdir(parents=True, exist_ok=True)
    lines = [
        f"# Reading list: {slug}",
        "",
        "Only these documents may be cited. Read with `show <doc_id> --find TERM`.",
        "",
        "| doc id | tier | kind | year | title |",
        "| --- | --- | --- | --- | --- |",
    ]
    for did, _, tier, kind, year, title, _ in slug_docs(con, slug):
        title = (title or "").replace("|", "/").replace(chr(0x2014), " - ")
        lines.append(f"| {did} | {tier} | {kind} | {year or ''} | {title} |")
    (d / "reading-list.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def fetch(question_path):
    q = yaml.safe_load(Path(question_path).read_text(encoding="utf-8"))
    slug = q["slug"]
    con = connect()
    record = {
        "slug": slug,
        "date": datetime.date.today().isoformat(),
        "seeds": [],
        "found": 0,
        "new": 0,
        "duplicates": 0,
        "excluded_no_text": 0,
    }
    out = RUNS / slug
    out.mkdir(parents=True, exist_ok=True)
    log = out / f"{record['date']}.json"

    def save(complete):
        # Written after every seed, so an interrupted fetch still leaves a usable record.
        record["complete"] = complete
        log.write_text(json.dumps(record, indent=1) + "\n", encoding="utf-8")

    total = len(q["seeds"])
    save(False)
    for i, seed in enumerate(q["seeds"], 1):
        n = seed.get("max_docs", 10)
        print(f"seed {i}/{total} {seed['source']}: {seed['query']}", flush=True)
        try:
            found, docs = run_seed(seed, n)
        except Exception as exc:
            print(f"  WARN failed: {exc}", flush=True)
            record["seeds"].append({**seed, "error": str(exc)})
            save(False)
            continue
        new = 0
        for doc in docs:
            _, status = store(con, doc, slug)
            new += status == "new"
            record["duplicates"] += status in ("dup", "upgraded")
        record["found"] += found
        record["new"] += new
        record["excluded_no_text"] += max(0, found - len(docs))
        record["seeds"].append({**seed, "found": found, "stored": len(docs), "new": new})
        print(f"  found {found}, stored {len(docs)}, new {new}", flush=True)
        save(False)
    docs = slug_docs(con, slug)
    record["docs_total"] = len(docs)
    record["fulltext"] = sum(d[3] == "fulltext" for d in docs)
    record["abstract_only"] = sum(d[3] == "abstract" for d in docs)
    record["docs"] = {d[0]: {"tier": d[2], "kind": d[3], "sha256": d[6]} for d in docs}
    save(True)
    write_reading_list(con, slug)
    print(
        f"{len(docs)} docs cached ({record['fulltext']} fulltext, "
        f"{record['abstract_only']} abstract)",
        flush=True,
    )


# ---------- PDF text ----------


def pages_to_text(pages):
    """One paragraph per line, with a [page N] line before each page. A hyphen at a line end
    before a lower-case letter is dropped (a word broken by the typesetter)."""
    out = []
    for i, page in enumerate(pages, 1):
        paras = [p for p in re.split(r"\n\s*\n", page or "") if p.strip()]
        if not paras:
            continue
        out.append(f"[page {i}]")
        for p in paras:
            p = re.sub(r"-\n\s*(?=[a-z])", "", p.strip())
            out.append(re.sub(r"\s+", " ", p))
    return "\n".join(out)


def pdf_text(data):
    """Text of PDF bytes via pypdf."""
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(data), strict=False)
    return pages_to_text([p.extract_text() or "" for p in reader.pages])


def read_pdf_file(path):
    return pdf_text(Path(path).read_bytes())


# ---------- add one document ----------


class _Text(HTMLParser):
    def __init__(self):
        super().__init__()
        self.skip, self.parts, self.title, self._in_title = 0, [], "", False

    def handle_starttag(self, tag, attrs):
        self.skip += tag in ("script", "style", "noscript")
        self._in_title = tag == "title"
        if tag in ("p", "div", "br", "li", "h1", "h2", "h3", "tr"):
            self.parts.append("\n")

    def handle_endtag(self, tag):
        self.skip -= tag in ("script", "style", "noscript")
        self._in_title = False

    def handle_data(self, data):
        if self._in_title:
            self.title += data
        if not self.skip:
            self.parts.append(data)


def add_page(url):
    parser = _Text()
    resp = get(url)
    if "charset" not in resp.headers.get("content-type", "").lower():
        # requests falls back to ISO-8859-1 without a declared charset, which garbles UTF-8.
        resp.encoding = resp.apparent_encoding or "utf-8"
    parser.feed(resp.text)
    lines = (re.sub(r"\s+", " ", ln).strip() for ln in "".join(parser.parts).splitlines())
    text = "\n".join(ln for ln in lines if ln)
    host = urlparse(url).netloc
    return make_doc(
        f"web:{hashlib.sha256(url.encode()).hexdigest()[:12]}",
        host,
        "grey",
        "page",
        text,
        url=url,
        title=clean(parser.title) or url,
        first_author=host,
    )


def _thin(body):
    return len(re.sub(r"\[page \d+\]|\s", "", body)) < 500


def arxiv_fulltext_doc(aid, pdf=None):
    """Doc for an arXiv id with the PDF full text; falls back to the abstract if the PDF fails.
    `pdf` is text already read from a local file. A PDF fetched here is the version the API
    names as current, and the stored URL carries that version (`.../abs/<id>v3`), so the text
    that was read can be found again after a later revision. A local PDF's version is unknown."""
    entries = _arxiv_entries({"id_list": aid})
    if not entries:
        raise SystemExit(f"arXiv has no record of {aid}")
    entry = entries[0]
    m = re.search(r"v\d+$", (entry.findtext(f"{ATOM}id") or "").strip())
    version = m.group(0) if m and pdf is None else ""
    try:
        if pdf is None:
            pdf = pdf_text(get(f"https://arxiv.org/pdf/{aid}{version}").content)
        body = pdf
    except Exception as exc:
        print(f"  PDF failed for {aid}, storing the abstract: {exc}", flush=True)
        body = ""
    if _thin(body):
        return _arxiv_doc(entry)
    return _arxiv_doc(entry, text=body, kind="fulltext", version=version)


def doi_doc(doi):
    """Crossref record for a DOI; an abstract missing there is looked up in OpenAlex."""
    doc = _crossref_doc(get(f"https://api.crossref.org/works/{quote(doi)}").json()["message"])
    if doc["text_kind"] == "metadata":
        try:
            works = get(
                "https://api.openalex.org/works", params={"filter": f"doi:{doi}"}
            ).json()["results"]
            abstract = _oa_abstract(works[0].get("abstract_inverted_index")) if works else ""
            if abstract:
                doc["text"] += "\n" + abstract
                doc["text_kind"] = "abstract"
                doc["sha256"] = hashlib.sha256(doc["text"].encode("utf-8")).hexdigest()
        except Exception as exc:
            print(f"  OpenAlex abstract lookup failed for {doi}: {exc}", flush=True)
    return doc


def pdf_doc(path, as_ref):
    """Doc from a local PDF, stored under the citable identity `as_ref` (doi: or arxiv:).
    The local path is read here and goes no further."""
    if not as_ref:
        raise SystemExit("pdf: needs --as doi:<doi> or --as arxiv:<id> naming the citable identity")
    kind, _, val = as_ref.strip().partition(":")
    if kind not in ("doi", "arxiv"):
        raise SystemExit("--as must be doi:<doi> or arxiv:<id>")
    body = read_pdf_file(path)
    if _thin(body):
        raise SystemExit("the PDF has no text layer (or almost none); nothing stored")
    if kind == "arxiv":
        aid = norm_arxiv_id(val)
        if not aid:
            raise SystemExit(f"not an arXiv id: {val}")
        return arxiv_fulltext_doc(aid, pdf=body)
    doc = doi_doc(val.lower())
    doc["text"] = f"{doc['text']}\n{body}"
    doc["text_kind"] = "fulltext"
    doc["sha256"] = hashlib.sha256(doc["text"].encode("utf-8")).hexdigest()
    return doc


def add_supplement(slug, path, as_ref):
    """Append a local supplementary text file (pseudocode, a text appendix) to the cached
    full-text doc `as_ref`, after a `[supplementary file <name>]` marker line. The doc keeps
    its id, tier and DOI, so claims can quote the supplement under the paper's own identity.
    Only the file's base name is stored (name it as the publisher does); the path goes no
    further. Refuses a doc that is missing or not full text, and a file already appended."""
    if not as_ref:
        raise SystemExit("supp: needs --as <doc id> naming the cached paper it belongs to")
    did = as_ref.strip()
    d = get_doc(did)
    if not d:
        raise SystemExit(f"not in cache: {did}; add the paper itself first")
    if d["text_kind"] != "fulltext":
        raise SystemExit(f"{did} is {d['text_kind']}, not fulltext; add its full text first")
    p = Path(path)
    marker = f"[supplementary file {p.name}]"
    if marker in d["text"]:
        raise SystemExit(f"{p.name} is already appended to {did}")
    body = p.read_text(encoding="utf-8").replace("\r\n", "\n").strip()
    if _thin(body):
        raise SystemExit("the file has no text (or almost none); nothing stored")
    text = f"{d['text']}\n{marker}\n{body}"
    slugs = set(filter(None, (d["slug"] or "").split(","))) | {slug}
    con = connect()
    con.execute(
        "UPDATE research_docs SET text = ?, sha256 = ?, slug = ? WHERE id = ?",
        (text, hashlib.sha256(text.encode("utf-8")).hexdigest(), ",".join(sorted(slugs)), did),
    )
    con.commit()
    write_reading_list(con, slug)
    print(f"appended: {marker} to {did} [{d['tier']}/fulltext] {d['title']}")


def add(slug, ref, as_ref=None):
    ref = ref.strip()
    kind, _, val = ref.partition(":")
    if kind == "supp":
        return add_supplement(slug, val, as_ref)
    con = connect()
    if ref.startswith("http"):
        doc = add_page(ref)
    elif kind == "arxiv":
        aid = norm_arxiv_id(ref)
        if not aid:
            raise SystemExit(f"not an arXiv id: {ref}")
        doc = arxiv_fulltext_doc(aid)
    elif kind == "doi":
        doc = doi_doc(val.lower())
    elif kind == "pdf":
        doc = pdf_doc(val, as_ref)
    else:
        raise SystemExit(f"unknown id form: {ref}")
    if not doc:
        raise SystemExit("nothing fetched")
    did, status = store(con, doc, slug)
    write_reading_list(con, slug)
    print(f"{status}: {did} [{doc['tier']}/{doc['text_kind']}] {doc['title']}")


# ---------- show ----------


def get_doc(did):
    con = connect()
    con.row_factory = sqlite3.Row
    row = con.execute("SELECT * FROM research_docs WHERE id = ?", (did,)).fetchone()
    return dict(row) if row else None


def _windows(text, term, width):
    """Merged (start, end) spans of `width` characters centred on each match of term."""
    half = width // 2
    spans = []
    for m in re.finditer(re.escape(term), text, re.IGNORECASE):
        a, b = max(0, m.start() - half), min(len(text), m.end() + half)
        if spans and a <= spans[-1][1]:
            spans[-1][1] = max(spans[-1][1], b)
        else:
            spans.append([a, b])
    return spans


def _snippet(text, term, width):
    out = []
    for a, b in _windows(text, term, width):
        out.append(("..." if a else "") + text[a:b] + ("..." if b < len(text) else ""))
    return " ".join(out)


def show(did, term=None, context=0, width=300):
    d = get_doc(did)
    if not d:
        raise SystemExit(f"not in cache: {did}")
    for k in COLS[:-1]:
        print(f"{k}: {d[k]}")
    if not term:
        print("\n" + d["text"])
        return
    lines = d["text"].splitlines()
    hits = [i for i, ln in enumerate(lines) if term.lower() in ln.lower()]
    print(f"\n{len(hits)} paragraphs contain {term!r}\n")
    shown = set()
    for i in hits:
        for j in range(max(0, i - context), min(len(lines), i + context + 1)):
            if j not in shown:
                if j in hits:
                    body = _snippet(lines[j], term, width)
                else:
                    body = lines[j][:width] + ("..." if len(lines[j]) > width else "")
                print(f"[{j}] {body}\n")
                shown.add(j)


def find_all(term, slug=None, limit=20):
    """List cached documents whose text mentions term, most matches first."""
    con = connect()
    rows = con.execute(
        "SELECT id, slug, tier, text_kind, title, text FROM research_docs WHERE text LIKE ?",
        (f"%{term}%",),
    ).fetchall()
    hits = []
    for did, slugs, tier, kind, title, text in rows:
        if slug and slug not in (slugs or "").split(","):
            continue
        n = len(re.findall(re.escape(term), text, re.IGNORECASE))
        if n:
            hits.append((n, did, tier, kind, title, text))
    hits.sort(key=lambda h: (-h[0], h[1]))
    print(f"{len(hits)} documents contain {term!r}")
    for n, did, tier, kind, title, text in hits[:limit]:
        first = _windows(text, term, 100)[0]
        snip = text[first[0] : first[1]].replace("\n", " ")
        snip = ("..." if first[0] else "") + snip + ("..." if first[1] < len(text) else "")
        print(f"{did} | {tier} | {kind} | {(title or '')[:50]} | {n} | {snip}")


def setup_console():
    """Force UTF-8 output where supported; never raise."""
    import sys

    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]
        except (AttributeError, ValueError, OSError):
            pass
