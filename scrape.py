"""
scrape.py – scrape football transfer data directly from Transfermarkt
and store every transfer as a row in a DuckDB database.

Usage:
    uv run python scrape.py                  # scrape all leagues/seasons
    uv run python scrape.py --dry-run        # scrape one page, print it, exit
    uv run python scrape.py --league GB1     # scrape one league only
"""

import argparse
import re
import sys
import time

import duckdb
import pandas as pd
import requests
from bs4 import BeautifulSoup
from geo import COUNTRY_CONTINENT, LEAGUE_TIER

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

DB_PATH = "transfers.duckdb"

# league_id: (transfermarkt slug, display name, country name)
# NOTE: Transfermarkt slugs/IDs should be verified with --dry-run before a
#       full scrape. New entries are best-effort and may need slug corrections.
LEAGUES = {
    # ── Europe: Big 5 ─────────────────────────────────────────────────────
    "GB1":   ("premier-league",              "Premier League",               "England"),
    "GB2":   ("championship",               "Championship",                 "England"),
    "ES1":   ("primera-division",           "La Liga",                      "Spain"),
    "ES2":   ("segunda-division",           "Segunda División",              "Spain"),
    "L1":    ("1-bundesliga",               "Bundesliga",                   "Germany"),
    "L2":    ("2-bundesliga",               "2. Bundesliga",                "Germany"),
    "IT1":   ("serie-a",                    "Serie A",                      "Italy"),
    "IT2":   ("serie-b",                    "Serie B",                      "Italy"),
    "FR1":   ("ligue-1",                    "Ligue 1",                      "France"),
    "FR2":   ("ligue-2",                    "Ligue 2",                      "France"),
    # ── Europe: Other top flights ──────────────────────────────────────────
    "PO1":   ("liga-nos",                   "Primeira Liga",                "Portugal"),
    "NL1":   ("eredivisie",                 "Eredivisie",                   "Netherlands"),
    "BE1":   ("jupiler-pro-league",         "First Division A",             "Belgium"),
    "SC1":   ("scottish-premiership",       "Premiership",                  "Scotland"),
    "TR1":   ("super-lig",                  "Süper Lig",                    "Türkiye"),
    "RU1":   ("premier-liga",               "Russian Premier League",       "Russia"),
    "GR1":   ("super-league-1",             "Super League",                 "Greece"),
    "DK1":   ("superliga",                  "Danish Superliga",             "Denmark"),
    "SW1":   ("allsvenskan",                "Allsvenskan",                  "Sweden"),
    "NO1":   ("eliteserien",                "Eliteserien",                  "Norway"),
    # C1 is Transfermarkt's legacy competition ID for the Swiss Super League.
    # CH1 is the newer alias but returns no data; C1 with slug "super-league" works.
    "C1":    ("super-league",               "Swiss Super League",           "Switzerland"),
    "A1":    ("bundesliga",                 "Austrian Bundesliga",          "Austria"),
    "PL1":   ("ekstraklasa",                "Ekstraklasa",                  "Poland"),
    "CZ1":   ("czech-liga",                 "Czech First League",           "Czech Republic"),
    "RO1":   ("liga-i",                     "Liga I",                       "Romania"),
    # KR1 = Croatian HNL on Transfermarkt (KR = Kroatien in German naming)
    "KR1":   ("hnl",                        "HNL",                          "Croatia"),
    # HR1 slug "hnl" returned 0 rows — ID unverified for Croatia, KR1 is correct
    # "HR1": ("hnl", "HNL", "Croatia"),  -- superseded by KR1 above
    "UA1":   ("premier-liga",               "Ukrainian Premier League",     "Ukraine"),
    "SER1":  ("super-liga",                 "Serbian SuperLiga",            "Serbia"),
    "HU1":   ("nb-i",                       "NB I",                         "Hungary"),
    # SLO1 slug "prvalaga" = Slovak Fortuna Liga on Transfermarkt
    "SLO1":  ("prvalaga",                   "Fortuna Liga",                 "Slovakia"),
    # SK1 slug "fortuna-liga" returned 0 rows — SLO1 is the working ID for Slovakia
    # "SK1": ("fortuna-liga", "Fortuna Liga", "Slovakia"),  -- superseded by SLO1 above
    "BUL1":  ("efbet-liga",                 "First Professional League",    "Bulgaria"),
    # Slovenian PrvaLiga ID unverified — needs dry-run (not SLO1)
    # "???": ("prvaliga", "PrvaLiga", "Slovenia"),
    "IS1":   ("urvalsdeild",                "Urvalsdeild",                  "Iceland"),
    "CY1":   ("first-division",             "First Division",               "Cyprus"),
    # ── Americas ───────────────────────────────────────────────────────────
    "BRA1":  ("campeonato-brasileiro-serie-a", "Série A",                   "Brazil"),
    "AR1N":  ("superliga",                  "Superliga",                    "Argentina"),
    "MLS1":  ("major-league-soccer",        "MLS",                          "United States"),
    "MEX1":  ("liga-mx-clausura",           "Liga MX",                      "Mexico"),
    "CL1":   ("primera-division",           "Chilean Primera División",     "Chile"),
    "CO1":   ("primera-a",                  "Liga BetPlay",                 "Colombia"),
    "EC1":   ("serie-a",                    "LigaPro",                      "Ecuador"),
    "PE1":   ("primera-division",           "Liga 1",                       "Peru"),
    "UY1":   ("primera-division",           "Uruguayan Primera División",   "Uruguay"),
    "VE1":   ("primera-division",           "Venezuelan Primera División",  "Venezuela"),
    "PAR1":  ("primera-division",           "Paraguayan División Profesional", "Paraguay"),
    "BOL1":  ("division-profesional",       "Bolivian División Profesional", "Bolivia"),
    # ── Asia ───────────────────────────────────────────────────────────────
    "JP1":   ("j1-league",                  "J1 League",                    "Japan"),
    # KR1 now used for Croatia HNL above; K League 1 ID unverified — needs dry-run
    # "???": ("k-league-1", "K League 1", "South Korea"),
    # NOTE: Saudi Pro League IDs already handled by SA1 above.
    "CUAE":  ("uae-arabian-gulf-league",    "UAE Pro League",               "United Arab Emirates"),
    # IR1 slug "iran-pro-league" = League of Ireland on Transfermarkt
    "IR1":   ("iran-pro-league",            "League of Ireland",            "Ireland"),
    # Persian Gulf Pro League (Iran) ID unverified — needs dry-run
    # "???": ("persian-gulf-pro-league", "Persian Gulf Pro League", "Iran"),
    "CN1":   ("super-league",               "Chinese Super League",         "China"),
    "IND1":  ("indian-super-league",        "Indian Super League",          "India"),
    "QAT1":  ("stars-league",               "Stars League",                 "Qatar"),
    # ── Asia (continued) ────────────────────────────────────────────────────
    # SA1 is Transfermarkt's ID for the Saudi Pro League (not South Africa).
    # South Africa PSL ID is unverified (try ZA1) — add after dry-run confirmation.
    "SA1":   ("premier-division",           "Saudi Pro League",             "Saudi Arabia"),
    # ── Africa ─────────────────────────────────────────────────────────────
    "EGY1":  ("premier-league",             "Egyptian Premier League",      "Egypt"),
    "MAR1":  ("botola-pro",                 "Botola Pro",                   "Morocco"),
    "NG1":   ("npfl",                       "NPFL",                         "Nigeria"),
    "GHA1":  ("premier-league",             "Ghanaian Premier League",      "Ghana"),
    "TUN1":  ("ligue-professionnelle-1",    "Ligue Professionnelle 1",      "Tunisia"),
    # ── Oceania ────────────────────────────────────────────────────────────
    "AUS1":  ("a-league",                   "A-League",                     "Australia"),
}

