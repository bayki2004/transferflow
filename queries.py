"""
queries.py – DuckDB query helpers for the Transfer Flow Visualiser.

Every get_flows() branch returns a DataFrame with these six columns:
    source_name    – display label of the source  (country / club)
    source_country – country name used to look up the source map pin
    target_name    – display label of the target  (country / league / club)
    target_country – country name used to look up the target map pin
    n_transfers    – INTEGER count of player moves
    total_fee_m    – FLOAT total fee in € millions (0 when unknown)
"""

import duckdb
import pandas as pd

DB_PATH = "transfers.duckdb"


def _con() -> duckdb.DuckDBPyConnection:
    """Open a read-only connection to the transfers database."""
    return duckdb.connect(DB_PATH, read_only=True)


# ---------------------------------------------------------------------------
# Helper: build optional WHERE clause fragments from sidebar selections
# ---------------------------------------------------------------------------

def _season_clause(season_from: str, season_to: str) -> str:
    if season_from == "All" and season_to == "All":
        return ""
    if season_from == season_to:
        return f"AND season = '{season_from}'"
    return f"AND season BETWEEN '{season_from}' AND '{season_to}'"


def _fee_clause(fee_min_m: float, fee_max_m: float, abs_max_m: float) -> str:
    at_default = (fee_min_m <= 0) and (fee_max_m >= abs_max_m)
    if at_default:
        return ""
    min_eur = fee_min_m * 1_000_000
    max_eur = fee_max_m * 1_000_000
    return f"AND fee IS NOT NULL AND fee BETWEEN {min_eur} AND {max_eur}"


def _loan_clause(transfer_type: str) -> str:
    if transfer_type == "Loan":
        return "AND is_loan = TRUE"
    if transfer_type == "Permanent":
        return "AND is_loan = FALSE"
    return ""


def _continent_clause(from_continents: list[str], to_continents: list[str]) -> str:
    parts = []
    if from_continents:
        vals = ", ".join(f"'{c}'" for c in from_continents)
        parts.append(f"AND from_continent IN ({vals})")
    if to_continents:
        vals = ", ".join(f"'{c}'" for c in to_continents)
        parts.append(f"AND to_continent IN ({vals})")
    return " ".join(parts)


def _tier_clause(from_tier: int | None, to_tier: int | None) -> str:
    parts = []
    if from_tier is not None:
        parts.append(f"from_league_tier = {from_tier}")
    if to_tier is not None:
        parts.append(f"to_league_tier = {to_tier}")
    return ("AND " + " AND ".join(parts)) if parts else ""


def _youth_clause(from_youth: str, to_youth: str) -> str:
    parts = []
    if from_youth == "Youth only":
        parts.append("from_is_youth = TRUE")
    elif from_youth == "Non-youth only":
        parts.append("from_is_youth = FALSE")
    if to_youth == "Youth only":
        parts.append("to_is_youth = TRUE")
    elif to_youth == "Non-youth only":
        parts.append("to_is_youth = FALSE")
    return ("AND " + " AND ".join(parts)) if parts else ""


def _nationality_clause(nationalities: list[str]) -> str:
    if not nationalities:
        return ""
    vals = ", ".join(f"'{n}'" for n in nationalities)
    return f"AND nationality IN ({vals})"


def _age_clause(age_min: int, age_max: int, abs_min: int, abs_max: int) -> str:
    if age_min == abs_min and age_max == abs_max:
        return ""
    return f"AND age BETWEEN {age_min} AND {age_max}"


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def get_fee_range() -> tuple[float, float]:
    """Return (min_fee_m, max_fee_m) across all transfers with a known fee."""
    con = _con()
    row = con.execute(
        "SELECT MIN(fee)/1e6, MAX(fee)/1e6 FROM transfers WHERE fee IS NOT NULL"
    ).fetchone()
    con.close()
    return (round(row[0] or 0.0, 1), round(row[1] or 0.0, 1))


def get_age_range() -> tuple[int, int]:
    """Return (min_age, max_age) across all transfers with a known age."""
    con = _con()
    row = con.execute(
        "SELECT MIN(age), MAX(age) FROM transfers WHERE age IS NOT NULL"
    ).fetchone()
    con.close()
    return (int(row[0] or 15), int(row[1] or 45))


def get_options(field: str) -> list[str]:
    """Return sorted distinct non-null values for a given column (for filter dropdowns)."""
    con = _con()
    rows = con.execute(
        f"SELECT DISTINCT {field} FROM transfers WHERE {field} IS NOT NULL ORDER BY {field}"
    ).fetchall()
    con.close()
    return [r[0] for r in rows]


def get_seasons() -> list[str]:
    """Return all distinct season values, newest first."""
    con = _con()
    return con.execute("SELECT DISTINCT season FROM transfers ORDER BY season DESC").fetchdf().season.tolist()


