"""AMFI text parser — handles both snapshot and historical daily dump formats.

The AMFI text format is semicolon-delimited with mixed context lines:
- Header line defines the schema
- Category lines (e.g. "Open Ended Schemes(Debt Scheme - Banking and PSU Fund)")
- Fund house lines (plain text, no semicolons, not blank, not a header, not a category)
- Scheme data rows (semicolon-delimited, matching the header column count)
- Blank lines (ignored)

Two known column layouts:
- Snapshot (6 cols):  Code; ISIN Growth; ISIN Div Reinvest; Name; NAV; Date
- Historical (8 cols): Code; Name; ISIN Growth; ISIN Div Reinvest; NAV; Repurchase; Sale; Date

The parser detects the layout from the header and maps columns accordingly.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, datetime

from navall.contracts.nav_fact import NAVFact, SourceTag
from navall.contracts.scheme import Scheme

# ---------------------------------------------------------------------------
# Header detection
# ---------------------------------------------------------------------------

HEADER_MARKER = "Scheme Code;"

# Category lines look like: "Open Ended Schemes(Equity Scheme - Large Cap Fund)"
# or "Open Ended Schemes ( Income )" or "Close Ended Schemes(...)"
CATEGORY_RE = re.compile(
    r"^(Open Ended Schemes|Close Ended Schemes|Interval Fund Schemes)\s*\(\s*(.+?)\s*\)\s*$",
    re.IGNORECASE,
)


# ---------------------------------------------------------------------------
# Column layout detection
# ---------------------------------------------------------------------------


@dataclass
class ColumnLayout:
    """Maps logical fields to column indices based on the header."""

    scheme_code: int
    scheme_name: int
    isin_growth: int
    isin_div_reinvest: int
    nav: int
    repurchase: int | None
    sale: int | None
    date: int
    total_cols: int


def _detect_layout(header: str) -> ColumnLayout:
    """Detect column layout from the header line."""
    cols = [c.strip().lower() for c in header.split(";")]

    # Find key columns by name
    def find(keywords: list[str]) -> int | None:
        for i, c in enumerate(cols):
            if any(kw in c for kw in keywords):
                return i
        return None

    code_idx = 0  # always first
    name_idx = find(["scheme name"])
    nav_idx = find(["net asset value"])
    date_idx = find(["date"])
    repurchase_idx = find(["repurchase"])
    sale_idx = find(["sale"])

    # ISIN columns — find the one(s) containing "isin"
    isin_cols = [i for i, c in enumerate(cols) if "isin" in c]
    isin_growth_idx = isin_cols[0] if isin_cols else None
    isin_div_idx = isin_cols[1] if len(isin_cols) > 1 else None

    # Fallback for name: if not found by keyword, it's the column that isn't
    # scheme_code, isin, nav, repurchase, sale, or date
    if name_idx is None:
        known = {code_idx, nav_idx, date_idx, repurchase_idx, sale_idx}
        known.update(isin_cols)
        known.discard(None)
        for i in range(len(cols)):
            if i not in known:
                name_idx = i
                break

    return ColumnLayout(
        scheme_code=code_idx,
        scheme_name=name_idx or 1,
        isin_growth=isin_growth_idx if isin_growth_idx is not None else 1,
        isin_div_reinvest=isin_div_idx if isin_div_idx is not None else 2,
        nav=nav_idx or 4,
        repurchase=repurchase_idx,
        sale=sale_idx,
        date=date_idx or (len(cols) - 1),
        total_cols=len(cols),
    )


# ---------------------------------------------------------------------------
# Parse result
# ---------------------------------------------------------------------------


@dataclass
class AMFIParseResult:
    """Result of parsing a single AMFI text file."""

    schemes: list[Scheme] = field(default_factory=list)
    nav_facts: list[NAVFact] = field(default_factory=list)
    row_count: int = 0
    skipped_lines: int = 0
    errors: list[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Date parsing
# ---------------------------------------------------------------------------


def _parse_amfi_date(raw: str) -> date | None:
    """Parse DD-Mon-YYYY or DD-MM-YYYY date formats."""
    raw = raw.strip()
    for fmt in ("%d-%b-%Y", "%d-%m-%Y"):
        try:
            return datetime.strptime(raw, fmt).date()
        except ValueError:
            continue
    return None


# ---------------------------------------------------------------------------
# Row parsing
# ---------------------------------------------------------------------------


def _parse_scheme_row(
    parts: list[str],
    layout: ColumnLayout,
    fund_house: str,
    scheme_type: str,
    scheme_category: str,
    source: SourceTag,
    raw_file: str,
    now: datetime,
) -> tuple[Scheme | None, NAVFact | None, str | None]:
    """Parse a single semicolon-delimited scheme row using the detected layout."""
    if len(parts) < layout.total_cols:
        return None, None, f"expected >={layout.total_cols} columns, got {len(parts)}"

    raw_code = parts[layout.scheme_code].strip()
    if not raw_code.isdigit():
        return None, None, f"non-numeric scheme code: {raw_code!r}"

    scheme_code = int(raw_code)
    scheme_name = parts[layout.scheme_name].strip()
    isin_growth = parts[layout.isin_growth].strip() or None
    isin_div_reinvest = parts[layout.isin_div_reinvest].strip() or None
    nav_str = parts[layout.nav].strip()
    date_str = parts[layout.date].strip()

    repurchase = None
    sale = None
    if layout.repurchase is not None:
        repurchase = parts[layout.repurchase].strip() or None
    if layout.sale is not None:
        sale = parts[layout.sale].strip() or None

    # Normalize ISIN "-" to None
    if isin_growth == "-":
        isin_growth = None
    if isin_div_reinvest == "-":
        isin_div_reinvest = None

    # Skip rows with N.A. or blank NAV
    if not nav_str or nav_str.upper() in ("N.A.", "N/A", "-"):
        return None, None, None  # silently skip, not an error

    nav_date = _parse_amfi_date(date_str)
    if nav_date is None:
        return None, None, f"unparseable date: {date_str!r}"

    scheme = Scheme(
        scheme_code=scheme_code,
        scheme_name=scheme_name,
        fund_house=fund_house,
        scheme_type=scheme_type,
        scheme_category=scheme_category,
        isin_growth=isin_growth,
        isin_div_reinvestment=isin_div_reinvest,
        source_first_seen_at=now,
        source_last_seen_at=now,
    )

    nav_fact = NAVFact(
        scheme_code=scheme_code,
        nav_date=nav_date,
        nav=nav_str,
        repurchase_price=repurchase if repurchase and repurchase != "-" else None,
        sale_price=sale if sale and sale != "-" else None,
        source=source,
        raw_file=raw_file,
        ingested_at=now,
    )

    return scheme, nav_fact, None


# ---------------------------------------------------------------------------
# Main parser
# ---------------------------------------------------------------------------


def parse_amfi_text(
    text: str,
    source: SourceTag,
    raw_file: str,
) -> AMFIParseResult:
    """Parse an AMFI semicolon-delimited text dump.

    Works for both the current snapshot (NAVAll.txt) and historical daily dumps.
    Detects column layout from the header and carries forward category/fund-house context.
    """
    result = AMFIParseResult()
    now = datetime.now()

    current_scheme_type = ""
    current_category = ""
    current_fund_house = ""
    header_seen = False
    layout: ColumnLayout | None = None

    for line in text.splitlines():
        stripped = line.strip()

        # Skip blank lines
        if not stripped:
            continue

        # Detect header line
        if not header_seen and stripped.startswith(HEADER_MARKER):
            header_seen = True
            layout = _detect_layout(stripped)
            continue

        # Detect category lines
        cat_match = CATEGORY_RE.match(stripped)
        if cat_match:
            current_scheme_type = cat_match.group(1).strip()
            current_category = cat_match.group(2).strip()
            current_fund_house = ""  # reset fund house on new category
            continue

        # If header not yet seen, skip everything (preamble)
        if not header_seen or layout is None:
            result.skipped_lines += 1
            continue

        # If line has semicolons, attempt to parse as a data row
        if ";" in stripped:
            parts = stripped.split(";")
            scheme, nav_fact, err = _parse_scheme_row(
                parts,
                layout=layout,
                fund_house=current_fund_house,
                scheme_type=current_scheme_type,
                scheme_category=current_category,
                source=source,
                raw_file=raw_file,
                now=now,
            )
            if err:
                result.errors.append(f"row parse error: {err} | line: {stripped[:120]}")
                result.skipped_lines += 1
            elif scheme and nav_fact:
                result.schemes.append(scheme)
                result.nav_facts.append(nav_fact)
                result.row_count += 1
            else:
                # Silently skipped (e.g. N.A. NAV)
                result.skipped_lines += 1
            continue

        # Plain text line with no semicolons — treat as fund house name
        # (unless it looks like noise)
        if len(stripped) > 2 and not stripped.startswith("("):
            current_fund_house = stripped

    return result