SEASONS = list(range(2015, 2025))  # 2015/16 through 2024/25

# Polite delay between requests (seconds)
REQUEST_DELAY = 2.0

# ---------------------------------------------------------------------------
# HTTP session
# ---------------------------------------------------------------------------

SESSION = requests.Session()
SESSION.headers.update({
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Referer": "https://www.transfermarkt.com/",
})


def fetch(url: str) -> BeautifulSoup | None:
    try:
        resp = SESSION.get(url, timeout=15)
        resp.raise_for_status()
        return BeautifulSoup(resp.text, "lxml")
    except requests.RequestException as exc:
        print(f"    [http error] {exc}")
        return None


# ---------------------------------------------------------------------------
# Parsing
# ---------------------------------------------------------------------------

_YOUTH_RE = re.compile(
    r"\b(U\d{2}|II|III|IV|Reserves?|Youth|Academy|Jugend|Jong|Espoirs|Primavera|Cantera|B)\b",
    flags=re.IGNORECASE,
)


def is_youth_club(name: str | None) -> bool:
    """Return True if the club name looks like a youth / reserve / B team."""
    return bool(_YOUTH_RE.search(name)) if name else False


def parse_fee(text: str) -> float | None:
    """Convert a Transfermarkt fee string like '€45.00m' or '€500Th.' to EUR float.
    Returns None for loans, free transfers, unknowns, and date strings."""
    if not text:
        return None
    t = text.strip().lower()
    if t in ("-", "?", "", "loan", "free transfer", "loan transfer", "end of contract"):
        return None
    # Loan end dates look like "31 jan. 2024" or "30/06/2023" – reject if they contain a year
    if re.search(r"\b20\d{2}\b", t):
        return None
    # Remove currency symbols and commas
    t = re.sub(r"[€$£,]", "", t)
    try:
        if "bn" in t:
            return float(re.sub(r"[^\d.]", "", t)) * 1_000_000_000
        if "m" in t:
            return float(re.sub(r"[^\d.]", "", t)) * 1_000_000
        if "th" in t or "k" in t:
            return float(re.sub(r"[^\d.]", "", t)) * 1_000
        val = float(re.sub(r"[^\d.]", "", t))
        # Sanity check: reject bare 8-digit numbers that look like DDMMYYYY dates
        if val > 10_000_000 and "." not in t:
            return None
        return val
    except ValueError:
        return None


