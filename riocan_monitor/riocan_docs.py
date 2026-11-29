"""Find the passages of RioCan's own documents that relate to an update (the "R" in RAG).

Documents (config.RIOCAN_DOCS): 2026 ESG Report and ESG Supplement, 2025 Annual Report, 2026 AIF,
Q3 2026 Report to Unitholders and financial Supplemental. PDF pages and spreadsheet rows retain their source location.
Local data is added as passages too: one per RioCan property (169, AIF schedule + leasing website) and one per
top-30 tenant, so every piece of RioCan information is embedded and searchable.

Hybrid retrieval:
1. Keyword search (BM25): good at exact terms such as "CSDS 2", "Scope 3", "BOMA BEST".
2. Embedding search (cosine similarity): good at the same meaning in different words
   ("carbon emissions" ~ "GHG").
3. Reciprocal Rank Fusion (RRF) combines the two rankings: passages ranked high by both win.
If embeddings are unavailable (no key / API error), keyword search is used alone.
"""
import hashlib
import json
import math
import os
import re
from collections import Counter
from functools import lru_cache

from config import EMBED_MODEL, RIOCAN_DOCS

INDEX_PATH = os.path.join("data", "report_index.json")
CHUNK, OVERLAP = 1000, 200      # characters per passage, overlap between neighbouring passages
RRF_K = 60                      # standard RRF constant

STOPWORDS = set(
    """a an and are as at be by for from has have in into is it its of on or our that the
    their this to was were will with we you your not which also can may more other than
    these those such been new all any about over under per within between""".split()
)


def _words(text):
    return [w for w in re.findall(r"[a-z0-9]{2,}", text.lower()) if w not in STOPWORDS]


def available_docs():
    return [d for d in RIOCAN_DOCS if os.path.exists(d["path"])]


@lru_cache(maxsize=1)
def load_passages():
    """Return source-located passages from PDFs, the ESG workbook, properties and tenants."""
    from pypdf import PdfReader
    passages = []
    for d in available_docs():
        if d["path"].lower().endswith(".xlsx"):
            passages.extend(_spreadsheet_passages(d))
            continue
        for page_no, page in enumerate(PdfReader(d["path"]).pages, start=1):
            text = " ".join((page.extract_text() or "").split())
            for i in range(0, max(len(text) - OVERLAP, 1), CHUNK - OVERLAP):
                chunk = text[i:i + CHUNK]
                if len(chunk) > 200:
                    passages.append({"doc_id": d["id"], "doc": d["name"], "page": page_no,
                                     "url": d["url"], "text": chunk})
    return passages + data_passages()


def _spreadsheet_passages(doc):
    """Keep climate-related workbook rows with sheet and cell addresses for verification."""
    from openpyxl import load_workbook

    sheets = ("Climate", "Environment", "Governance", "TCFD Content Index", "SASB Content Index")
    workbook = load_workbook(doc["path"], read_only=True, data_only=True)
    passages = []
    try:
        for sheet_name in sheets:
            if sheet_name not in workbook:
                continue
            year_context = ""
            year_context_until = 0
            for row_number, row in enumerate(workbook[sheet_name], start=1):
                cells = [(cell.coordinate, " ".join(str(cell.value).split())) for cell in row
                         if cell.value is not None and str(cell.value).strip()]
                if not cells or row_number <= 2:
                    continue  # repeated workbook title
                years = [(re.match(r"[A-Z]+", address).group(), value[:4]) for address, value in cells
                         if re.fullmatch(r"(?:19|20)\d{2}\d{0,2}", value)]
                if len(years) >= 2 and len(years) == len(cells):
                    year_context = "Reporting year columns: " + "; ".join(
                        f"{column}={year}" for column, year in years)
                    year_context_until = row_number + 8
                    continue
                if not any(re.search(r"[A-Za-z]{3,}", value) for _, value in cells):
                    continue  # numbers without their table labels are not useful evidence
                cell_range = f"{cells[0][0]}:{cells[-1][0]}" if len(cells) > 1 else cells[0][0]
                text = " | ".join(f"{address}: {value}" for address, value in cells)
                if year_context and row_number <= year_context_until:
                    text = year_context + " | " + text
                if len(text) < 35:
                    continue
                for start in range(0, len(text), CHUNK - OVERLAP):
                    chunk = text[start:start + CHUNK]
                    if len(chunk) < 35:
                        break
                    passages.append({"doc_id": doc["id"], "doc": doc["name"], "page": None,
                                     "sheet": sheet_name, "cells": cell_range, "url": doc["url"],
                                     "text": chunk})
                    if start + CHUNK >= len(text):
                        break
    finally:
        workbook.close()
    return passages


