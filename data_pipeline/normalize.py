"""Normalization, ASR phonetic alias generation, and Postgres statistical refinement."""

from __future__ import annotations

import re
import unicodedata

import psycopg


def strip_accents(text: str) -> str:
    if not text:
        return ""
    nfkd = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in nfkd if not unicodedata.combining(ch))


def normalize_name(text: str) -> str:
    """Lowercase ASCII alphanumeric normalization for entity & alias matching."""
    ascii_text = strip_accents(text).lower()
    ascii_text = ascii_text.replace("-", " ").replace("'", "").replace(".", " ")
    return re.sub(r"\s+", " ", ascii_text).strip()


def map_position_group(pos_raw: str | None) -> str:
    if not pos_raw:
        return "MID"
    p = pos_raw.upper()
    if "GOAL" in p or p in {"G", "GK"}:
        return "GK"
    if "DEF" in p or "BACK" in p or p in {"D", "CB", "LB", "RB", "WB"}:
        return "DEF"
    if "FOR" in p or "STRIK" in p or "WING" in p or p in {"F", "FW", "ST", "CF", "LW", "RW"}:
        return "FWD"
    return "MID"


def generate_aliases(full_name: str, display_name: str, short_name: str) -> list[str]:
    """Generate spoken/ASR-friendly aliases for a player."""
    candidates: set[str] = set()
    for raw in (full_name, display_name, short_name):
        if not raw:
            continue
        candidates.add(raw.strip())
        ascii_v = strip_accents(raw).strip()
        if ascii_v:
            candidates.add(ascii_v)

    parts = strip_accents(full_name or display_name).strip().split()
    if len(parts) >= 2:
        candidates.add(parts[-1])
        if len(parts) >= 3 and len(parts[-2]) <= 3:
            candidates.add(f"{parts[-2]} {parts[-1]}")
        candidates.add(f"{parts[0]} {parts[-1]}")
        candidates.add(f"{parts[0][0]} {parts[-1]}")

    expanded: set[str] = set()
    for c in candidates:
        expanded.add(c)
        if "ø" in c.lower() or "ö" in c.lower():
            expanded.add(c.replace("ø", "o").replace("Ø", "O").replace("ö", "o").replace("Ö", "O"))
            expanded.add(c.replace("ø", "oe").replace("Ø", "Oe").replace("ö", "oe").replace("Ö", "Oe"))
        if "ä" in c.lower() or "æ" in c.lower():
            expanded.add(c.replace("ä", "a").replace("Ä", "A").replace("æ", "ae").replace("Æ", "Ae"))
        if "ü" in c.lower():
            expanded.add(c.replace("ü", "u").replace("Ü", "U"))

    return sorted(a for a in expanded if len(a) >= 3)


def safe_div(num: float | None, den: float | None, default: float = 0.0) -> float:
    if num is None or den is None or den <= 0:
        return default
    return float(num) / float(den)


