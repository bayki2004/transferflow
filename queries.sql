-- =============================================================================
-- SQL Query Reference  –  Football Transfers (DuckDB)
-- =============================================================================
-- Run any query with:
--   duckdb transfers.duckdb "SELECT ..."
-- Or open an interactive session:
--   duckdb transfers.duckdb
-- Then paste queries directly.
-- =============================================================================


-- ============================================================
-- 1. BASICS  –  SELECT, WHERE, ORDER BY, LIMIT
-- ============================================================

-- All columns for every transfer
SELECT * FROM transfers;

-- Only a few useful columns
SELECT season, player_name, from_club, to_club, fee
FROM transfers;

-- Transfers with a known fee, most expensive first
SELECT player_name, from_club, to_club, fee, season
FROM transfers
WHERE fee IS NOT NULL
ORDER BY fee DESC
LIMIT 20;

-- All transfers TO the Premier League
SELECT player_name, from_country, to_club, fee, season
FROM transfers
WHERE to_league = 'Premier League'
ORDER BY fee DESC NULLS LAST;

-- Loans only
SELECT player_name, from_club, to_club, season
FROM transfers
WHERE is_loan = TRUE
LIMIT 50;

-- Filter by multiple leagues with IN
SELECT player_name, from_league, to_league, fee
FROM transfers
WHERE to_league IN ('Premier League', 'La Liga', 'Bundesliga')
  AND fee IS NOT NULL;


-- ============================================================
-- 2. AGGREGATION  –  COUNT, SUM, AVG, MIN, MAX, GROUP BY
-- ============================================================

-- How many transfers per season?
SELECT season, COUNT(*) AS num_transfers
FROM transfers
GROUP BY season
ORDER BY season;

-- Total spend per league (arrivals), descending
SELECT to_league, SUM(fee) AS total_spent
FROM transfers
WHERE fee IS NOT NULL
GROUP BY to_league
ORDER BY total_spent DESC;

-- Average fee by player position
SELECT position, ROUND(AVG(fee) / 1e6, 2) AS avg_fee_millions, COUNT(*) AS n
FROM transfers
WHERE fee IS NOT NULL
GROUP BY position
ORDER BY avg_fee_millions DESC;

-- Min / max / average age of transferred players per league
SELECT to_league,
       MIN(age)              AS youngest,
       MAX(age)              AS oldest,
       ROUND(AVG(age), 1)   AS avg_age
FROM transfers
WHERE age IS NOT NULL
GROUP BY to_league
ORDER BY avg_age;

-- Count loans vs permanent per league
SELECT to_league,
       COUNT(*) FILTER (WHERE is_loan = TRUE)  AS loans,
       COUNT(*) FILTER (WHERE is_loan = FALSE) AS permanent
FROM transfers
GROUP BY to_league
ORDER BY permanent DESC;

-- Transfers by window (summer vs winter)
SELECT transfer_window, COUNT(*) AS n
FROM transfers
GROUP BY transfer_window;


-- ============================================================
-- 3. HAVING  –  filter on aggregated values
-- ============================================================

-- Leagues that spent more than €500 million total
SELECT to_league, SUM(fee) AS total_spent
FROM transfers
WHERE fee IS NOT NULL
GROUP BY to_league
HAVING SUM(fee) > 500_000_000
ORDER BY total_spent DESC;

-- Clubs that bought more than 20 players in a single season
SELECT to_club, season, COUNT(*) AS signings
FROM transfers
WHERE is_loan = FALSE
GROUP BY to_club, season
HAVING COUNT(*) > 20
ORDER BY signings DESC;


-- ============================================================
-- 4. THE MATRIX  –  country/league to country/league flow
-- ============================================================

-- Transfer counts: from_country  →  to_country
SELECT
    from_country,
    to_country,
    COUNT(*) AS transfers
FROM transfers
WHERE from_country IS NOT NULL
  AND to_country   IS NOT NULL
  AND from_country <> to_country   -- exclude domestic moves
GROUP BY from_country, to_country
ORDER BY transfers DESC;

-- Same matrix but with total fees
SELECT
    from_league,
    to_league,
    COUNT(*)       AS num_transfers,
    SUM(fee)       AS total_fee,
    ROUND(AVG(fee) / 1e6, 2) AS avg_fee_millions
FROM transfers
WHERE from_league IS NOT NULL
  AND to_league   IS NOT NULL
  AND from_league <> to_league
  AND fee IS NOT NULL
GROUP BY from_league, to_league
ORDER BY total_fee DESC
LIMIT 30;

