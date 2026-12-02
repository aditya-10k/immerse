"""Multi-source Top-5-League Football Data Collector writing directly to PostgreSQL."""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
import json
import time
from typing import Any

import pandas as pd
import psycopg
import requests
from rapidfuzz import fuzz, process

from db import apply_migrations, get_conn
from normalize import (
    compute_refined_stats,
    generate_aliases,
    map_position_group,
    normalize_name,
)

LEAGUES = {
    "EPL": {"slug": "eng.1", "name": "Premier League", "country": "England"},
    "La_Liga": {"slug": "esp.1", "name": "LaLiga", "country": "Spain"},
    "Bundesliga": {"slug": "ger.1", "name": "Bundesliga", "country": "Germany"},
    "Serie_A": {"slug": "ita.1", "name": "Serie A", "country": "Italy"},
    "Ligue_1": {"slug": "fra.1", "name": "Ligue 1", "country": "France"},
    "MLS": {"slug": "usa.1", "name": "MLS", "country": "USA"},
    "Saudi_Pro": {"slug": "ksa.1", "name": "Saudi Pro League", "country": "Saudi Arabia"},
}

DEFAULT_SEASONS = [2022, 2023, 2024, 2025, 2026]
VAASTAV_SEASONS = {
    2022: "2022-23",
    2023: "2023-24",
    2024: "2024-25",
    2025: "2025-26",
}

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36"
    )
}

SESSION = requests.Session()
SESSION.headers.update(HEADERS)


def fetch_json(url: str, params: dict[str, Any] | None = None, timeout: int = 15) -> dict[str, Any] | None:
    for attempt in range(3):
        try:
            resp = SESSION.get(url, params=params, timeout=timeout)
            if resp.status_code == 200:
                return resp.json()
            if resp.status_code in (400, 404):
                return None
        except requests.RequestException:
            pass
        time.sleep(0.4 * (attempt + 1))
    return None


def parse_espn_stats(athlete: dict[str, Any]) -> dict[str, float]:
    out: dict[str, float] = {}
    cats = athlete.get("statistics", {}).get("splits", {}).get("categories", [])
    for cat in cats:
        for st in cat.get("stats", []):
            name = st.get("name")
            val = st.get("value")
            if name is not None and val is not None:
                try:
                    out[name] = float(val)
                except (TypeError, ValueError):
                    pass
    return out


