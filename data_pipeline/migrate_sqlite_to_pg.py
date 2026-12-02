"""Fast one-time loader from an existing SQLite football_repo.db into PostgreSQL."""

from __future__ import annotations

import argparse
from pathlib import Path
import sqlite3

from db import apply_migrations, get_conn
from normalize import compute_refined_stats

DEFAULT_SQLITE = Path(r"C:\Users\kathe\.gemini\antigravity\scratch\match-memory\data\football_repo.db")


def migrate(sqlite_path: Path) -> None:
    if not sqlite_path.exists():
        raise FileNotFoundError(f"SQLite file not found: {sqlite_path}")

    apply_migrations()
    sconn = sqlite3.connect(str(sqlite_path))
    sconn.row_factory = sqlite3.Row

    with get_conn() as pconn, pconn.cursor() as pcur:
        # 1. Leagues
        leagues = sconn.execute("SELECT * FROM leagues").fetchall()
        pcur.executemany(
            """
            INSERT INTO leagues (league_code, espn_slug, name, country)
            VALUES (%s, %s, %s, %s)
            ON CONFLICT (league_code) DO UPDATE SET
                espn_slug = EXCLUDED.espn_slug, name = EXCLUDED.name, country = EXCLUDED.country
            """,
            [(r["league_code"], r["espn_slug"], r["name"], r["country"]) for r in leagues],
        )

        # 2. Teams
        teams = sconn.execute("SELECT * FROM teams").fetchall()
        pcur.executemany(
            """
            INSERT INTO teams (
                team_id, espn_id, league_code, name, short_name,
                abbreviation, color, logo_url, logo_dark_url
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (team_id) DO UPDATE SET
                name = EXCLUDED.name, short_name = EXCLUDED.short_name,
                logo_url = EXCLUDED.logo_url, logo_dark_url = EXCLUDED.logo_dark_url
            """,
            [
                (
                    r["team_id"], r["espn_id"], r["league_code"], r["name"],
                    r["short_name"], r["abbreviation"], r["color"],
                    r["logo_url"], r["logo_dark_url"],
                )
                for r in teams
            ],
        )

        # 3. Team Season Stats
        tss = sconn.execute("SELECT * FROM team_season_stats").fetchall()
        pcur.executemany(
            """
            INSERT INTO team_season_stats (
                team_id, season, league_code, rank, games_played,
                wins, draws, losses, goals_for, goals_against, goal_diff, points, recent_form
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (team_id, season) DO UPDATE SET
                rank = EXCLUDED.rank, points = EXCLUDED.points, recent_form = EXCLUDED.recent_form
            """,
            [
                (
                    r["team_id"], r["season"], r["league_code"], r["rank"], r["games_played"],
                    r["wins"], r["draws"], r["losses"], r["goals_for"], r["goals_against"],
                    r["goal_diff"], r["points"], r["recent_form"],
                )
                for r in tss
            ],
        )

        # 4. Team Matches
        matches = sconn.execute("SELECT * FROM team_matches").fetchall()
        pcur.executemany(
            """
            INSERT INTO team_matches (
                match_id, espn_event_id, season, league_code, match_date,
                home_team_id, away_team_id, home_score, away_score, completed, venue
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (espn_event_id) DO NOTHING
            """,
            [
                (
                    r["match_id"], r["espn_event_id"], r["season"], r["league_code"],
                    r["match_date"], r["home_team_id"], r["away_team_id"],
                    r["home_score"], r["away_score"], bool(r["completed"]), r["venue"],
                )
                for r in matches
            ],
        )

        # 5. Players
        players = sconn.execute("SELECT * FROM players").fetchall()
        pcur.executemany(
            """
            INSERT INTO players (
                player_id, espn_id, fpl_code, canonical_name, display_name, short_name,
                normalized_name, current_team_id, current_league_code, position,
                position_group, nationality, age, height_cm, jersey, cutout_url, photo_source
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (player_id) DO UPDATE SET
                fpl_code = EXCLUDED.fpl_code, cutout_url = EXCLUDED.cutout_url,
                photo_source = EXCLUDED.photo_source, current_team_id = EXCLUDED.current_team_id
            """,
            [
                (
                    r["player_id"], r["espn_id"], r["fpl_code"], r["canonical_name"],
                    r["display_name"], r["short_name"], r["normalized_name"],
                    r["current_team_id"], r["current_league_code"], r["position"],
                    r["position_group"], r["nationality"], r["age"], r["height_cm"],
                    r["jersey"],
                    (
                        f"https://resources.premierleague.com/premierleague25/photos/players/110x140/{r['fpl_code']}.png"
                        if r["photo_source"] == "fpl_cdn" and r["fpl_code"]
                        else r["cutout_url"]
                    ),
                    r["photo_source"],
                )
                for r in players
            ],
        )

        # 6. Aliases
        aliases = sconn.execute("SELECT * FROM player_aliases").fetchall()
        pcur.executemany(
            """
            INSERT INTO player_aliases (alias_normalized, alias_raw, player_id, is_primary)
            VALUES (%s, %s, %s, %s)
            ON CONFLICT (alias_normalized, player_id) DO NOTHING
            """,
            [
                (r["alias_normalized"], r["alias_raw"], r["player_id"], bool(r["is_primary"]))
                for r in aliases
            ],
        )

        # 7. Player Season Stats
        pss = sconn.execute("SELECT * FROM player_season_stats").fetchall()
        pcur.executemany(
            """
            INSERT INTO player_season_stats (
                player_id, season, league_code, team_id,
                appearances, starts, sub_ins, minutes, minutes_estimated,
                goals, assists, shots, shots_on_target,
                fouls_committed, fouls_suffered, yellow_cards, red_cards,
                offsides, saves, shots_faced, goals_conceded, clean_sheets,
                xg, xa, xgi, xg_conceded, ict_index, creativity, threat, influence
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (player_id, season, team_id) DO UPDATE SET
                appearances = EXCLUDED.appearances, minutes = EXCLUDED.minutes,
                goals = EXCLUDED.goals, assists = EXCLUDED.assists,
                xg = EXCLUDED.xg, xa = EXCLUDED.xa
            """,
            [
                (
                    r["player_id"], r["season"], r["league_code"], r["team_id"],
                    r["appearances"], r["starts"], r["sub_ins"], r["minutes"],
                    bool(r["minutes_estimated"]), r["goals"], r["assists"],
                    r["shots"], r["shots_on_target"], r["fouls_committed"],
                    r["fouls_suffered"], r["yellow_cards"], r["red_cards"],
                    r["offsides"], r["saves"], r["shots_faced"], r["goals_conceded"],
                    r["clean_sheets"], r["xg"], r["xa"], r["xgi"], r["xg_conceded"],
                    r["ict_index"], r["creativity"], r["threat"], r["influence"],
                )
                for r in pss
            ],
        )
        pconn.commit()
        compute_refined_stats(pconn)

    sconn.close()
    print(f"Migrated SQLite -> PostgreSQL cleanly from {sqlite_path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--sqlite", type=Path, default=DEFAULT_SQLITE)
    args = parser.parse_args()
    migrate(args.sqlite)