def parse_player_row(cells: list, to_club: str, to_club_id: str,
                     league_name: str, country_code: str, season: int) -> dict | None:
    """
    Parse one <tr> from an arrivals table.

    Column layout (9 cells):
      0: player name (text is doubled e.g. "Declan RiceD. Rice" – use the <a> tag)
      1: age
      2: nationality flag img
      3: position (long)
      4: position (short code)
      5: market value  (we ignore this)
      6: from-club logo  <a title="West Ham United" href="/verein/379/..."><img></a>
      7: from-club name + country flag  <img alt="England"> West Ham
      8: fee
    """
    if len(cells) < 9:
        return None
    try:
        # Player name + id
        player_link = cells[0].find("a", href=re.compile(r"/profil/spieler/"))
        if not player_link:
            return None
        player_name = player_link.get("title") or player_link.get_text(strip=True)
        m = re.search(r"/spieler/(\d+)", player_link["href"])
        player_id = m.group(1) if m else None

        # Age
        age_text = cells[1].get_text(strip=True)
        age = int(age_text) if age_text.isdigit() else None

        # Nationality (cells[2] flag img — use alt, not title)
        nat_img = cells[2].find("img")
        nationality = nat_img.get("alt") if nat_img else None

        # Position
        position = cells[3].get_text(strip=True) or None

        # From club: cells[6] has <a title="Full Club Name" href="/verein/{id}/...">
        from_club_link = cells[6].find("a")
        from_club = from_club_link.get("title") if from_club_link else None
        from_club_id = None
        if from_club_link and from_club_link.get("href"):
            m = re.search(r"/verein/(\d+)", from_club_link["href"])
            from_club_id = m.group(1) if m else None

        # From country: cells[7] has <img alt="England"> next to the short club name
        from_country_img = cells[7].find("img")
        from_country = from_country_img.get("alt") if from_country_img else None

        # Fee (last cell)
        fee_text = cells[8].get_text(strip=True)
        fee = parse_fee(fee_text)
        is_loan = "loan" in fee_text.lower()

        return {
            "season":           str(season),
            "player_name":      player_name,
            "player_id":        player_id,
            "position":         position,
            "nationality":      nationality,
            "age":              age,
            "from_club":        from_club,
            "from_club_id":     from_club_id,
            "from_league":      None,        # not available on this page
            "from_league_tier": None,        # follows from from_league (always NULL for now)
            "from_country":     from_country,
            "from_continent":   COUNTRY_CONTINENT.get(from_country) if from_country else None,
            "from_is_youth":    is_youth_club(from_club),
            "to_club":          to_club,
            "to_club_id":       to_club_id,
            "to_league":        league_name,
            "to_league_tier":   LEAGUE_TIER.get(league_name),
            "to_country":       country_code,
            "to_continent":     COUNTRY_CONTINENT.get(country_code) if country_code else None,
            "to_is_youth":      is_youth_club(to_club),
            "fee":              fee,
            "is_loan":          is_loan,
            "transfer_window":  None,
        }
    except Exception:
        return None


def parse_transfers_page(soup: BeautifulSoup, league_id: str, season: int) -> list[dict]:
    """
    Parse all club arrival sections from a Transfermarkt league/transfers page.

    Page structure:
      <h2 id="to-{club_id}"><a title="{club_name}">...</a></h2>
      <table>  ← arrivals  (header row starts with "In")
      <table>  ← departures (header row starts with "Out")
      ... repeated for each club in the league
    """
    _, league_name, country_code = LEAGUES[league_id]
    rows = []

    # Each club section is anchored by an h2 with id="to-{club_id}"
    club_headings = soup.find_all(
        "h2",
        {"id": re.compile(r"^to-\d+$")},
    )

    for h2 in club_headings:
        # Club name and id
        club_link = h2.find("a")
        to_club = club_link.get("title") if club_link else h2.get_text(strip=True)
        m = re.search(r"to-(\d+)", h2.get("id", ""))
        to_club_id = m.group(1) if m else None

        # The arrivals table is the first <table> after this h2
        arrivals_table = h2.find_next("table")
        if not arrivals_table:
            continue

        # Confirm it's the arrivals table (header first cell = "In")
        first_th = arrivals_table.find("th")
        if not first_th or first_th.get_text(strip=True) != "In":
            continue

        for tr in arrivals_table.find_all("tr")[1:]:   # skip header row
            cells = tr.find_all("td")
            row = parse_player_row(cells, to_club, to_club_id, league_name, country_code, season)
            if row:
                rows.append(row)

    return rows


