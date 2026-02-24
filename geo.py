"""
geo.py – static geography lookups for the Transfer Flow Visualiser.

COUNTRY_COORDS  : country name  →  (lat, lng) centroid
LEAGUE_COUNTRY  : league display name  →  country name
"""

COUNTRY_COORDS: dict[str, tuple[float, float]] = {
    # Europe – Big 5 leagues & neighbours
    "England":              (52.5,  -1.5),
    "Spain":                (40.0,  -3.5),
    "Germany":              (51.2,  10.4),
    "Italy":                (41.9,  12.6),
    "France":               (46.2,   2.2),
    "Portugal":             (39.6,  -8.0),
    "Netherlands":          (52.1,   5.3),
    "Belgium":              (50.5,   4.4),
    "Scotland":             (56.5,  -4.0),
    "Türkiye":              (39.0,  35.0),
    "Turkey":               (39.0,  35.0),   # alias
    "Switzerland":          (47.0,   8.2),
    "Austria":              (47.5,  14.6),
    "Greece":               (39.1,  21.8),

    # Eastern / Northern Europe
    "Denmark":              (56.3,   9.5),
    "Sweden":               (60.1,  18.6),
    "Norway":               (60.5,   8.5),
    "Finland":              (64.0,  26.0),
    "Poland":               (51.9,  19.1),
    "Czech Republic":       (49.8,  15.5),
    "Slovakia":             (48.7,  19.7),
    "Hungary":              (47.2,  19.5),
    "Romania":              (45.9,  24.9),
    "Bulgaria":             (42.7,  25.5),
    "Ukraine":              (49.0,  31.5),
    "Russia":               (55.7,  37.6),
    "Belarus":              (53.7,  27.9),
    "Slovenia":             (46.1,  14.9),
    "Croatia":              (45.1,  15.2),
    "Serbia":               (44.0,  21.0),
    "Bosnia and Herzegovina": (43.9, 17.7),
    "Bosnia-Herzegovina":   (43.9,  17.7),
    "North Macedonia":      (41.6,  21.7),
    "Albania":              (41.2,  20.2),
    "Kosovo":               (42.6,  20.9),
    "Montenegro":           (42.7,  19.4),
    "Moldova":              (47.4,  28.4),
    "Armenia":              (40.1,  45.0),
    "Azerbaijan":           (40.1,  47.6),
    "Georgia":              (42.3,  43.4),

    # British Isles extras
    "Ireland":              (53.4,  -8.0),
    "Wales":                (52.1,  -3.8),
    "Northern Ireland":     (54.6,  -6.7),

    # Americas
    "Brazil":               (-14.2, -51.9),
    "Argentina":            (-38.4, -63.6),
    "Colombia":             (  4.6, -74.1),
    "Uruguay":              (-32.5, -55.8),
    "Chile":                (-35.7, -71.5),
    "Peru":                 ( -9.2, -75.0),
    "Ecuador":              ( -1.8, -78.2),
    "Venezuela":            (  6.4, -66.6),
    "Paraguay":             (-23.4, -58.4),
    "Bolivia":              (-16.3, -63.6),
    "United States":        ( 37.1, -95.7),
    "Canada":               ( 56.1,-106.3),
    "Mexico":               ( 23.6,-102.6),
    "Costa Rica":           (  9.7, -83.8),
    "Honduras":             ( 15.2, -86.2),
    "Panama":               (  8.5, -80.8),
    "Jamaica":              ( 18.1, -77.3),
    "Cuba":                 ( 21.5, -79.0),
    "Trinidad and Tobago":  ( 10.7, -61.2),
    "Curaçao":              ( 12.2, -69.0),
    "Curacao":              ( 12.2, -69.0),

    # Africa
    "Morocco":              ( 31.8,  -7.1),
    "Senegal":              ( 14.5, -14.5),
    "Nigeria":              (  9.1,   8.7),
    "Ghana":                (  7.9,  -1.0),
    "Ivory Coast":          (  7.5,  -5.5),
    "Cameroon":             (  3.8,  11.5),
    "Egypt":                ( 26.8,  30.8),
    "South Africa":         (-30.6,  22.9),
    "Tunisia":              ( 33.9,   9.5),
    "Algeria":              ( 28.0,   1.7),
    "DR Congo":             ( -4.0,  21.8),
    "Congo":                ( -0.2,  15.8),
    "Guinea":               ( 11.0, -10.9),
    "Mali":                 ( 17.6,  -1.8),
    "Gabon":                ( -0.8,  11.6),
    "Cape Verde":           ( 16.5, -23.0),

    # Asia / Oceania
    "Japan":                ( 36.2, 138.3),
    "South Korea":          ( 35.9, 127.8),
    "Korea, South":         ( 35.9, 127.8),
    "China":                ( 35.9, 104.2),
    "Australia":            (-25.3, 133.8),
    "New Zealand":          (-40.9, 174.9),
    "Israel":               ( 31.0,  34.9),
    "Saudi Arabia":         ( 23.9,  45.1),
    "Qatar":                ( 25.4,  51.2),
    "United Arab Emirates": ( 23.4,  53.8),
    "Iran":                 ( 32.4,  53.7),
    "Iraq":                 ( 33.2,  43.7),
}

# Maps each league's display name (as stored in to_league) to its host country name
LEAGUE_COUNTRY: dict[str, str] = {
    "Premier League":   "England",
    "La Liga":          "Spain",
    "Bundesliga":       "Germany",
    "Serie A":          "Italy",
    "Ligue 1":          "France",
    "Primeira Liga":    "Portugal",
    "Eredivisie":       "Netherlands",
    "First Division A": "Belgium",
    "Premiership":      "Scotland",
    "Süper Lig":        "Türkiye",
    "Série A":          "Brazil",
    "Superliga":        "Argentina",
    "MLS":              "United States",
}
