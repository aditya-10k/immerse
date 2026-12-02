"""Automated Data Validation & Cross-Source Reconciliation Suite for Immerse."""

from __future__ import annotations

import json
import requests

from db import get_conn
from normalize import normalize_name


def run_validation() -> dict:
    report: dict = {"checks": [], "warnings": [], "failures": []}

    def ok(name: str, detail: str) -> None:
        report["checks"].append({"status": "PASS", "check": name, "detail": detail})

    def warn(name: str, detail: str) -> None:
        report["warnings"].append({"status": "WARN", "check": name, "detail": detail})

    def fail(name: str, detail: str) -> None:
        report["failures"].append({"status": "FAIL", "check": name, "detail": detail})

    with get_conn() as conn, conn.cursor() as cur:
        # 1. Coverage & Completeness
        leagues = cur.execute(
            """
            SELECT l.league_code,
                   COUNT(DISTINCT t.team_id) AS teams,
                   COUNT(DISTINCT p.player_id) AS players,
                   COUNT(DISTINCT CASE WHEN p.cutout_url IS NOT NULL THEN p.player_id END) AS cutouts
            FROM leagues l
            LEFT JOIN teams t ON t.league_code = l.league_code
            LEFT JOIN players p ON p.current_league_code = l.league_code
            GROUP BY l.league_code
            ORDER BY l.league_code
            """
        ).fetchall()
        if len(leagues) == 7:
            ok("7-League Coverage", json.dumps([dict(r) for r in leagues]))
        else:
            fail("7-League Coverage", f"Expected 7 leagues (Top 5 + MLS + Saudi Pro), got {len(leagues)}")

        season_teams = cur.execute(
            """
            SELECT league_code, season, COUNT(*) AS clubs
            FROM team_season_stats
            GROUP BY league_code, season
            ORDER BY league_code, season
            """
        ).fetchall()
        expected_clubs = {
            "EPL": 20, "La_Liga": 20, "Serie_A": 20, "Bundesliga": 18, "Ligue_1": 18,
            "MLS": 30, "Saudi_Pro": 18,
        }
        special_counts = {
            ("Ligue_1", 2022): 20,
            ("MLS", 2022): 28,
            ("MLS", 2023): 29,
            ("MLS", 2024): 29,
            ("Saudi_Pro", 2022): 16,
        }
        bad_counts = [
            dict(r) for r in season_teams
            if r["clubs"] != special_counts.get((r["league_code"], r["season"]), expected_clubs.get(r["league_code"]))
        ]
        if not bad_counts:
            ok("Season Club Counts", f"All {len(season_teams)} league-season tables match historical club counts")
        else:
            warn("Season Club Counts", f"Unexpected club counts: {bad_counts[:5]}")

        # 2. Statistical Invariants
        bad_sot = cur.execute(
            "SELECT COUNT(*) AS c FROM player_season_stats WHERE shots_on_target > shots"
        ).fetchone()["c"]
        if bad_sot == 0:
            ok("Shots on Target <= Shots", "0 violations across all player-season rows")
        else:
            warn("Shots on Target <= Shots", f"{bad_sot} rows have SOT > shots (provider quirk)")

        bad_standings = cur.execute(
            "SELECT COUNT(*) AS c FROM team_season_stats WHERE wins + draws + losses != games_played"
        ).fetchone()["c"]
        if bad_standings == 0:
            ok("Standings W+D+L == GP", "0 violations")
        else:
            fail("Standings W+D+L == GP", f"{bad_standings} invalid standing rows")

        bad_pct = cur.execute(
            """
            SELECT COUNT(*) AS c FROM player_season_stats
            WHERE pct_goals_in_pos < 0 OR pct_goals_in_pos > 100
               OR shot_accuracy_pct < 0 OR shot_accuracy_pct > 100
            """
        ).fetchone()["c"]
        if bad_pct == 0:
            ok("Percentage Bounds [0..100]", "All accuracy and percentile metrics within [0, 100]")
        else:
            fail("Percentage Bounds [0..100]", f"{bad_pct} out-of-range rows")

        # 3. Cross-League Career xG Delta Sanity (no Harry Kane mismatch!)
        bad_career_delta = cur.execute(
            """
            SELECT p.canonical_name, pcs.career_xg_delta,
                   ROUND(SUM(CASE WHEN pss.xg IS NOT NULL THEN pss.goals - pss.xg ELSE 0 END)::numeric, 2) AS expected_delta
            FROM player_career_summary pcs
            JOIN players p ON p.player_id = pcs.player_id
            JOIN player_season_stats pss ON pss.player_id = pcs.player_id
            WHERE pcs.career_xg_delta IS NOT NULL
            GROUP BY p.player_id, p.canonical_name, pcs.career_xg_delta
            HAVING ABS(pcs.career_xg_delta - ROUND(SUM(CASE WHEN pss.xg IS NOT NULL THEN pss.goals - pss.xg ELSE 0 END)::numeric, 2)::double precision) > 0.05
            """
        ).fetchall()
        if not bad_career_delta:
            ok("Career xG Delta Integrity", "Verified across multi-league transfers (e.g. Harry Kane)")
        else:
            fail("Career xG Delta Integrity", f"Mismatches: {[dict(r) for r in bad_career_delta[:5]]}")

        # 4. Per-90 Outlier Check (>= 270 mins)
        outliers = cur.execute(
            """
            SELECT p.canonical_name, pss.season, pss.goals, pss.minutes, pss.goals_per_90
            FROM player_season_stats pss
            JOIN players p ON p.player_id = pss.player_id
            WHERE pss.minutes >= 270 AND pss.goals_per_90 > 3.0
            """
        ).fetchall()
        if not outliers:
            ok("Per-90 Outlier Guard", "0 impossible goals/90 outliers for players >= 270 mins")
        else:
            warn("Per-90 Outlier Guard", f"High outliers: {[dict(r) for r in outliers]}")

        # 5. Cross-Source Reconciliation: Live FPL 2026 vs ESPN 2026 EPL Goals
        try:
            fpl = requests.get("https://fantasy.premierleague.com/api/bootstrap-static/", timeout=10).json()
            fpl_by_code = {int(el["code"]): el for el in fpl.get("elements", []) if el.get("code")}
            epl_rows = cur.execute(
                """
                SELECT p.canonical_name, p.fpl_code, pss.goals, pss.assists
                FROM players p
                JOIN player_season_stats pss ON pss.player_id = p.player_id
                WHERE p.fpl_code IS NOT NULL AND pss.season = 2026 AND pss.league_code = 'EPL'
                """
            ).fetchall()
            mismatches = []
            compared = 0
            for r in epl_rows:
                f_el = fpl_by_code.get(r["fpl_code"])
                if not f_el:
                    continue
                compared += 1
                diff_g = abs((r["goals"] or 0) - int(f_el.get("goals_scored", 0) or 0))
                if diff_g > 2:
                    mismatches.append(
                        {
                            "player": r["canonical_name"],
                            "espn_goals": r["goals"],
                            "fpl_goals": f_el.get("goals_scored"),
                        }
                    )
            if not mismatches:
                ok("ESPN vs FPL Reconciliation (2026)", f"Checked {compared} matched EPL players; 0 goal mismatches > 2")
            else:
                warn("ESPN vs FPL Reconciliation (2026)", f"{len(mismatches)} mismatches (likely fuzzy match review): {mismatches[:5]}")
        except Exception as exc:
            warn("ESPN vs FPL Reconciliation (2026)", f"Skipped network check: {exc}")

        # 6. Ambiguous ASR Alias Check (important for live Whisper matching)
        ambiguous = cur.execute(
            """
            SELECT alias_normalized, COUNT(DISTINCT player_id) AS player_count
            FROM player_aliases
            GROUP BY alias_normalized
            HAVING COUNT(DISTINCT player_id) >= 5
            ORDER BY player_count DESC
            LIMIT 8
            """
        ).fetchall()
        ok(
            "ASR Alias Collision Audit",
            f"Top multi-player surnames requiring match-squad scoping: {[dict(a) for a in ambiguous]}",
        )

        # 7. Sample Live Media Asset Check (TheSportsDB cutouts & ESPN club logos; FPL CDN uses browser no-referrer)
        sample_urls = cur.execute(
            """
            (SELECT cutout_url AS url FROM players WHERE cutout_url IS NOT NULL AND photo_source != 'fpl_cdn' ORDER BY RANDOM() LIMIT 8)
            UNION ALL
            (SELECT logo_url AS url FROM teams WHERE logo_url IS NOT NULL ORDER BY RANDOM() LIMIT 7)
            """
        ).fetchall()
        broken = []
        for row in sample_urls:
            try:
                resp = requests.get(row["url"], headers={"User-Agent": "Mozilla/5.0"}, timeout=6, stream=True)
                if resp.status_code >= 400:
                    broken.append((row["url"], resp.status_code))
                resp.close()
            except Exception as exc:
                broken.append((row["url"], str(exc)))
        if not broken:
            ok("Media Asset Live Check", f"{len(sample_urls)}/{len(sample_urls)} sampled player cutouts & club crests returned HTTP < 400")
        else:
            warn("Media Asset Live Check", f"{len(broken)} broken URLs: {broken[:3]}")

    return report


if __name__ == "__main__":
    res = run_validation()
    print(json.dumps(res, indent=2))
    if res["failures"]:
        raise SystemExit(1)