def scrape_league_season(league_id: str, season: int) -> pd.DataFrame | None:
    slug, _, _ = LEAGUES[league_id]
    url = (
        f"https://www.transfermarkt.com/{slug}/transfers/"
        f"wettbewerb/{league_id}/saison_id/{season}"
    )
    soup = fetch(url)
    if soup is None:
        return None

    rows = parse_transfers_page(soup, league_id, season)
    if not rows:
        return None
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# Database
# ---------------------------------------------------------------------------

SCHEMA = """
CREATE TABLE IF NOT EXISTS transfers (
    transfer_id      INTEGER PRIMARY KEY,
    season           VARCHAR,
    player_name      VARCHAR,
    player_id        VARCHAR,
    position         VARCHAR,
    nationality      VARCHAR,
    age              INTEGER,
    from_club        VARCHAR,
    from_club_id     VARCHAR,
    from_league      VARCHAR,
    from_league_tier INTEGER,
    from_country     VARCHAR,
    from_continent   VARCHAR,
    from_is_youth    BOOLEAN,
    to_club          VARCHAR,
    to_club_id       VARCHAR,
    to_league        VARCHAR,
    to_league_tier   INTEGER,
    to_country       VARCHAR,
    to_continent     VARCHAR,
    to_is_youth      BOOLEAN,
    fee              DOUBLE,
    is_loan          BOOLEAN,
    transfer_window  VARCHAR
);
"""


def setup_db(con: duckdb.DuckDBPyConnection) -> None:
    con.execute(SCHEMA)
    try:
        con.execute("CREATE SEQUENCE IF NOT EXISTS transfer_seq START 1")
    except Exception:
        pass


def insert(con: duckdb.DuckDBPyConnection, df: pd.DataFrame) -> int:
    before = con.execute("SELECT COUNT(*) FROM transfers").fetchone()[0]
    con.execute("""
        INSERT OR IGNORE INTO transfers (
            transfer_id,
            season, player_name, player_id, position, nationality, age,
            from_club, from_club_id, from_league, from_league_tier,
            from_country, from_continent, from_is_youth,
            to_club, to_club_id, to_league, to_league_tier,
            to_country, to_continent, to_is_youth,
            fee, is_loan, transfer_window
        )
        SELECT
            nextval('transfer_seq'),
            season, player_name, player_id, position, nationality, age,
            from_club, from_club_id, from_league, from_league_tier,
            from_country, from_continent, from_is_youth,
            to_club, to_club_id, to_league, to_league_tier,
            to_country, to_continent, to_is_youth,
            fee, is_loan, transfer_window
        FROM df
    """)
    after = con.execute("SELECT COUNT(*) FROM transfers").fetchone()[0]
    return after - before


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main(dry_run: bool = False, only_league: str | None = None) -> None:
    leagues = {only_league: LEAGUES[only_league]} if only_league else LEAGUES

    con = None
    if not dry_run:
        con = duckdb.connect(DB_PATH)
        setup_db(con)

    total = 0

    for league_id, (_, display, _) in leagues.items():
        for season in SEASONS:
            label = f"{display} {season}/{season + 1}"
            print(f"  {label} ...", end="  ", flush=True)

            df = scrape_league_season(league_id, season)
            time.sleep(REQUEST_DELAY)

            if df is None or df.empty:
                print("[no data]")
                continue

            if dry_run:
                print(f"\n--- DRY RUN: {label} ---")
                print(df.to_string())
                print("\nColumns:", df.columns.tolist())
                sys.exit(0)

            inserted = insert(con, df)
            total += inserted
            print(f"+{inserted} rows  (total: {total})")

    if con:
        con.close()
    print(f"\nDone. {total} transfers written to {DB_PATH}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true",
                        help="Scrape one page, print parsed rows, exit without writing DB")
    parser.add_argument("--league", choices=list(LEAGUES.keys()), default=None,
                        help=f"Scrape a single league only (e.g. GB1). Choices: {list(LEAGUES.keys())}")
    args = parser.parse_args()

    if args.league and args.league not in LEAGUES:
        print(f"Unknown league {args.league}. Choices: {list(LEAGUES.keys())}")
        sys.exit(1)

    main(dry_run=args.dry_run, only_league=args.league)
