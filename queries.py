"""
queries.py – DuckDB query helpers for the Transfer Flow Visualiser.

EXERCISE: Fill in each SQL string marked with  # TODO
          (app.py calls these functions; run `uv run streamlit run app.py` to test)

Every get_flows() branch must return a DataFrame with these six columns:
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

def _season_clause(season: str) -> str:
    """Return a SQL fragment like  AND season = '2022'  or empty string."""
    # TODO: return an empty string when season == "All",
    #       otherwise return  f"AND season = '{season}'"
    if season == "All":
        return ""
    return f"AND season = '{season}'"


def _fee_clause(fee_min_m: float, fee_max_m: float, abs_max_m: float) -> str:
    """Return a SQL fragment filtering on fee, or empty string when at defaults."""
    at_default = (fee_min_m <= 0) and (fee_max_m >= abs_max_m)
    if at_default:
        return ""
    min_eur = fee_min_m * 1_000_000
    max_eur = fee_max_m * 1_000_000
    return f"AND fee IS NOT NULL AND fee BETWEEN {min_eur} AND {max_eur}"


def _loan_clause(transfer_type: str) -> str:
    """Return a SQL fragment that filters on is_loan, or empty string."""
    # TODO: return "AND is_loan = FALSE"  for "Permanent"
    #             "AND is_loan = TRUE"   for "Loan"
    #             ""                     for "All"
    return f"AND is_loan = {transfer_type == 'Loan'}" if transfer_type == "Loan" else f"AND is_loan = {transfer_type == 'Permanent'}" if transfer_type == "Permanent" else ""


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
    # TODO: query  SELECT DISTINCT season FROM transfers ORDER BY season DESC
    #       and return the values as a plain Python list[str]
    con = _con()
    return con.execute("SELECT DISTINCT season FROM transfers ORDER BY season DESC").fetchdf().season.tolist()
    


def get_flows(
    flow_type: str,
    season: str,
    transfer_type: str,
    min_n: int,
    fee_min_m: float = 0.0,
    fee_max_m: float = 1e9,
    abs_max_m: float = 1e9,
) -> pd.DataFrame:
    """
    Run the appropriate aggregation query and return a tidy DataFrame.

    Parameters
    ----------
    flow_type     : one of "Country → Country", "Country → League",
                    "Country → Club", "Club → Country"
    season        : "All"  or  a season string like "2022"
    transfer_type : "All", "Permanent", or "Loan"
    min_n         : minimum number of transfers for a flow to be included
    fee_min_m     : minimum individual transfer fee in €M (0 = no lower bound)
    fee_max_m     : maximum individual transfer fee in €M
    abs_max_m     : the absolute DB maximum used to detect "no upper bound"
    """
    sc = _season_clause(season)
    lc = _loan_clause(transfer_type)
    fc = _fee_clause(fee_min_m, fee_max_m, abs_max_m)

    con = _con()

    # ------------------------------------------------------------------
    # BRANCH 1 – Country → Country
    # ------------------------------------------------------------------
    # Each row = one (from_country, to_country) pair.
    # source_country and source_name are both from_country.
    # target_country and target_name are both to_country.
    # Only keep cross-country moves (from_country <> to_country).
    # Apply season and loan filters; require COUNT(*) >= min_n.
    if flow_type == "Country → Country":
        sql = f"SELECT from_country as source_name,from_country as source_country, to_country as target_name, to_country as target_country, COUNT(*) as n_transfers, ROUND(COALESCE(SUM(fee),0)/1e6, 1) as total_fee_m from transfers WHERE from_country <> to_country {sc} {lc} {fc} GROUP BY from_country, to_country HAVING COUNT(*) >= {min_n};"
        """
            -- TODO: write the SELECT / FROM / WHERE / GROUP BY / HAVING / ORDER BY
            --
            -- Required output columns (in this order):
            --   source_name    VARCHAR   ← from_country
            --   source_country VARCHAR   ← from_country
            --   target_name    VARCHAR   ← to_country
            --   target_country VARCHAR   ← to_country
            --   n_transfers    INTEGER   ← COUNT(*)
            --   total_fee_m    DOUBLE    ← ROUND(COALESCE(SUM(fee),0)/1e6, 1)
            --
            -- Filters:
            --   from_country IS NOT NULL
            --   to_country   IS NOT NULL
            --   from_country <> to_country
            --   {sc}   ← season filter (already formatted)
            --   {lc}   ← loan filter   (already formatted)
            --   HAVING COUNT(*) >= {min_n}
            --
            -- Hint: you can reference the Python variables sc, lc, min_n
            --       directly inside this f-string.

            SELECT NULL AS source_name,    -- replace with real columns
                   NULL AS source_country,
                   NULL AS target_name,
                   NULL AS target_country,
                   0    AS n_transfers,
                   0.0  AS total_fee_m
            WHERE FALSE                    -- remove this stub line


        """  # TODO: replace the stub SELECT above with the real query

    # ------------------------------------------------------------------
    # BRANCH 2 – Country → League
    # ------------------------------------------------------------------
    # Each row = one (from_country, to_league) pair.
    # source = from_country (both name and country).
    # target_name = to_league;  target_country = to_country
    #   (so the arc lands on the league's host country).
    elif flow_type == "Country → League":
        sql = f"select from_country as source_name, from_country as source_country, to_league as target_name, to_country as target_country, count(*) as n_transfers, round(coalesce(sum(fee),0)/1e6,1) as total_fee_m from transfers where from_country <> to_country {sc} {lc} {fc} group by from_country, to_league, to_country having count(*) >= {min_n};"
        text_ = f"""
            -- TODO: same structure as Country → Country, but GROUP BY
            --   from_country, to_league, to_country
            -- and use:
            --   source_name    ← from_country
            --   source_country ← from_country
            --   target_name    ← to_league
            --   target_country ← to_country

            SELECT NULL AS source_name,
                   NULL AS source_country,
                   NULL AS target_name,
                   NULL AS target_country,
                   0    AS n_transfers,
                   0.0  AS total_fee_m
            WHERE FALSE
        """  # TODO"""

    # ------------------------------------------------------------------
    # BRANCH 3 – Country → Club
    # ------------------------------------------------------------------
    # Each row = one (from_country, to_club) pair.
    # source = from_country; target = to_club, plotted at to_country centroid.
    # Add LIMIT 200 to cap map clutter.
    elif flow_type == "Country → Club":
        sql = f"select from_country as source_name, from_country as source_country, to_club as target_name, to_country as target_country, count(*) as n_transfers, round(coalesce(sum(fee),0)/1e6,1) as total_fee_m from transfers where from_country <> to_country {sc} {lc} {fc} group by from_country, to_club, to_country having count(*) >= {min_n};"
        

    # ------------------------------------------------------------------
    # BRANCH 4 – Club → Country
    # ------------------------------------------------------------------
    # Each row = one (from_club, to_country) pair.
    # The club arc originates at from_country's centroid (noted in UI).
    # Add LIMIT 200.
    elif flow_type == "Club → Country":
        sql = f"select from_club as source_name, from_country as source_country, to_country as target_name, to_country as target_country, count(*) as n_transfers, round(coalesce(sum(fee),0)/1e6,1) as total_fee_m from transfers where from_country <> to_country {sc} {lc} {fc} group by from_club, from_country, to_country having count(*) >= {min_n};"
        

    else:
        con.close()
        return pd.DataFrame()

    df = con.execute(sql).df()
    con.close()
    return df