def collect_teams_and_standings(
    conn: psycopg.Connection, seasons: list[int], league_codes: list[str] | None = None
) -> dict[str, list[dict[str, str]]]:
    teams_by_league: dict[str, list[dict[str, str]]] = {}
    selected = {k: v for k, v in LEAGUES.items() if not league_codes or k in league_codes}

    with conn.cursor() as cur:
        for l_code, meta in selected.items():
            cur.execute(
                """
                INSERT INTO leagues (league_code, espn_slug, name, country)
                VALUES (%s, %s, %s, %s)
                ON CONFLICT (league_code) DO UPDATE
                SET espn_slug = EXCLUDED.espn_slug, name = EXCLUDED.name, country = EXCLUDED.country
                """,
                (l_code, meta["slug"], meta["name"], meta["country"]),
            )

            data = fetch_json(
                f"https://site.api.espn.com/apis/site/v2/sports/soccer/{meta['slug']}/teams"
            )
            raw_teams = (
                (data or {})
                .get("sports", [{}])[0]
                .get("leagues", [{}])[0]
                .get("teams", [])
            )
            teams_by_league[l_code] = []
            for item in raw_teams:
                t = item.get("team", {})
                espn_id = str(t.get("id"))
                team_id = f"espn_t_{espn_id}"
                logos = t.get("logos") or []
                logo_default = logos[0]["href"] if logos else None
                logo_dark = next((l["href"] for l in logos if "dark" in (l.get("rel") or [])), logo_default)

                cur.execute(
                    """
                    INSERT INTO teams (
                        team_id, espn_id, league_code, name, short_name,
                        abbreviation, color, logo_url, logo_dark_url
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (team_id) DO UPDATE SET
                        name = EXCLUDED.name, short_name = EXCLUDED.short_name,
                        abbreviation = EXCLUDED.abbreviation, color = EXCLUDED.color,
                        logo_url = EXCLUDED.logo_url, logo_dark_url = EXCLUDED.logo_dark_url
                    """,
                    (
                        team_id, espn_id, l_code,
                        t.get("displayName", ""), t.get("shortDisplayName", ""),
                        t.get("abbreviation", ""), t.get("color", ""),
                        logo_default, logo_dark,
                    ),
                )
                teams_by_league[l_code].append(
                    {
                        "team_id": team_id, "espn_id": espn_id,
                        "league_code": l_code, "slug": meta["slug"],
                        "name": t.get("displayName", ""),
                    }
                )

            for season in seasons:
                st_data = fetch_json(
                    f"https://site.api.espn.com/apis/v2/sports/soccer/{meta['slug']}/standings",
                    params={"season": season},
                )
                children = (st_data or {}).get("children", [])
                if not children:
                    continue
                entries = [
                    entry
                    for child in children
                    for entry in child.get("standings", {}).get("entries", [])
                ]
                for entry in entries:
                    t = entry.get("team", {})
                    espn_id = str(t.get("id"))
                    team_id = f"espn_t_{espn_id}"
                    logos = t.get("logos") or []
                    logo_def = logos[0]["href"] if logos else None
                    cur.execute(
                        """
                        INSERT INTO teams (
                            team_id, espn_id, league_code, name, short_name,
                            abbreviation, color, logo_url, logo_dark_url
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                        ON CONFLICT (team_id) DO NOTHING
                        """,
                        (
                            team_id, espn_id, l_code,
                            t.get("displayName", ""), t.get("shortDisplayName", ""),
                            t.get("abbreviation", ""), t.get("color", ""),
                            logo_def, logo_def,
                        ),
                    )
                    if not any(x["espn_id"] == espn_id for x in teams_by_league[l_code]):
                        teams_by_league[l_code].append(
                            {
                                "team_id": team_id, "espn_id": espn_id,
                                "league_code": l_code, "slug": meta["slug"],
                                "name": t.get("displayName", ""),
                            }
                        )

                    smap = {s.get("name"): s.get("value") for s in entry.get("stats", []) if s.get("name")}
                    cur.execute(
                        """
                        INSERT INTO team_season_stats (
                            team_id, season, league_code, rank, games_played,
                            wins, draws, losses, goals_for, goals_against, goal_diff, points
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                        ON CONFLICT (team_id, season) DO UPDATE SET
                            rank = EXCLUDED.rank, games_played = EXCLUDED.games_played,
                            wins = EXCLUDED.wins, draws = EXCLUDED.draws, losses = EXCLUDED.losses,
                            goals_for = EXCLUDED.goals_for, goals_against = EXCLUDED.goals_against,
                            goal_diff = EXCLUDED.goal_diff, points = EXCLUDED.points
                        """,
                        (
                            team_id, season, l_code,
                            int(smap["rank"]) if smap.get("rank") is not None else None,
                            int(smap.get("gamesPlayed", 0) or 0),
                            int(smap.get("wins", 0) or 0),
                            int(smap.get("ties", 0) or 0),
                            int(smap.get("losses", 0) or 0),
                            int(smap.get("pointsFor", 0) or 0),
                            int(smap.get("pointsAgainst", 0) or 0),
                            int(smap.get("pointDifferential", 0) or 0),
                            int(smap.get("points", 0) or 0),
                        ),
                    )
    conn.commit()
    return teams_by_league


def _fetch_team_roster(task: tuple[dict[str, str], int]) -> tuple[dict[str, str], int, list[dict[str, Any]]]:
    team, season = task
    url = f"https://site.api.espn.com/apis/site/v2/sports/soccer/{team['slug']}/teams/{team['espn_id']}/roster"
    data = fetch_json(url, params={"season": season}, timeout=12)
    return team, season, (data or {}).get("athletes") or []


