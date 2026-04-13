"""Build per-fund NAV timeseries parquet files from existing month-partitioned data.

Reads all nav_history partitions, filters for specific ISINs, and writes
one parquet file per fund containing its full NAV history across all dates.

Output: data/curated/fund_nav_timeseries/<isin>/data.parquet
"""

from __future__ import annotations

import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent

# ---------------------------------------------------------------------------
# Target funds — ISINs from MF_FUNDS and HYBRID_FUNDS
# ---------------------------------------------------------------------------

MF_FUNDS = {
    "large_cap": [
        {"isin": "INF179K01608", "scheme_name": "HDFC Flexicap Fund"},
        {"isin": "INF879O01019", "scheme_name": "Parag Parikh Flexi Cap Fund"},
        {"isin": "INF109K01480", "scheme_name": "ICICI Prudential Equity & Debt Fund"},
        {"isin": "INF204K01562", "scheme_name": "Nippon India Large Cap Fund"},
        {"isin": "INF204KC1550", "scheme_name": "Nippon India Nifty Alpha Low Volatility 30 Index Fund"},
        {"isin": "INF204KB19Y8", "scheme_name": "Nippon India Nifty 50 Value 20 Index Fund"},
    ],
    "flexi_multi_cap": [
        {"isin": "INF179K01574", "scheme_name": "HDFC Focused 30 Fund"},
        {"isin": "INF204K01489", "scheme_name": "Nippon India Multi Cap Fund"},
        {"isin": "INF109K01431", "scheme_name": "ICICI Prudential Large & Mid Cap Fund"},
        {"isin": "INF109KC1RE6", "scheme_name": "ICICI Prudential India Opportunities Fund"},
    ],
    "mid_cap": [
        {"isin": "INF843K01013", "scheme_name": "Edelweiss Midcap Fund"},
        {"isin": "INF204K01323", "scheme_name": "Nippon India Growth Fund"},
        {"isin": "INF247L01411", "scheme_name": "Motilal Oswal Midcap Fund"},
        {"isin": "INF179K01CR2", "scheme_name": "HDFC Mid-Cap Opportunities Fund"},
        {"isin": "INF754K01PZ7", "scheme_name": "Edelweiss Nifty Midcap150 Momentum 50 Index Fund"},
    ],
    "small_cap": [
        {"isin": "INF205K011T7", "scheme_name": "Invesco India Small Cap Fund"},
        {"isin": "INF194KB1AJ8", "scheme_name": "Bandhan Small Cap Fund"},
        {"isin": "INF204K01HY3", "scheme_name": "Nippon India Small Cap Fund"},
        {"isin": "INF179KA1RZ8", "scheme_name": "HDFC Small Cap Fund"},
        {"isin": "INF247L01BR7", "scheme_name": "Motilal Oswal Nifty Microcap 250 Index Fund"},
    ],
    "dyn_asset_alloc_bal_adv": [
        {"isin": "INF109K01BH2", "scheme_name": "ICICI Prudential Balanced Advantage Fund"},
        {"isin": "INF109K01761", "scheme_name": "ICICI Prudential Multi-Asset Fund"},
        {"isin": "INF204KB16V0", "scheme_name": "Nippon India Multi Asset Allocation Fund"},
        {"isin": "INF179K01830", "scheme_name": "HDFC Balanced Advantage Fund"},
        {"isin": "INF209KB12R6", "scheme_name": "Aditya Birla Sun Life Multi Asset Allocation Fund"},
    ],
}

HYBRID_FUNDS = {
    "debt_arbitrage": [
        {"isin": "INF194K01SE5", "scheme_name": "Bandhan Income Plus Arbitrage FOF"},
        {"isin": "INF109K01811", "scheme_name": "ICICI Prudential Income Plus Arbitrage Active FOF"},
        {"isin": "INF174KA1KG8", "scheme_name": "Kotak Income Plus Arbitrage FOF"},
        {"isin": "INF754K01RO7", "scheme_name": "Edelweiss Multi Asset Allocation Fund"},
        {"isin": "INF1MIY01023", "scheme_name": "Unifi Dynamic Asset Allocation Fund"},
    ],
    "esf_conservative": [
        {"isin": "INF740KA1439", "scheme_name": "DSP Equity Savings Fund"},
        {"isin": "INF109KA14I5", "scheme_name": "ICICI Pru Equity Savings Fund"},
        {"isin": "INF209KA1TS3", "scheme_name": "Aditya Birla Sun Life Equity Savings Fund"},
        {"isin": "INF200KA1DA4", "scheme_name": "SBI Equity Savings Fund"},
        {"isin": "INF843K01KG9", "scheme_name": "Edelweiss Equity Savings Fund"},
    ],
    "esf_moderate": [
        {"isin": "INF174K01C78", "scheme_name": "Kotak Equity Savings Fund"},
        {"isin": "INF179K01AM7", "scheme_name": "HDFC Equity Savings Fund"},
    ],
    "maf_moderate": [
        {"isin": "INF03VN01779", "scheme_name": "WhiteOak Capital Multi Asset Allocation Fund"},
        {"isin": "INF200K01800", "scheme_name": "SBI Multi Asset Allocation Fund"},
    ],
    "maf_35_65": [
        {"isin": "INF740KA1TB5", "scheme_name": "DSP Multi Asset Allocation Fund"},
        {"isin": "INF204KB16V0", "scheme_name": "Nippon India Multi Asset Allocation Fund"},
    ],
}