-- PIVOT: show Premier League arrivals FROM each country as columns
-- (DuckDB supports PIVOT natively)
PIVOT (
    SELECT to_league, from_country, COUNT(*) AS n
    FROM transfers
    WHERE to_league = 'Premier League'
      AND from_country IS NOT NULL
    GROUP BY to_league, from_country
)
ON from_country
USING SUM(n);


-- ============================================================
-- 5. SUBQUERIES  –  queries inside queries
-- ============================================================

-- Players who moved leagues more than once (appeared in multiple distinct to_leagues)
SELECT player_name, COUNT(DISTINCT to_league) AS leagues_played_in
FROM transfers
GROUP BY player_name
HAVING COUNT(DISTINCT to_league) > 2
ORDER BY leagues_played_in DESC
LIMIT 20;

-- Transfers that cost more than the average fee for that position
SELECT player_name, position, fee, season
FROM transfers t
WHERE fee > (
    SELECT AVG(fee)
    FROM transfers
    WHERE position = t.position
      AND fee IS NOT NULL
)
ORDER BY fee DESC;


-- ============================================================
-- 6. CTEs  –  Common Table Expressions (WITH clause)
-- ============================================================

-- Step-by-step: find the most expensive transfer per season
WITH ranked AS (
    SELECT
        season,
        player_name,
        fee,
        to_league,
        ROW_NUMBER() OVER (PARTITION BY season ORDER BY fee DESC) AS rn
    FROM transfers
    WHERE fee IS NOT NULL
)
SELECT season, player_name, fee, to_league
FROM ranked
WHERE rn = 1
ORDER BY season;

-- Net spend per club (spent minus received)
WITH spending AS (
    SELECT to_club AS club, SUM(fee) AS spent
    FROM transfers
    WHERE fee IS NOT NULL AND is_loan = FALSE
    GROUP BY to_club
),
income AS (
    SELECT from_club AS club, SUM(fee) AS received
    FROM transfers
    WHERE fee IS NOT NULL AND is_loan = FALSE
    GROUP BY from_club
)
SELECT
    COALESCE(s.club, i.club)    AS club,
    COALESCE(s.spent,    0)     AS spent,
    COALESCE(i.received, 0)     AS received,
    COALESCE(s.spent, 0) - COALESCE(i.received, 0) AS net_spend
FROM spending s
FULL OUTER JOIN income i ON s.club = i.club
ORDER BY net_spend DESC
LIMIT 30;


-- ============================================================
-- 7. WINDOW FUNCTIONS  –  rankings and running totals
-- ============================================================

-- Rank clubs by total spend within each league (per season)
SELECT
    season,
    to_league,
    to_club,
    SUM(fee)  AS club_spend,
    RANK() OVER (PARTITION BY season, to_league ORDER BY SUM(fee) DESC) AS spending_rank
FROM transfers
WHERE fee IS NOT NULL AND is_loan = FALSE
GROUP BY season, to_league, to_club
ORDER BY season, to_league, spending_rank;

-- Running total of money spent in the Premier League over the years
SELECT
    season,
    SUM(fee)                                       AS season_spend,
    SUM(SUM(fee)) OVER (ORDER BY season)           AS cumulative_spend
FROM transfers
WHERE to_league = 'Premier League' AND fee IS NOT NULL
GROUP BY season
ORDER BY season;

-- Each transfer annotated with its percentile within that season
SELECT
    player_name,
    season,
    fee,
    PERCENT_RANK() OVER (PARTITION BY season ORDER BY fee) AS fee_percentile
FROM transfers
WHERE fee IS NOT NULL
ORDER BY season, fee_percentile DESC;


-- ============================================================
-- 8. HANDY UTILITY QUERIES
-- ============================================================

-- How many rows in the database?
SELECT COUNT(*) AS total_transfers FROM transfers;

-- How many distinct leagues are covered?
SELECT COUNT(DISTINCT to_league) AS leagues FROM transfers;

-- Seasons covered
SELECT DISTINCT season FROM transfers ORDER BY season;

-- Check for NULLs per column
SELECT
    COUNT(*) - COUNT(player_name)  AS missing_player_name,
    COUNT(*) - COUNT(fee)          AS missing_fee,
    COUNT(*) - COUNT(from_country) AS missing_from_country,
    COUNT(*) - COUNT(position)     AS missing_position
FROM transfers;

-- Sample a random 10 rows
SELECT * FROM transfers USING SAMPLE 10;