def collect_players_and_stats(
    conn: psycopg.Connection, teams_by_league: dict[str, list[dict[str, str]]], seasons: list[int]
) -> None:
    tasks = [
        (team, season)
        for league_teams in teams_by_league.values()
        for team in league_teams
        for season in sorted(seasons)
    ]
    print(f"Fetching {len(tasks)} team-season rosters across Top 5 leagues...")

    results = []
    with ThreadPoolExecutor(max_workers=12) as pool:
        futures = [pool.submit(_fetch_team_roster, t) for t in tasks]
        for idx, fut in enumerate(as_completed(futures), 1):
            results.append(fut.result())
            if idx % 100 == 0 or idx == len(futures):
                print(f"  Rosters fetched: {idx}/{len(futures)}")

    results.sort(key=lambda x: x[1])
    latest_season = max(seasons)

    with conn.cursor() as cur:
        for team, season, athletes in results:
            for ath in athletes:
                espn_pid = str(ath.get("id") or "")
                if not espn_pid:
                    continue
                player_id = f"espn_p_{espn_pid}"
                full_name = ath.get("fullName") or ath.get("displayName") or ""
                display_name = ath.get("displayName") or full_name
                short_name = ath.get("shortName") or display_name
                if not full_name:
                    continue

                pos = (ath.get("position") or {}).get("displayName") or (ath.get("position") or {}).get("abbreviation")
                pos_group = map_position_group(pos)
                nat = (ath.get("citizenshipCountry") or {}).get("abbreviation") or ath.get("citizenship")
                espn_headshot = (ath.get("headshot") or {}).get("href")
                espn_photo_src = "espn_cutout" if espn_headshot else None

                cur.execute(
                    """
                    INSERT INTO players (
                        player_id, espn_id, canonical_name, display_name, short_name,
                        normalized_name, current_team_id, current_league_code, position,
                        position_group, nationality, age, height_cm, jersey, cutout_url, photo_source
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (player_id) DO UPDATE SET
                        current_team_id = CASE WHEN %s >= %s THEN EXCLUDED.current_team_id ELSE players.current_team_id END,
                        current_league_code = CASE WHEN %s >= %s THEN EXCLUDED.current_league_code ELSE players.current_league_code END,
                        position = COALESCE(EXCLUDED.position, players.position),
                        position_group = COALESCE(EXCLUDED.position_group, players.position_group),
                        age = COALESCE(EXCLUDED.age, players.age),
                        jersey = COALESCE(EXCLUDED.jersey, players.jersey),
                        cutout_url = COALESCE(players.cutout_url, EXCLUDED.cutout_url),
                        photo_source = COALESCE(players.photo_source, EXCLUDED.photo_source),
                        updated_at = NOW()
                    """,
                    (
                        player_id, espn_pid, full_name, display_name, short_name,
                        normalize_name(full_name), team["team_id"], team["league_code"],
                        pos, pos_group, nat, ath.get("age"), ath.get("height"), ath.get("jersey"),
                        espn_headshot, espn_photo_src,
                        season, latest_season - 1, season, latest_season - 1,
                    ),
                )

                for alias in generate_aliases(full_name, display_name, short_name):
                    cur.execute(
                        """
                        INSERT INTO player_aliases (alias_normalized, alias_raw, player_id, is_primary)
                        VALUES (%s, %s, %s, %s)
                        ON CONFLICT (alias_normalized, player_id) DO NOTHING
                        """,
                        (normalize_name(alias), alias, player_id, alias == full_name),
                    )

                st = parse_espn_stats(ath)
                apps = int(st.get("appearances", 0) or 0)
                subs = int(st.get("subIns", 0) or 0)
                starts = max(0, apps - subs)
                if apps == 0 and st.get("totalGoals", 0) == 0 and st.get("totalShots", 0) == 0:
                    if season < latest_season:
                        continue

                cur.execute(
                    """
                    INSERT INTO player_season_stats (
                        player_id, season, league_code, team_id,
                        appearances, starts, sub_ins, minutes, minutes_estimated,
                        goals, assists, shots, shots_on_target,
                        fouls_committed, fouls_suffered, yellow_cards, red_cards,
                        offsides, saves, shots_faced, goals_conceded
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (player_id, season, team_id) DO UPDATE SET
                        appearances = EXCLUDED.appearances, starts = EXCLUDED.starts,
                        sub_ins = EXCLUDED.sub_ins, goals = EXCLUDED.goals,
                        assists = EXCLUDED.assists, shots = EXCLUDED.shots,
                        shots_on_target = EXCLUDED.shots_on_target,
                        fouls_committed = EXCLUDED.fouls_committed,
                        fouls_suffered = EXCLUDED.fouls_suffered,
                        yellow_cards = EXCLUDED.yellow_cards, red_cards = EXCLUDED.red_cards,
                        offsides = EXCLUDED.offsides, saves = EXCLUDED.saves,
                        shots_faced = EXCLUDED.shots_faced, goals_conceded = EXCLUDED.goals_conceded
                    """,
                    (
                        player_id, season, team["league_code"], team["team_id"],
                        apps, starts, subs, 0, True,
                        int(st.get("totalGoals", 0) or 0),
                        int(st.get("goalAssists", 0) or 0),
                        int(st.get("totalShots", 0) or 0),
                        int(st.get("shotsOnTarget", 0) or 0),
                        int(st.get("foulsCommitted", 0) or 0),
                        int(st.get("foulsSuffered", 0) or 0),
                        int(st.get("yellowCards", 0) or 0),
                        int(st.get("redCards", 0) or 0),
                        int(st.get("offsides", 0) or 0),
                        int(st.get("saves", 0) or 0),
                        int(st.get("shotsFaced", 0) or 0),
                        int(st.get("goalsConceded", 0) or 0),
                    ),
                )
    conn.commit()