def get_transfers_for_flow(
    flow_type: str,
    source_name: str,
    target_name: str,
    season_from: str = "All",
    season_to: str = "All",
    transfer_type: str = "All",
) -> pd.DataFrame:
    """Return individual player rows for a specific aggregated flow."""
    sc = _season_clause(season_from, season_to)
    lc = _loan_clause(transfer_type)

    if flow_type == "Country → Country":
        src_col, tgt_col = "from_country", "to_country"
    elif flow_type == "Country → League":
        src_col, tgt_col = "from_country", "to_league"
    elif flow_type == "Country → Club":
        src_col, tgt_col = "from_country", "to_club"
    elif flow_type == "Country → Continent":
        src_col, tgt_col = "from_country", "to_continent"
    elif flow_type == "Club → Country":
        src_col, tgt_col = "from_club", "to_country"
    elif flow_type == "Club → Continent":
        src_col, tgt_col = "from_club", "to_continent"
    elif flow_type == "Continent → Continent":
        src_col, tgt_col = "from_continent", "to_continent"
    elif flow_type == "Continent → Country":
        src_col, tgt_col = "from_continent", "to_country"
    elif flow_type == "Continent → League":
        src_col, tgt_col = "from_continent", "to_league"
    elif flow_type == "Continent → Club":
        src_col, tgt_col = "from_continent", "to_club"
    else:
        return pd.DataFrame()

    # Escape single quotes in names to prevent SQL errors
    src_safe = source_name.replace("'", "''")
    tgt_safe = target_name.replace("'", "''")

    sql = f"""
        SELECT player_name, age, nationality, position,
               from_club, from_country, to_club, to_country,
               to_league, season,
               ROUND(COALESCE(fee, 0) / 1e6, 2) AS fee_m,
               is_loan
        FROM transfers
        WHERE {src_col} = '{src_safe}'
          AND {tgt_col} = '{tgt_safe}'
          {sc} {lc}
        ORDER BY season DESC, fee_m DESC
    """
    con = _con()
    df = con.execute(sql).df()
    con.close()
    return df


