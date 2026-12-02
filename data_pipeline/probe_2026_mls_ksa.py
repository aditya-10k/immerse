"""Check 2026 Postgres coverage, Rashford history, and probe MLS (usa.1) + Saudi Pro League (ksa.1)."""

import requests
from data_pipeline.db import get_conn

print("=== 1. POSTGRES SEASON COVERAGE BY LEAGUE ===")
with get_conn() as conn, conn.cursor() as cur:
    for r in cur.execute(
        """
        SELECT league_code, season, COUNT(*) AS rows, SUM(goals) AS total_goals
        FROM player_season_stats
        GROUP BY league_code, season
        ORDER BY league_code, season DESC
        """
    ).fetchall():
        print(dict(r))

    print("\n=== 2. MARCUS RASHFORD IN POSTGRES ===")
    for r in cur.execute(
        """
        SELECT p.canonical_name, t.name AS current_team, pss.season, pss.league_code,
               t2.name AS stat_team, pss.appearances, pss.goals, pss.assists, pss.xg
        FROM players p
        LEFT JOIN teams t ON t.team_id = p.current_team_id
        LEFT JOIN player_season_stats pss ON pss.player_id = p.player_id
        LEFT JOIN teams t2 ON t2.team_id = pss.team_id
        WHERE p.normalized_name LIKE '%rashford%'
        ORDER BY pss.season DESC
        """
    ).fetchall():
        print(dict(r))

print("\n=== 3. PROBE MLS (usa.1) & SAUDI PRO LEAGUE (ksa.1) ===")
for code, slug in [("MLS", "usa.1"), ("Saudi_Pro", "ksa.1")]:
    t_resp = requests.get(f"https://site.api.espn.com/apis/site/v2/sports/soccer/{slug}/teams", timeout=10).json()
    teams = t_resp.get("sports", [{}])[0].get("leagues", [{}])[0].get("teams", [])
    print(f"{code} ({slug}): {len(teams)} teams")
    for yr in [2026, 2025, 2024, 2023, 2022]:
        st = requests.get(f"https://site.api.espn.com/apis/v2/sports/soccer/{slug}/standings", params={"season": yr}, timeout=10)
        ch = st.json().get("children", []) if st.status_code == 200 else []
        entries = sum(len(c.get("standings", {}).get("entries", [])) for c in ch)
        print(f"  standings {yr}: status={st.status_code}, conferences={len(ch)}, entries={entries}")

    if teams:
        t0 = teams[0]["team"]
        # Test Inter Miami or Al-Nassr if present
        target = next((x["team"] for x in teams if "Miami" in x["team"]["displayName"] or "Nassr" in x["team"]["displayName"]), t0)
        ros = requests.get(f"https://site.api.espn.com/apis/site/v2/sports/soccer/{slug}/teams/{target['id']}/roster?season=2026", timeout=10).json()
        ath = ros.get("athletes", [])
        print(f"  Sample roster {target['displayName']} (2026): {len(ath)} players")
        if ath:
            print("   sample:", ath[0].get("fullName"), "| headshot:", ath[0].get("headshot"))