def _fetch_team_schedule(task: tuple[dict[str, str], int]) -> tuple[dict[str, str], int, list[dict[str, Any]]]:
    team, season = task
    url = f"https://site.api.espn.com/apis/site/v2/sports/soccer/{team['slug']}/teams/{team['espn_id']}/schedule"
    data = fetch_json(url, params={"season": season}, timeout=12)
    return team, season, (data or {}).get("events") or []


def collect_team_matches(
    conn: psycopg.Connection, teams_by_league: dict[str, list[dict[str, str]]], seasons: list[int]
) -> None:
    tasks = [
        (team, season)
        for league_teams in teams_by_league.values()
        for team in league_teams
        for season in seasons
    ]
    print(f"Fetching {len(tasks)} team-season schedules...")

    with conn.cursor() as cur:
        with ThreadPoolExecutor(max_workers=12) as pool:
            futures = [pool.submit(_fetch_team_schedule, t) for t in tasks]
            for idx, fut in enumerate(as_completed(futures), 1):
                team, season, events = fut.result()
                for ev in events:
                    eid = str(ev.get("id") or "")
                    comps = ev.get("competitions") or []
                    if not eid or not comps:
                        continue
                    comp = comps[0]
                    competitors = comp.get("competitors") or []
                    if len(competitors) != 2:
                        continue

                    home = next((c for c in competitors if c.get("homeAway") == "home"), competitors[0])
                    away = next((c for c in competitors if c.get("homeAway") == "away"), competitors[1])
                    h_score = home.get("score", {}).get("value") if isinstance(home.get("score"), dict) else None
                    a_score = away.get("score", {}).get("value") if isinstance(away.get("score"), dict) else None

                    cur.execute(
                        """
                        INSERT INTO team_matches (
                            match_id, espn_event_id, season, league_code, match_date,
                            home_team_id, away_team_id, home_score, away_score, completed, venue
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                        ON CONFLICT (espn_event_id) DO UPDATE SET
                            home_score = EXCLUDED.home_score,
                            away_score = EXCLUDED.away_score,
                            completed = EXCLUDED.completed
                        """,
                        (
                            f"espn_m_{eid}", eid, season, team["league_code"], ev.get("date"),
                            f"espn_t_{home.get('id')}", f"espn_t_{away.get('id')}",
                            int(h_score) if h_score is not None else None,
                            int(a_score) if a_score is not None else None,
                            bool((comp.get("status") or {}).get("type", {}).get("completed")),
                            (comp.get("venue") or {}).get("fullName"),
                        ),
                    )
                if idx % 100 == 0 or idx == len(futures):
                    print(f"  Schedules fetched: {idx}/{len(futures)}")
    conn.commit()


