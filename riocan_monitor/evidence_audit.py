"""Check cited RioCan source locations locally without any AI or network calls.

This validates addresses and nonempty source content. It does not judge whether the
passage supports the model's interpretation or whether a standard applies.
"""
import os
import re
from functools import lru_cache
from urllib.parse import urlsplit, urlunsplit

from config import RIOCAN_DOCS

CELL_LOCATION = re.compile(r"·\s*([^·!]+)!([A-Z]+\d+(?::[A-Z]+\d+)?)\s*$")


def _source_stamp():
    details = []
    for doc in RIOCAN_DOCS:
        if os.path.exists(doc["path"]):
            stat = os.stat(doc["path"])
            details.append((doc["id"], stat.st_size, stat.st_mtime_ns))
    return tuple(details)


def audit_references(refs):
    """Return counts and repair notes for PDF pages and workbook cells in refs."""
    pairs = tuple((str(ref.get("label", "")), str(ref.get("url", ""))) for ref in refs)
    return _audit_cached(pairs, _source_stamp())


@lru_cache(maxsize=32)
def _audit_cached(pairs, _stamp):
    from openpyxl import load_workbook
    from openpyxl.utils.cell import range_boundaries
    from pypdf import PdfReader

    by_url = {doc["url"]: doc for doc in RIOCAN_DOCS}
    pdfs, workbooks = {}, {}
    problems = []
    try:
        for label, url in pairs:
            parsed = urlsplit(url)
            base = urlunsplit((parsed.scheme, parsed.netloc, parsed.path, parsed.query, ""))
            doc = by_url.get(base)
            if not doc or not os.path.exists(doc["path"]):
                problems.append({"label": label, "reason": "Source is not a bundled RioCan document"})
                continue
            if doc["path"].lower().endswith(".xlsx"):
                match = CELL_LOCATION.search(label)
                if not match:
                    problems.append({"label": label, "reason": "Workbook sheet or cells not identified"})
                    continue
                sheet_name, cells = match.group(1).strip(), match.group(2)
                if doc["path"] not in workbooks:
                    workbooks[doc["path"]] = load_workbook(doc["path"], read_only=True, data_only=True)
                workbook = workbooks[doc["path"]]
                if sheet_name not in workbook:
                    problems.append({"label": label, "reason": "Workbook sheet is missing"})
                    continue
                sheet = workbook[sheet_name]
                min_col, min_row, max_col, max_row = range_boundaries(cells)
                if (max_row > sheet.max_row or max_col > sheet.max_column or
                        not any(cell.value is not None and str(cell.value).strip()
                                for row in sheet.iter_rows(min_row=min_row, max_row=max_row,
                                                           min_col=min_col, max_col=max_col)
                                for cell in row)):
                    problems.append({"label": label, "reason": "Workbook cells are empty or out of range"})
            else:
                if not re.fullmatch(r"page=\d+", parsed.fragment):
                    problems.append({"label": label, "reason": "PDF page anchor is missing"})
                    continue
                page_number = int(parsed.fragment.split("=", 1)[1])
                labelled_page = re.search(r"\bp\.\s*(\d+)\b", label)
                if labelled_page and int(labelled_page.group(1)) != page_number:
                    problems.append({"label": label, "reason": "PDF label and page anchor disagree"})
                    continue
                if doc["path"] not in pdfs:
                    pdfs[doc["path"]] = PdfReader(doc["path"])
                reader = pdfs[doc["path"]]
                if not 1 <= page_number <= len(reader.pages) or not (reader.pages[page_number - 1].extract_text() or "").strip():
                    problems.append({"label": label, "reason": "PDF page is empty or out of range"})
    finally:
        for workbook in workbooks.values():
            workbook.close()
    return {"checked": len(pairs), "resolved": len(pairs) - len(problems), "problems": problems,
            "scope": "Source locations only; meaning and applicability are not verified."}


def baseline_references(gap):
    """Use explicit references, plus page-only citations from prepared results."""
    report = next(doc for doc in RIOCAN_DOCS if doc["id"] == "esg")
    refs = []
    for row in gap.get("results", []):
        refs.extend(row.get("evidence_refs", []))
        refs.extend({"label": f"{report['name']} p. {page}",
                     "url": f"{report['url']}#page={page}"}
                    for page in row.get("pages", []))
    return refs