def cite(p):
    """How a passage is cited: 'Q3 2026 Report to Unitholders p. 13', or the property/tenant name."""
    if p.get("page"):
        return f"{p.get('doc', 'ESG report')} p. {p['page']}"
    if p.get("sheet"):
        return f"{p['doc']} · {p['sheet']}!{p['cells']}"
    return p.get("doc", "")


def data_passages():
    """RioCan's local data as passages too, so RAG can find them: one passage per property (AIF schedule +
    leasing website: address, coordinates, ownership, major tenants, % leased) and one per top-30 tenant."""
    from regions import aif_properties, properties
    from tenant_watch import load_tenants
    site = {p["name"]: p for p in properties()}
    out = []
    for p in aif_properties():
        s = site.get(p.get("leasing_site_name") or "", {})
        where = ", ".join(x for x in [s.get("address"), p["city"], p["province"]] if x)
        out.append({"doc_id": "properties", "doc": f"RioCan property: {p['name']}", "page": None, "text": (
            f"RioCan property {p['name']} at {where}. RioCan owns {p['ownership_pct']}%; "
            f"{p['nla_riocan_sqft']} sq ft at RioCan's share; {p['pct_leased']}% leased. "
            f"Major tenants: {', '.join(p['major_tenants']) or 'none listed'}."
            + (f" Type: {s['type']}." if s.get("type") else "")
            + (f" Coordinates {p['lat']}, {p['lng']}"
               + (" (approximate: city centre)." if str(p.get("coord_source", "")).startswith("APPROX") else ".")
               if p.get("lat") else ""))})
    for t in load_tenants()["tenants"]:
        out.append({"doc_id": "tenants", "doc": f"RioCan tenant #{t['rank']}: {t['name']}", "page": None, "text": (
            f"{t['name']} is RioCan's #{t['rank']} tenant: {t['rent_pct']}% of annualized rent"
            + (f", {t['locations']} locations, {t['nla_k_sqft']} thousand sq ft, {t['lease_term_yrs']} years of lease "
               f"term left" if t.get("locations") else "")
            + f". Brands: {', '.join(t['brands'])}.")})
    return out


# ---------- 1. keyword search (BM25) ----------
@lru_cache(maxsize=1)
def _bm25_stats():
    docs = [Counter(_words(p["text"])) for p in load_passages()]
    df = Counter(w for d in docs for w in d)
    avg_len = sum(sum(d.values()) for d in docs) / max(len(docs), 1)
    return docs, df, avg_len


def bm25_scores(query, k1=1.5, b=0.75):
    docs, df, avg_len = _bm25_stats()
    n, q = len(docs), set(_words(query))
    scores = []
    for d in docs:
        length, s = sum(d.values()), 0.0
        for w in q:
            if w in d:
                idf = math.log(1 + (n - df[w] + 0.5) / (df[w] + 0.5))
                s += idf * d[w] * (k1 + 1) / (d[w] + k1 * (1 - b + b * length / avg_len))
        scores.append(s)
    return scores


# ---------- 2. embedding search ----------
def _index_stamp():
    """Stable across ZIP extraction; invalidate when source bytes or passage logic change."""
    sources = []
    for doc in available_docs():
        digest = hashlib.sha256()
        with open(doc["path"], "rb") as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(block)
        sources.append(f"{doc['id']}:{digest.hexdigest()}")
    local_data = hashlib.sha256(
        "".join(p["text"] for p in data_passages()).encode()
    ).hexdigest()
    return "|".join(sources + [f"{EMBED_MODEL}-{CHUNK}-{OVERLAP}",
                               "workbook-year-columns-v1", f"data:{local_data}"])