def enrich_epl_with_fpl(conn: psycopg.Connection, seasons: list[int]) -> None:
    print("Enriching EPL players with FPL live + historical Vaastav xG/xA & cutouts...")
    with conn.cursor() as cur:
        epl_players = cur.execute(
            """
            SELECT p.player_id, p.normalized_name
            FROM players p
            WHERE p.current_league_code = 'EPL'
               OR p.player_id IN (SELECT DISTINCT player_id FROM player_season_stats WHERE league_code = 'EPL')
            """
        ).fetchall()
        norm_to_pid = {r["normalized_name"]: r["player_id"] for r in epl_players}
        norm_choices = list(norm_to_pid.keys())

        alias_rows = cur.execute(
            """
            SELECT pa.alias_normalized, pa.player_id
            FROM player_aliases pa
            JOIN players p ON p.player_id = pa.player_id
            WHERE p.current_league_code = 'EPL'
               OR p.player_id IN (SELECT DISTINCT player_id FROM player_season_stats WHERE league_code = 'EPL')
            """
        ).fetchall()
        alias_map = {r["alias_normalized"]: r["player_id"] for r in alias_rows}

        def match_epl_player(full_name: str) -> str | None:
            norm = normalize_name(full_name)
            if norm in norm_to_pid:
                return norm_to_pid[norm]
            if norm in alias_map:
                return alias_map[norm]
            best = process.extractOne(norm, norm_choices, scorer=fuzz.token_sort_ratio)
            if best and best[1] >= 84:
                return norm_to_pid[best[0]]
            return None

        def apply_records(season: int, records: list[dict[str, Any]], is_live: bool = False) -> int:
            matched = 0
            for rec in records:
                fname = f"{rec.get('first_name', '')} {rec.get('second_name', '')}".strip()
                pid = match_epl_player(fname)
                if not pid and rec.get("web_name"):
                    pid = match_epl_player(str(rec["web_name"]))
                if not pid:
                    continue

                matched += 1
                code = rec.get("code")
                if code:
                    try:
                        code_int = int(code)
                        cutout = f"https://resources.premierleague.com/premierleague25/photos/players/110x140/{code_int}.png"
                        cur.execute(
                            """
                            UPDATE players
                            SET fpl_code = COALESCE(fpl_code, %s),
                                cutout_url = CASE WHEN %s OR cutout_url IS NULL THEN %s ELSE cutout_url END,
                                photo_source = CASE WHEN %s OR photo_source IS NULL THEN 'fpl_cdn' ELSE photo_source END
                            WHERE player_id = %s
                            """,
                            (code_int, is_live, cutout, is_live, pid),
                        )
                    except (TypeError, ValueError):
                        pass

                mins = int(float(rec.get("minutes", 0) or 0))
                cur.execute(
                    """
                    UPDATE player_season_stats
                    SET minutes = CASE WHEN %s > 0 THEN %s ELSE minutes END,
                        minutes_estimated = CASE WHEN %s > 0 THEN FALSE ELSE minutes_estimated END,
                        xg = %s, xa = %s, xgi = %s, xg_conceded = %s,
                        clean_sheets = %s, ict_index = %s,
                        creativity = %s, threat = %s, influence = %s
                    WHERE player_id = %s AND season = %s AND league_code = 'EPL'
                    """,
                    (
                        mins, mins, mins,
                        round(float(rec.get("expected_goals", 0) or 0), 2),
                        round(float(rec.get("expected_assists", 0) or 0), 2),
                        round(float(rec.get("expected_goal_involvements", 0) or 0), 2),
                        round(float(rec.get("expected_goals_conceded", 0) or 0), 2),
                        int(float(rec.get("clean_sheets", 0) or 0)),
                        round(float(rec.get("ict_index", 0) or 0), 1),
                        round(float(rec.get("creativity", 0) or 0), 1),
                        round(float(rec.get("threat", 0) or 0), 1),
                        round(float(rec.get("influence", 0) or 0), 1),
                        pid, season,
                    ),
                )
            return matched

        if 2026 in seasons:
            live_fpl = fetch_json("https://fantasy.premierleague.com/api/bootstrap-static/")
            if live_fpl and live_fpl.get("elements"):
                cnt = apply_records(2026, live_fpl["elements"], is_live=True)
                print(f"  Live FPL 2026 matched: {cnt} players")

        for season in seasons:
            slug = VAASTAV_SEASONS.get(season)
            if not slug:
                continue
            url = f"https://raw.githubusercontent.com/vaastav/Fantasy-Premier-League/master/data/{slug}/players_raw.csv"
            try:
                df = pd.read_csv(url)
                cnt = apply_records(season, df.to_dict(orient="records"), is_live=False)
                print(f"  Vaastav FPL {slug} matched: {cnt} players")
            except Exception as exc:
                print(f"  Vaastav FPL {slug} skipped ({exc})")
    conn.commit()