def collect_target_isins() -> set[str]:
    isins: set[str] = set()
    for funds in [MF_FUNDS, HYBRID_FUNDS]:
        for category_funds in funds.values():
            for fund in category_funds:
                isins.add(fund["isin"])
    return isins


def build_isin_to_scheme_code(target_isins: set[str]) -> dict[str, int]:
    """Map ISINs to scheme_codes using schemes.parquet."""
    schemes_path = PROJECT_ROOT / "data" / "curated" / "schemes.parquet"
    table = pq.read_table(schemes_path)
    mapping: dict[str, int] = {}
    for row in table.to_pylist():
        ig = row.get("isin_growth") or ""
        id_ = row.get("isin_div_reinvestment") or ""
        code = row["scheme_code"]
        if ig in target_isins:
            mapping[ig] = code
        if id_ in target_isins and id_ not in mapping:
            mapping[id_] = code
    return mapping


def build_scheme_code_to_isin(isin_to_code: dict[str, int]) -> dict[int, str]:
    return {code: isin for isin, code in isin_to_code.items()}


def build_category_lookup() -> dict[str, str]:
    """Map ISIN -> category name."""
    lookup: dict[str, str] = {}
    for funds, prefix in [(MF_FUNDS, "mf"), (HYBRID_FUNDS, "hybrid")]:
        for cat, fund_list in funds.items():
            for fund in fund_list:
                lookup[fund["isin"]] = f"{prefix}/{cat}"
    return lookup


def build_name_lookup() -> dict[str, str]:
    """Map ISIN -> short scheme name."""
    lookup: dict[str, str] = {}
    for funds in [MF_FUNDS, HYBRID_FUNDS]:
        for fund_list in funds.values():
            for fund in fund_list:
                lookup[fund["isin"]] = fund["scheme_name"]
    return lookup


def read_all_nav_history(target_codes: set[int]) -> pa.Table:
    """Read all nav_history partitions and filter to target scheme_codes."""
    nav_dir = PROJECT_ROOT / "data" / "curated" / "nav_history"
    tables: list[pa.Table] = []

    for parquet_file in sorted(nav_dir.rglob("data.parquet")):
        t = pq.read_table(parquet_file, columns=["scheme_code", "nav_date", "nav", "source"])
        # Filter to target codes
        mask = pc.is_in(t.column("scheme_code"), value_set=pa.array(list(target_codes)))
        filtered = t.filter(mask)
        if filtered.num_rows > 0:
            tables.append(filtered)

    if not tables:
        raise RuntimeError("No NAV data found for target scheme codes")

    return pa.concat_tables(tables)


def build_master_table(
    all_navs: pa.Table,
    code_to_isin: dict[int, str],
    category_lookup: dict[str, str],
    name_lookup: dict[str, str],
) -> pa.Table:
    """Build a single master table with all funds, deduplicated and enriched."""
    fund_tables: list[pa.Table] = []

    for code, isin in sorted(code_to_isin.items(), key=lambda x: x[1]):
        mask = pc.equal(all_navs.column("scheme_code"), code)
        fund_table = all_navs.filter(mask)

        if fund_table.num_rows == 0:
            print(f"  SKIP {isin} (no data)")
            continue

        # Sort by nav_date
        indices = pc.sort_indices(fund_table, sort_keys=[("nav_date", "ascending")])
        fund_table = fund_table.take(indices)

        # Deduplicate by nav_date (keep last/latest source)
        dates_seen: dict[str, int] = {}
        dates = fund_table.column("nav_date").to_pylist()
        for i, d in enumerate(dates):
            dates_seen[d] = i
        keep_indices = sorted(dates_seen.values())
        fund_table = fund_table.take(keep_indices)

        # Add metadata columns
        n = fund_table.num_rows
        category = category_lookup.get(isin, "unknown")
        scheme_name = name_lookup.get(isin, "unknown")

        fund_table = fund_table.append_column("isin", pa.array([isin] * n))
        fund_table = fund_table.append_column("category", pa.array([category] * n))
        fund_table = fund_table.append_column("scheme_name", pa.array([scheme_name] * n))
        fund_table = fund_table.drop(["source"])

        date_range = f"{dates[keep_indices[0]]} to {dates[keep_indices[-1]]}"
        print(f"  {isin} ({scheme_name}): {fund_table.num_rows} rows [{date_range}]")
        fund_tables.append(fund_table)

    return pa.concat_tables(fund_tables)


def main() -> None:
    print("Building fund NAV timeseries...")

    target_isins = collect_target_isins()
    print(f"Target ISINs: {len(target_isins)}")

    isin_to_code = build_isin_to_scheme_code(target_isins)
    print(f"Matched scheme codes: {len(isin_to_code)}")

    missing = target_isins - set(isin_to_code.keys())
    if missing:
        print(f"WARNING: Missing ISINs: {missing}")

    code_to_isin = build_scheme_code_to_isin(isin_to_code)
    target_codes = set(isin_to_code.values())

    print("Reading all nav_history partitions...")
    all_navs = read_all_nav_history(target_codes)
    print(f"Total filtered rows: {all_navs.num_rows}")

    category_lookup = build_category_lookup()
    name_lookup = build_name_lookup()

    print("Building master table...")
    master = build_master_table(all_navs, code_to_isin, category_lookup, name_lookup)

    dest = PROJECT_ROOT / "data" / "curated" / "fund_nav_timeseries.parquet"
    dest.parent.mkdir(parents=True, exist_ok=True)
    pq.write_table(master, dest)
    print(f"\nDone. {master.num_rows} rows, {len(set(master.column('isin').to_pylist()))} funds -> {dest}")


if __name__ == "__main__":
    main()