def _report_vectors(rebuild=False):
    """Use the bundled index; rebuild only after an explicit build_index call."""
    from embeddings import embed
    stamp = _index_stamp()
    if os.path.exists(INDEX_PATH):
        with open(INDEX_PATH, encoding="utf-8") as f:
            idx = json.load(f)
        if idx.get("stamp") == stamp and len(idx.get("vectors", [])) == len(load_passages()):
            return idx["vectors"]
    if not rebuild:
        raise RuntimeError("Document index is missing or stale; use build_index to rebuild it explicitly")
    vectors = [[round(x, 5) for x in v] for v in embed([p["text"] for p in load_passages()])]
    with open(INDEX_PATH, "w", encoding="utf-8") as f:
        json.dump({"stamp": stamp, "vectors": vectors}, f)
    return vectors


_VEC_CACHE = {}


@lru_cache(maxsize=128)
def _query_vector(query):
    from embeddings import embed
    return embed([query])[0]


def embedding_scores(query):
    from embeddings import cosine
    if "v" not in _VEC_CACHE:
        _VEC_CACHE["v"] = _report_vectors()
    qv = _query_vector(query)
    return [cosine(qv, v) for v in _VEC_CACHE["v"]]


# ---------- 3. combine ----------
def _ranks(scores):
    order = sorted(range(len(scores)), key=lambda i: -scores[i])
    return {i: r + 1 for r, i in enumerate(order) if scores[i] > 0}


def find_relevant(update_text, top_k=4, method="hybrid", docs=None):
    """Return the top_k passages for an update. method: 'hybrid' | 'keyword' | 'embedding'.
    docs: limit to these document ids (e.g. ['esg'] for the ESG Gap Checker); None = all documents.
    Each passage gets 'retrieval' info (ranks) so the dashboard can show why it was chosen."""
    passages = load_passages()
    if not passages:
        return []
    kw = _ranks(bm25_scores(update_text))
    em = {}
    if method in ("hybrid", "embedding"):
        try:
            em = _ranks(embedding_scores(update_text))
        except Exception as e:  # no key / API problem: fall back to keywords only
            print(f"    embeddings unavailable, using keywords only ({str(e)[:80]})")
            method = "keyword"
    if method == "keyword":
        fused = {i: 1 / (RRF_K + r) for i, r in kw.items()}
    elif method == "embedding":
        fused = {i: 1 / (RRF_K + r) for i, r in em.items()}
    else:  # Reciprocal Rank Fusion
        fused = {i: (1 / (RRF_K + kw[i]) if i in kw else 0) + (1 / (RRF_K + em[i]) if i in em else 0)
                 for i in set(kw) | set(em)}
    if docs:
        fused = {i: v for i, v in fused.items() if passages[i]["doc_id"] in docs}
    best = sorted(fused, key=lambda i: -fused[i])[:top_k]
    return [{**passages[i], "retrieval": {"method": method, "keyword_rank": kw.get(i), "embedding_rank": em.get(i)}}
            for i in best]


def build_index(log=print):
    """Download any missing RioCan PDFs (official links in config.RIOCAN_DOCS), then embed all passages."""
    import requests
    for d in RIOCAN_DOCS:
        if os.path.exists(d["path"]):
            log(f"OK   {d['name']}: already in {d['path']}")
            continue
        os.makedirs(os.path.dirname(d["path"]), exist_ok=True)
        r = requests.get(d["url"], headers={"User-Agent": "MGOC50-RioCan-project (student project)"}, timeout=120)
        r.raise_for_status()
        with open(d["path"], "wb") as f:
            f.write(r.content)
        log(f"OK   {d['name']}: downloaded ({len(r.content) // 1024} KB)")
    load_passages.cache_clear()
    _bm25_stats.cache_clear()
    _VEC_CACHE.clear()
    _query_vector.cache_clear()
    passages = load_passages()
    for d in available_docs() + [{"id": "properties", "name": "RioCan properties (AIF + leasing site)"},
                                 {"id": "tenants", "name": "RioCan top-30 tenants"}]:
        log(f"     {d['name']}: {sum(1 for p in passages if p['doc_id'] == d['id'])} passages")
    vectors = _report_vectors(rebuild=True)
    log(f"Index ready: {len(passages)} passages, {len(vectors)} embeddings ({EMBED_MODEL}).")


if __name__ == "__main__":
    build_index()