def get_flows(
    flow_type: str,
    season_from: str,
    season_to: str,
    transfer_type: str,
    min_n: int,
    fee_min_m: float = 0.0,
    fee_max_m: float = 1e9,
    abs_max_m: float = 1e9,
    from_continents: list[str] | None = None,
    to_continents: list[str] | None = None,
    from_tier: int | None = None,
    to_tier: int | None = None,
    from_youth: str = "All",
    to_youth: str = "All",
    nationalities: list[str] | None = None,
    age_min: int = 0,
    age_max: int = 99,
    abs_age_min: int = 0,
    abs_age_max: int = 99,
) -> pd.DataFrame:
    """Run the appropriate aggregation query and return a tidy DataFrame."""
    sc = _season_clause(season_from, season_to)
    lc = _loan_clause(transfer_type)
    fc = _fee_clause(fee_min_m, fee_max_m, abs_max_m)
    cc = _continent_clause(from_continents or [], to_continents or [])
    tc = _tier_clause(from_tier, to_tier)
    yc = _youth_clause(from_youth, to_youth)
    nc = _nationality_clause(nationalities or [])
    ac = _age_clause(age_min, age_max, abs_age_min, abs_age_max)

    con = _con()

    if flow_type == "Country → Country":
        sql = f"""
            SELECT from_country AS source_name, from_country AS source_country,
                   to_country AS target_name, to_country AS target_country,
                   COUNT(*) AS n_transfers,
                   ROUND(COALESCE(SUM(fee), 0) / 1e6, 1) AS total_fee_m
            FROM transfers
            WHERE from_country <> to_country {sc} {lc} {fc} {cc} {tc} {yc} {nc} {ac}
            GROUP BY from_country, to_country
            HAVING COUNT(*) >= {min_n}
            ORDER BY n_transfers DESC, total_fee_m DESC
        """

    elif flow_type == "Country → League":
        sql = f"""
            SELECT from_country AS source_name, from_country AS source_country,
                   to_league AS target_name, to_country AS target_country,
                   COUNT(*) AS n_transfers,
                   ROUND(COALESCE(SUM(fee), 0) / 1e6, 1) AS total_fee_m
            FROM transfers
            WHERE from_country <> to_country {sc} {lc} {fc} {cc} {tc} {yc} {nc} {ac}
            GROUP BY from_country, to_league, to_country
            HAVING COUNT(*) >= {min_n}
            ORDER BY n_transfers DESC, total_fee_m DESC
        """

    elif flow_type == "Country → Club":
        sql = f"""
            SELECT from_country AS source_name, from_country AS source_country,
                   to_club AS target_name, to_country AS target_country,
                   COUNT(*) AS n_transfers,
                   ROUND(COALESCE(SUM(fee), 0) / 1e6, 1) AS total_fee_m
            FROM transfers
            WHERE from_country <> to_country {sc} {lc} {fc} {cc} {tc} {yc} {nc} {ac}
            GROUP BY from_country, to_club, to_country
            HAVING COUNT(*) >= {min_n}
            ORDER BY n_transfers DESC, total_fee_m DESC
        """

    elif flow_type == "Club → Country":
        sql = f"""
            SELECT from_club AS source_name, from_country AS source_country,
                   to_country AS target_name, to_country AS target_country,
                   COUNT(*) AS n_transfers,
                   ROUND(COALESCE(SUM(fee), 0) / 1e6, 1) AS total_fee_m
            FROM transfers
            WHERE from_country <> to_country {sc} {lc} {fc} {cc} {tc} {yc} {nc} {ac}
            GROUP BY from_club, from_country, to_country
            HAVING COUNT(*) >= {min_n}
            ORDER BY n_transfers DESC, total_fee_m DESC
        """

    elif flow_type == "Continent → Continent":
        sql = f"""
            SELECT from_continent AS source_name, from_continent AS source_country,
                   to_continent AS target_name, to_continent AS target_country,
                   COUNT(*) AS n_transfers,
                   ROUND(COALESCE(SUM(fee), 0) / 1e6, 1) AS total_fee_m
            FROM transfers
            WHERE from_continent <> to_continent {sc} {lc} {fc} {cc} {tc} {yc} {nc} {ac}
            GROUP BY from_continent, to_continent
            HAVING COUNT(*) >= {min_n}
            ORDER BY n_transfers DESC, total_fee_m DESC
        """

    elif flow_type == "Continent → Country":
        sql = f"""
            SELECT from_continent AS source_name, from_continent AS source_country,
                   to_country AS target_name, to_country AS target_country,
                   COUNT(*) AS n_transfers,
                   ROUND(COALESCE(SUM(fee), 0) / 1e6, 1) AS total_fee_m
            FROM transfers
            WHERE from_continent <> to_continent {sc} {lc} {fc} {cc} {tc} {yc} {nc} {ac}
            GROUP BY from_continent, to_country, to_continent
            HAVING COUNT(*) >= {min_n}
            ORDER BY n_transfers DESC, total_fee_m DESC
        """

    elif flow_type == "Continent → League":
        sql = f"""
            SELECT from_continent AS source_name, from_continent AS source_country,
                   to_league AS target_name, to_country AS target_country,
                   COUNT(*) AS n_transfers,
                   ROUND(COALESCE(SUM(fee), 0) / 1e6, 1) AS total_fee_m
            FROM transfers
            WHERE from_continent <> to_continent {sc} {lc} {fc} {cc} {tc} {yc} {nc} {ac}
            GROUP BY from_continent, to_league, to_country
            HAVING COUNT(*) >= {min_n}
            ORDER BY n_transfers DESC, total_fee_m DESC
        """

    elif flow_type == "Continent → Club":
        sql = f"""
            SELECT from_continent AS source_name, from_continent AS source_country,
                   to_club AS target_name, to_country AS target_country,
                   COUNT(*) AS n_transfers,
                   ROUND(COALESCE(SUM(fee), 0) / 1e6, 1) AS total_fee_m
            FROM transfers
            WHERE from_continent <> to_continent {sc} {lc} {fc} {cc} {tc} {yc} {nc} {ac}
            GROUP BY from_continent, to_club, to_country
            HAVING COUNT(*) >= {min_n}
            ORDER BY n_transfers DESC, total_fee_m DESC
        """

    elif flow_type == "Country → Continent":
        sql = f"""
            SELECT from_country AS source_name, from_country AS source_country,
                   to_continent AS target_name, to_continent AS target_country,
                   COUNT(*) AS n_transfers,
                   ROUND(COALESCE(SUM(fee), 0) / 1e6, 1) AS total_fee_m
            FROM transfers
            WHERE from_continent <> to_continent {sc} {lc} {fc} {cc} {tc} {yc} {nc} {ac}
            GROUP BY from_country, to_continent, from_continent
            HAVING COUNT(*) >= {min_n}
            ORDER BY n_transfers DESC, total_fee_m DESC
        """

    elif flow_type == "Club → Continent":
        sql = f"""
            SELECT from_club AS source_name, from_country AS source_country,
                   to_continent AS target_name, to_continent AS target_country,
                   COUNT(*) AS n_transfers,
                   ROUND(COALESCE(SUM(fee), 0) / 1e6, 1) AS total_fee_m
            FROM transfers
            WHERE from_continent <> to_continent {sc} {lc} {fc} {cc} {tc} {yc} {nc} {ac}
            GROUP BY from_club, from_country, to_continent
            HAVING COUNT(*) >= {min_n}
            ORDER BY n_transfers DESC, total_fee_m DESC
        """

    else:
        con.close()
        return pd.DataFrame()

    df = con.execute(sql).df()
    con.close()
    return df