def enrich_top_non_epl_cutouts(
    conn: psycopg.Connection, limit: int = 100, league_codes: list[str] | None = None
) -> None:
    if limit <= 0:
        return
    target_leagues = tuple(
        lc for lc in (league_codes or list(LEAGUES.keys())) if lc != "EPL"
    )
    if not target_leagues:
        return
    with conn.cursor() as cur:
        candidates = cur.execute(
            """
            SELECT p.player_id, p.canonical_name, t.name AS team_name
            FROM players p
            JOIN player_career_summary pcs ON pcs.player_id = p.player_id
            LEFT JOIN teams t ON t.team_id = p.current_team_id
            WHERE p.cutout_url IS NULL
              AND p.current_league_code = ANY(%s)
            ORDER BY (pcs.total_goals * 3 + pcs.total_assists * 2 + pcs.total_appearances) DESC
            LIMIT %s
            """,
            (list(target_leagues), limit),
        ).fetchall()

        print(f"Fetching cutouts for top {len(candidates)} players in {target_leagues}...")
        updated = 0
        for row in candidates:
            url = None
            src = None
            data = fetch_json(
                "https://www.thesportsdb.com/api/v1/json/123/searchplayers.php",
                params={"p": row["canonical_name"]},
                timeout=12,
            )
            pls = (data or {}).get("player") or []
            if pls:
                best = pls[0]
                team_low = (row["team_name"] or "").lower()
                for p in pls:
                    if p.get("strSport") == "Soccer" and team_low and team_low in (p.get("strTeam") or "").lower():
                        best = p
                        break
                url = best.get("strCutout") or best.get("strThumb")
                src = "thesportsdb_cutout" if best.get("strCutout") else ("thesportsdb_thumb" if best.get("strThumb") else None)

            if not url:
                slug = row["canonical_name"].replace(" ", "_")
                wiki = fetch_json(
                    f"https://en.wikipedia.org/api/rest_v1/page/summary/{slug}",
                    timeout=8,
                )
                if wiki and wiki.get("type") == "standard" and "footballer" in (wiki.get("description") or "").lower():
                    thumb = (wiki.get("thumbnail") or {}).get("source")
                    if thumb:
                        url = thumb
                        src = "wikimedia_thumb"

            if url:
                cur.execute(
                    "UPDATE players SET cutout_url = %s, photo_source = %s WHERE player_id = %s",
                    (url, src, row["player_id"]),
                )
                updated += 1
            time.sleep(0.35)
    conn.commit()
    print(f"  Cutouts populated: {updated}/{len(candidates)}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Collect Multi-League Football Data into PostgreSQL")
    parser.add_argument("--leagues", nargs="+", default=list(LEAGUES.keys()))
    parser.add_argument("--seasons", nargs="+", type=int, default=DEFAULT_SEASONS)
    parser.add_argument("--non-epl-cutouts", type=int, default=100)
    args = parser.parse_args()

    t0 = time.time()
    apply_migrations()
    with get_conn() as conn:
        teams_by_league = collect_teams_and_standings(conn, args.seasons, args.leagues)
        collect_players_and_stats(conn, teams_by_league, args.seasons)
        collect_team_matches(conn, teams_by_league, args.seasons)
        if "EPL" in args.leagues:
            enrich_epl_with_fpl(conn, args.seasons)
        print("Computing refined metrics & career rollups...")
        compute_refined_stats(conn)
        enrich_top_non_epl_cutouts(conn, limit=args.non_epl_cutouts, league_codes=args.leagues)

        with conn.cursor() as cur:
            counts = {
                "leagues": cur.execute("SELECT COUNT(*) AS c FROM leagues").fetchone()["c"],
                "teams": cur.execute("SELECT COUNT(*) AS c FROM teams").fetchone()["c"],
                "players": cur.execute("SELECT COUNT(*) AS c FROM players").fetchone()["c"],
                "season_rows": cur.execute("SELECT COUNT(*) AS c FROM player_season_stats").fetchone()["c"],
                "matches": cur.execute("SELECT COUNT(*) AS c FROM team_matches").fetchone()["c"],
                "cutouts": cur.execute("SELECT COUNT(*) AS c FROM players WHERE cutout_url IS NOT NULL").fetchone()["c"],
            }
            cur.execute(
                """
                INSERT INTO ingestion_runs (
                    seasons_json, leagues_count, teams_count, players_count, season_stat_rows, matches_count
                ) VALUES (%s::jsonb, %s, %s, %s, %s, %s)
                """,
                (
                    json.dumps(args.seasons),
                    counts["leagues"], counts["teams"], counts["players"],
                    counts["season_rows"], counts["matches"],
                ),
            )
        conn.commit()

    print(f"\nDONE in {round(time.time() - t0, 1)}s -> PostgreSQL")
    print(json.dumps(counts, indent=2))


if __name__ == "__main__":
    main()