def compute_refined_stats(conn: psycopg.Connection) -> None:
    """Compute per-90 rates, efficiency deltas, positional percentiles, and career rollups in Postgres."""
    with conn.cursor() as cur:
        rows = cur.execute(
            """
            SELECT player_id, season, team_id, league_code, starts, sub_ins, minutes,
                   minutes_estimated, goals, assists, shots, shots_on_target, xg, xa
            FROM player_season_stats
            """
        ).fetchall()

        updates = []
        for r in rows:
            mins = r["minutes"] or 0
            mins_est = bool(r["minutes_estimated"])
            if mins <= 0 and (r["starts"] or r["sub_ins"]):
                mins = (r["starts"] or 0) * 78 + (r["sub_ins"] or 0) * 22
                mins_est = True

            ninety = mins / 90.0 if mins > 0 else 0.0
            goals = r["goals"] or 0
            assists = r["assists"] or 0
            shots = r["shots"] or 0
            sot = r["shots_on_target"] or 0
            xg = r["xg"]
            xa = r["xa"]

            g90 = round(safe_div(goals, ninety), 3) if ninety >= 0.5 else 0.0
            a90 = round(safe_div(assists, ninety), 3) if ninety >= 0.5 else 0.0
            ga90 = round(safe_div(goals + assists, ninety), 3) if ninety >= 0.5 else 0.0
            sh90 = round(safe_div(shots, ninety), 3) if ninety >= 0.5 else 0.0
            sot90 = round(safe_div(sot, ninety), 3) if ninety >= 0.5 else 0.0
            xg90 = round(safe_div(xg, ninety), 3) if (xg is not None and ninety >= 0.5) else None
            xa90 = round(safe_div(xa, ninety), 3) if (xa is not None and ninety >= 0.5) else None
            shot_acc = round(safe_div(sot * 100.0, shots), 1)
            conv = round(safe_div(goals * 100.0, shots), 1)
            xg_delta = round(goals - xg, 2) if xg is not None else None
            xa_delta = round(assists - xa, 2) if xa is not None else None

            updates.append(
                (
                    mins, mins_est, g90, a90, ga90, sh90, sot90, xg90, xa90,
                    shot_acc, conv, xg_delta, xa_delta,
                    r["player_id"], r["season"], r["team_id"],
                )
            )

        cur.executemany(
            """
            UPDATE player_season_stats
            SET minutes = %s, minutes_estimated = %s,
                goals_per_90 = %s, assists_per_90 = %s, ga_per_90 = %s,
                shots_per_90 = %s, sot_per_90 = %s, xg_per_90 = %s, xa_per_90 = %s,
                shot_accuracy_pct = %s, goal_conversion_pct = %s,
                xg_delta = %s, xa_delta = %s
            WHERE player_id = %s AND season = %s AND team_id = %s
            """,
            updates,
        )

        # Positional percentiles within (league_code, season, position_group) for >= 3 apps
        cohort_rows = cur.execute(
            """
            SELECT pss.player_id, pss.season, pss.team_id, pss.league_code,
                   p.position_group, pss.goals_per_90, pss.shots_per_90, pss.xg_per_90
            FROM player_season_stats pss
            JOIN players p ON p.player_id = pss.player_id
            WHERE pss.appearances >= 3
            """
        ).fetchall()

        buckets: dict[tuple[str, int, str], list[dict]] = {}
        for row in cohort_rows:
            key = (row["league_code"], row["season"], row["position_group"] or "MID")
            buckets.setdefault(key, []).append(row)

        pct_updates = []
        for _, items in buckets.items():
            n = len(items)
            if n <= 1:
                continue
            goals_sorted = sorted(x["goals_per_90"] or 0.0 for x in items)
            shots_sorted = sorted(x["shots_per_90"] or 0.0 for x in items)
            xg_vals = sorted(x["xg_per_90"] for x in items if x["xg_per_90"] is not None)

            for x in items:
                g_val = x["goals_per_90"] or 0.0
                s_val = x["shots_per_90"] or 0.0
                pct_g = round((sum(1 for v in goals_sorted if v <= g_val) / n) * 100.0, 1)
                pct_s = round((sum(1 for v in shots_sorted if v <= s_val) / n) * 100.0, 1)
                pct_xg = None
                if x["xg_per_90"] is not None and len(xg_vals) > 1:
                    pct_xg = round((sum(1 for v in xg_vals if v <= x["xg_per_90"]) / len(xg_vals)) * 100.0, 1)
                pct_updates.append((pct_g, pct_s, pct_xg, x["player_id"], x["season"], x["team_id"]))

        cur.executemany(
            """
            UPDATE player_season_stats
            SET pct_goals_in_pos = %s, pct_shots_in_pos = %s, pct_xg_in_pos = %s
            WHERE player_id = %s AND season = %s AND team_id = %s
            """,
            pct_updates,
        )

        # Career rollup (computing career_xg_delta strictly over seasons with xG!)
        cur.execute("DELETE FROM player_career_summary")
        cur.execute(
            """
            INSERT INTO player_career_summary (
                player_id, seasons_tracked, total_appearances, total_starts,
                total_minutes, total_goals, total_assists, total_shots, total_sot,
                total_xg, total_xa, career_goals_per_90, career_ga_per_90, career_xg_delta
            )
            SELECT
                player_id,
                COUNT(DISTINCT season),
                SUM(appearances),
                SUM(starts),
                SUM(minutes),
                SUM(goals),
                SUM(assists),
                SUM(shots),
                SUM(shots_on_target),
                CASE WHEN COUNT(xg) > 0 THEN ROUND(SUM(COALESCE(xg, 0))::numeric, 2)::double precision ELSE NULL END,
                CASE WHEN COUNT(xa) > 0 THEN ROUND(SUM(COALESCE(xa, 0))::numeric, 2)::double precision ELSE NULL END,
                CASE WHEN SUM(minutes) >= 90 THEN ROUND((SUM(goals) * 90.0 / SUM(minutes))::numeric, 3)::double precision ELSE 0.0 END,
                CASE WHEN SUM(minutes) >= 90 THEN ROUND(((SUM(goals) + SUM(assists)) * 90.0 / SUM(minutes))::numeric, 3)::double precision ELSE 0.0 END,
                CASE WHEN COUNT(xg) > 0 THEN ROUND(SUM(CASE WHEN xg IS NOT NULL THEN goals - xg ELSE 0 END)::numeric, 2)::double precision ELSE NULL END
            FROM player_season_stats
            GROUP BY player_id
            """
        )

        # Recent 5-match club form in team_season_stats
        tss_rows = cur.execute("SELECT team_id, season FROM team_season_stats").fetchall()
        form_updates = []
        for row in tss_rows:
            tid = row["team_id"]
            season = row["season"]
            matches = cur.execute(
                """
                SELECT home_team_id, away_team_id, home_score, away_score
                FROM team_matches
                WHERE completed = TRUE AND season = %s AND (home_team_id = %s OR away_team_id = %s)
                ORDER BY match_date DESC
                LIMIT 5
                """,
                (season, tid, tid),
            ).fetchall()
            letters = []
            for m in reversed(matches):
                hs, aws = m["home_score"], m["away_score"]
                if hs is None or aws is None:
                    continue
                if m["home_team_id"] == tid:
                    letters.append("W" if hs > aws else ("D" if hs == aws else "L"))
                else:
                    letters.append("W" if aws > hs else ("D" if aws == hs else "L"))
            form_updates.append(("".join(letters), tid, season))

        cur.executemany(
            "UPDATE team_season_stats SET recent_form = %s WHERE team_id = %s AND season = %s",
            form_updates,
        )
    conn.commit()
