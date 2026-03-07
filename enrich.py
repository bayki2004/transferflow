"""
enrich.py – one-time migration to add new columns to the transfers table.

Adds: from_league_tier, to_league_tier, from_continent, to_continent,
      from_is_youth, to_is_youth

Run once after upgrading geo.py and scrape.py:
    uv run python enrich.py
"""

import duckdb
from geo import COUNTRY_CONTINENT, LEAGUE_TIER, LEAGUE_COUNTRY

DB_PATH = "transfers.duckdb"

# Youth-club keywords (mirrors the regex in scrape.py)
YOUTH_KEYWORDS = [
    r"\bU\d{2}\b", r"\bII\b", r"\bIII\b", r"\bIV\b",
    r"\bReserves?\b", r"\bYouth\b", r"\bAcademy\b",
    r"\bJugend\b", r"\bJong\b", r"\bEspoirs\b",
    r"\bPrimavera\b", r"\bCantera\b", r"\bB\b",
]
# Build a single DuckDB-compatible regexp pattern (case-insensitive via (?i))
YOUTH_PATTERN = "(?i)(" + "|".join(YOUTH_KEYWORDS) + ")"


def add_column_if_missing(con: duckdb.DuckDBPyConnection, col: str, dtype: str) -> None:
    existing = {
        row[0].lower()
        for row in con.execute("DESCRIBE transfers").fetchall()
    }
    if col.lower() not in existing:
        con.execute(f"ALTER TABLE transfers ADD COLUMN {col} {dtype}")
        print(f"  + added column: {col} {dtype}")
    else:
        print(f"  - column already exists: {col}")


def main() -> None:
    con = duckdb.connect(DB_PATH)

    print("=== Step 1: Add new columns ===")
    add_column_if_missing(con, "from_league_tier", "INTEGER")
    add_column_if_missing(con, "to_league_tier",   "INTEGER")
    add_column_if_missing(con, "from_continent",   "VARCHAR")
    add_column_if_missing(con, "to_continent",     "VARCHAR")
    add_column_if_missing(con, "from_is_youth",    "BOOLEAN")
    add_column_if_missing(con, "to_is_youth",      "BOOLEAN")

    print("\n=== Step 2: Populate to_league_tier ===")
    # Build a CASE expression from LEAGUE_TIER
    cases = "\n        ".join(
        f"WHEN to_league = '{name.replace(chr(39), chr(39)*2)}' THEN {tier}"
        for name, tier in LEAGUE_TIER.items()
    )
    updated = con.execute(f"""
        UPDATE transfers
        SET to_league_tier = CASE
        {cases}
        ELSE NULL
        END
        WHERE to_league_tier IS NULL AND to_league IS NOT NULL
    """).rowcount
    print(f"  updated {updated} rows for to_league_tier")

    # from_league_tier stays NULL (from_league is always NULL in current data)
    print("  from_league_tier: left NULL (from_league not available yet)")

    print("\n=== Step 3: Populate continents ===")
    # Build a CASE expression from COUNTRY_CONTINENT
    from_cases = "\n        ".join(
        f"WHEN from_country = '{c.replace(chr(39), chr(39)*2)}' THEN '{cont}'"
        for c, cont in COUNTRY_CONTINENT.items()
    )
    updated = con.execute(f"""
        UPDATE transfers
        SET from_continent = CASE
        {from_cases}
        ELSE NULL
        END
        WHERE from_continent IS NULL AND from_country IS NOT NULL
    """).rowcount
    print(f"  updated {updated} rows for from_continent")

    to_cases = "\n        ".join(
        f"WHEN to_country = '{c.replace(chr(39), chr(39)*2)}' THEN '{cont}'"
        for c, cont in COUNTRY_CONTINENT.items()
    )
    updated = con.execute(f"""
        UPDATE transfers
        SET to_continent = CASE
        {to_cases}
        ELSE NULL
        END
        WHERE to_continent IS NULL AND to_country IS NOT NULL
    """).rowcount
    print(f"  updated {updated} rows for to_continent")

    print("\n=== Step 4: Populate youth flags ===")
    updated = con.execute(f"""
        UPDATE transfers
        SET from_is_youth = (from_club IS NOT NULL AND regexp_matches(from_club, '{YOUTH_PATTERN}'))
        WHERE from_is_youth IS NULL
    """).rowcount
    print(f"  updated {updated} rows for from_is_youth")

    updated = con.execute(f"""
        UPDATE transfers
        SET to_is_youth = (to_club IS NOT NULL AND regexp_matches(to_club, '{YOUTH_PATTERN}'))
        WHERE to_is_youth IS NULL
    """).rowcount
    print(f"  updated {updated} rows for to_is_youth")

    print("\n=== Verification ===")
    result = con.execute("""
        SELECT
            COUNT(*) AS total,
            COUNT(to_league_tier) AS has_to_tier,
            COUNT(from_continent) AS has_from_cont,
            COUNT(to_continent)   AS has_to_cont,
            COUNT(from_is_youth)  AS has_from_youth,
            COUNT(to_is_youth)    AS has_to_youth,
            SUM(CASE WHEN from_is_youth THEN 1 ELSE 0 END) AS n_from_youth,
            SUM(CASE WHEN to_is_youth   THEN 1 ELSE 0 END) AS n_to_youth
        FROM transfers
    """).fetchdf()
    print(result.to_string(index=False))

    con.close()
    print("\nDone.")


if __name__ == "__main__":
    main()
