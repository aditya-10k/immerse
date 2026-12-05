"""FastAPI backend serving verified Top-5-League stats & visual card payloads from PostgreSQL."""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import hmac
import os
from pathlib import Path
import sys
import time
from typing import Any
from urllib.parse import quote, urlencode, urlparse

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response, StreamingResponse
import httpx
from pydantic import BaseModel

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR / "data_pipeline"))
sys.path.insert(0, str(ROOT_DIR / "backend"))

from db import get_conn  # noqa: E402
from normalize import normalize_name  # noqa: E402
import live_engine  # noqa: E402

MEDIA_CACHE_DIR = Path(os.getenv("MEDIA_CACHE_DIR", str(ROOT_DIR / "data" / "media_cache")))
MEDIA_CACHE_DIR.mkdir(parents=True, exist_ok=True)

ALLOWED_MEDIA_HOSTS = {
    "resources.premierleague.com",
    "r2.thesportsdb.com",
    "www.thesportsdb.com",
    "a.espncdn.com",
    "upload.wikimedia.org",
    "thumb.wikimedia.org",
}

CLUB_MANAGERS = {
    "Arsenal": "Mikel Arteta",
    "Manchester City": "Pep Guardiola",
    "Liverpool": "Arne Slot",
    "Chelsea": "Enzo Maresca",
    "Manchester United": "Ruben Amorim",
    "Tottenham Hotspur": "Ange Postecoglou",
    "Newcastle United": "Eddie Howe",
    "Aston Villa": "Unai Emery",
    "Real Madrid": "Carlo Ancelotti",
    "Barcelona": "Hansi Flick",
    "Atlético Madrid": "Diego Simeone",
    "Bayern Munich": "Vincent Kompany",
    "Borussia Dortmund": "Nuri Sahin",
    "Bayer Leverkusen": "Carles Martínez Novell",
    "RB Leipzig": "Martín Demichelis",
    "AS Roma": "Gian Piero Gasperini",
    "Monza": "Ivan Jurić",
    "Paris Saint-Germain": "Luis Enrique",
    "Internazionale": "Simone Inzaghi",
    "AC Milan": "Paulo Fonseca",
    "Juventus": "Thiago Motta",
    "Napoli": "Antonio Conte",
    "Inter Miami CF": "Javier Mascherano",
    "LAFC": "Steve Cherundolo",
    "Los Angeles Galaxy": "Greg Vanney",
    "Al Nassr": "Stefano Pioli",
    "Al Hilal": "Jorge Jesus",
    "Al Ittihad": "Laurent Blanc",
    "Al Ahli": "Matthias Jaissle",
}

_FPL_INJURY_CACHE: dict[str, Any] = {"ts": 0.0, "by_code": {}}


def get_fpl_injury_map() -> dict[int, dict[str, Any]]:
    now = time.time()
    if now - _FPL_INJURY_CACHE["ts"] < 900 and _FPL_INJURY_CACHE["by_code"]:
        return _FPL_INJURY_CACHE["by_code"]
    try:
        resp = httpx.get("https://fantasy.premierleague.com/api/bootstrap-static/", timeout=6.0)
        if resp.status_code == 200:
            els = resp.json().get("elements", [])
            mapping = {
                int(el["code"]): {
                    "status": el.get("status"),
                    "news": el.get("news") or "",
                    "chance_next_round": el.get("chance_of_playing_next_round"),
                }
                for el in els
                if el.get("code")
            }
            _FPL_INJURY_CACHE["ts"] = now
            _FPL_INJURY_CACHE["by_code"] = mapping
            return mapping
    except Exception:
        pass
    return _FPL_INJURY_CACHE["by_code"]

app = FastAPI(title="Immerse Broadcast Intelligence API", version="0.1.0")

_allowed_origins = [o.strip() for o in os.getenv("ALLOWED_ORIGINS", "*").split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_allowed_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)


def proxied_media_url(raw_url: str | None) -> str | None:
    if not raw_url:
        return None
    return f"/api/media/proxy?url={quote(raw_url, safe='')}"


@app.get("/api/health")
def health() -> dict[str, Any]:
    with get_conn() as conn, conn.cursor() as cur:
        players = cur.execute("SELECT COUNT(*) AS c FROM players").fetchone()["c"]
        teams = cur.execute("SELECT COUNT(*) AS c FROM teams").fetchone()["c"]
        matches = cur.execute("SELECT COUNT(*) AS c FROM team_matches").fetchone()["c"]
    return {"status": "ok", "players": players, "teams": teams, "matches": matches}


@app.get("/api/media/proxy")
async def proxy_media(url: str = Query(..., min_length=10)) -> Response:
    parsed = urlparse(url)
    if parsed.scheme != "https" or parsed.hostname not in ALLOWED_MEDIA_HOSTS:
        raise HTTPException(status_code=400, detail="Disallowed media host")

    key = hashlib.sha256(url.encode("utf-8")).hexdigest()[:24]
    ext = ".png" if url.lower().endswith(".png") else ".jpg"
    cache_file = MEDIA_CACHE_DIR / f"{key}{ext}"
    if cache_file.exists() and cache_file.stat().st_size > 200:
        media_type = "image/png" if ext == ".png" else "image/jpeg"
        return FileResponse(cache_file, media_type=media_type, headers={"Cache-Control": "public, max-age=86400"})

    is_wiki = "wikimedia.org" in (parsed.hostname or "")
    headers = (
        {"User-Agent": "ImmerseSportsBot/1.0 (https://github.com/immerse-demo; immerse@example.org) httpx/0.28"}
        if is_wiki
        else {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36"
            ),
            "Referer": "https://fantasy.premierleague.com/" if "premierleague.com" in (parsed.hostname or "") else "https://www.espn.com/",
        }
    )
    try:
        async with httpx.AsyncClient(timeout=15.0, follow_redirects=True) as client:
            resp = await client.get(url, headers=headers)
            if resp.status_code >= 400 or len(resp.content) < 100:
                raise HTTPException(status_code=404, detail="Media unavailable")
            cache_file.write_bytes(resp.content)
            ctype = resp.headers.get("content-type", "image/png")
            return Response(
                content=resp.content,
                media_type=ctype,
                headers={"Cache-Control": "public, max-age=86400"},
            )
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Media fetch error: {type(exc).__name__}: {exc}") from exc


@app.get("/api/players/search")
def search_players(
    q: str = Query("", max_length=60),
    league: str | None = Query(None),
    limit: int = Query(12, ge=1, le=30),
) -> list[dict[str, Any]]:
    norm = normalize_name(q)
    with get_conn() as conn, conn.cursor() as cur:
        where_clauses = ["1=1"]
        params: list[Any] = []
        if norm:
            where_clauses.append("(p.normalized_name LIKE %s OR EXISTS (SELECT 1 FROM player_aliases pa WHERE pa.player_id = p.player_id AND pa.alias_normalized LIKE %s))")
            params.extend([f"%{norm}%", f"%{norm}%"])
        if league:
            where_clauses.append("p.current_league_code = %s")
            params.append(league)

        sql = f"""
            SELECT p.player_id, p.canonical_name, p.display_name, p.position, p.position_group,
                   p.jersey, p.cutout_url, p.current_league_code AS league_code,
                   t.team_id, t.name AS team_name, t.short_name AS team_short, t.logo_dark_url AS team_logo,
                   COALESCE(pcs.total_goals, 0) AS total_goals,
                   COALESCE(pcs.total_assists, 0) AS total_assists,
                   COALESCE(pcs.total_appearances, 0) AS total_appearances
            FROM players p
            LEFT JOIN teams t ON t.team_id = p.current_team_id
            LEFT JOIN player_career_summary pcs ON pcs.player_id = p.player_id
            WHERE {' AND '.join(where_clauses)}
            ORDER BY (COALESCE(pcs.total_goals, 0) * 3 + COALESCE(pcs.total_assists, 0) * 2 + COALESCE(pcs.total_appearances, 0)) DESC
            LIMIT %s
        """
        params.append(limit)
        rows = cur.execute(sql, params).fetchall()
        for r in rows:
            r["cutout_proxy"] = proxied_media_url(r["cutout_url"])
            r["team_logo_proxy"] = proxied_media_url(r["team_logo"])
        return rows


@app.get("/api/teams/search")
def search_teams(q: str = Query("", max_length=60), limit: int = Query(16, ge=1, le=40)) -> list[dict[str, Any]]:
    norm = f"%{q.strip().lower()}%"
    with get_conn() as conn, conn.cursor() as cur:
        rows = cur.execute(
            """
            SELECT t.team_id, t.name, t.short_name, t.abbreviation, t.league_code,
                   t.color, t.logo_url, t.logo_dark_url,
                   tss.rank, tss.points
            FROM teams t
            LEFT JOIN team_season_stats tss ON tss.team_id = t.team_id AND tss.season = 2025
            WHERE LOWER(t.name) LIKE %s OR LOWER(COALESCE(t.short_name, '')) LIKE %s
            ORDER BY COALESCE(tss.points, 0) DESC, t.name ASC
            LIMIT %s
            """,
            (norm, norm, limit),
        ).fetchall()
        for r in rows:
            r["logo_proxy"] = proxied_media_url(r["logo_dark_url"] or r["logo_url"])
        return rows


def _resolve_player(cur: Any, query: str) -> dict[str, Any] | None:
    norm = normalize_name(query)
    row = cur.execute(
        """
        SELECT p.*, t.name AS team_name, t.short_name AS team_short,
               t.abbreviation AS team_abbr, t.color AS team_color,
               t.logo_url AS team_logo, t.logo_dark_url AS team_logo_dark,
               l.name AS league_name
        FROM players p
        LEFT JOIN teams t ON t.team_id = p.current_team_id
        LEFT JOIN leagues l ON l.league_code = p.current_league_code
        LEFT JOIN player_career_summary pcs ON pcs.player_id = p.player_id
        WHERE p.player_id = %s OR p.normalized_name = %s OR p.normalized_name LIKE %s
        ORDER BY (p.normalized_name = %s) DESC, COALESCE(pcs.total_goals, 0) DESC, COALESCE(pcs.total_appearances, 0) DESC
        LIMIT 1
        """,
        (query, norm, f"%{norm}%", norm),
    ).fetchone()
    if row:
        row["cutout_proxy"] = proxied_media_url(row["cutout_url"])
        row["team_logo_proxy"] = proxied_media_url(row["team_logo_dark"] or row["team_logo"])
        row["team_logo_light_proxy"] = proxied_media_url(row["team_logo"] or row["team_logo_dark"])
    return row


def _resolve_team(cur: Any, query: str) -> dict[str, Any] | None:
    ql = query.strip().lower()
    row = cur.execute(
        """
        SELECT t.*, l.name AS league_name
        FROM teams t
        JOIN leagues l ON l.league_code = t.league_code
        WHERE t.team_id = %s OR LOWER(t.name) = %s OR LOWER(t.name) LIKE %s
        ORDER BY (LOWER(t.name) = %s) DESC
        LIMIT 1
        """,
        (query, ql, f"%{ql}%", ql),
    ).fetchone()
    if row:
        row["logo_proxy"] = proxied_media_url(row["logo_dark_url"] or row["logo_url"])
        row["logo_light_proxy"] = proxied_media_url(row["logo_url"] or row["logo_dark_url"])
    return row


def _fetch_player_seasons(cur: Any, player_id: str) -> list[dict[str, Any]]:
    return cur.execute(
        """
        SELECT pss.*, t.short_name AS club_short, t.abbreviation AS club_abbr,
               l.name AS league_name
        FROM player_season_stats pss
        JOIN teams t ON t.team_id = pss.team_id
        JOIN leagues l ON l.league_code = pss.league_code
        WHERE pss.player_id = %s AND pss.appearances > 0
        ORDER BY pss.season ASC, pss.appearances DESC
        """,
        (player_id,),
    ).fetchall()


@app.get("/api/cards/showcase")
def cards_showcase(
    player1: str = Query("Erling Haaland"),
    player2: str = Query("Mohamed Salah"),
    team1: str = Query("Arsenal"),
    team2: str = Query("Manchester City"),
    season: int = Query(2025, ge=2022, le=2026),
) -> dict[str, Any]:
    """Build real Postgres-backed payloads for all 6 Supplementary Broadcast Card archetypes."""
    with get_conn() as conn, conn.cursor() as cur:
        p1 = _resolve_player(cur, player1)
        p2 = _resolve_player(cur, player2)
        t1 = _resolve_team(cur, team1)
        t2 = _resolve_team(cur, team2)
        if not p1 or not p2 or not t1 or not t2:
            raise HTTPException(status_code=404, detail="Could not resolve requested players or teams")

        p1_seasons = _fetch_player_seasons(cur, p1["player_id"])
        p2_seasons = _fetch_player_seasons(cur, p2["player_id"])

        def pick_season_row(rows: list[dict[str, Any]]) -> dict[str, Any] | None:
            exact = [r for r in rows if r["season"] == season]
            if exact:
                return max(exact, key=lambda r: r["appearances"])
            return rows[-1] if rows else None

        p1_cur = pick_season_row(p1_seasons)
        p2_cur = pick_season_row(p2_seasons)
        p1_career = cur.execute(
            "SELECT * FROM player_career_summary WHERE player_id = %s", (p1["player_id"],)
        ).fetchone()
        p2_career = cur.execute(
            "SELECT * FROM player_career_summary WHERE player_id = %s", (p2["player_id"],)
        ).fetchone()

        # Club season stats (fallback to 2025 if 2026 empty)
        def get_club_season(tid: str) -> dict[str, Any] | None:
            row = cur.execute(
                "SELECT * FROM team_season_stats WHERE team_id = %s AND season = %s",
                (tid, season),
            ).fetchone()
            if not row:
                row = cur.execute(
                    "SELECT * FROM team_season_stats WHERE team_id = %s ORDER BY season DESC LIMIT 1",
                    (tid,),
                ).fetchone()
            return row

        t1_stats = get_club_season(t1["team_id"])
        t2_stats = get_club_season(t2["team_id"])

        h2h = cur.execute(
            """
            SELECT m.match_date, m.season, m.home_score, m.away_score, m.venue,
                   ht.short_name AS home_short, ht.team_id AS home_id,
                   at.short_name AS away_short, at.team_id AS away_id
            FROM team_matches m
            JOIN teams ht ON ht.team_id = m.home_team_id
            JOIN teams at ON at.team_id = m.away_team_id
            WHERE m.completed = TRUE
              AND ((m.home_team_id = %s AND m.away_team_id = %s)
                OR (m.home_team_id = %s AND m.away_team_id = %s))
            ORDER BY m.match_date DESC
            LIMIT 5
            """,
            (t1["team_id"], t2["team_id"], t2["team_id"], t1["team_id"]),
        ).fetchall()

        # Find a physical/discipline leader on t1/t2 for Card 4 if p1 has few fouls/cards
        phys_player = cur.execute(
            """
            SELECT p.*, t.short_name AS team_short, t.logo_url AS team_logo, t.logo_dark_url AS team_logo_dark,
                   pss.season, pss.appearances, pss.minutes, pss.fouls_committed,
                   pss.fouls_suffered, pss.yellow_cards, pss.red_cards, pss.offsides,
                   pss.shots, pss.goals
            FROM player_season_stats pss
            JOIN players p ON p.player_id = pss.player_id
            JOIN teams t ON t.team_id = pss.team_id
            WHERE pss.season = %s AND pss.team_id IN (%s, %s) AND pss.appearances >= 5
            ORDER BY (pss.fouls_suffered + pss.fouls_committed + pss.yellow_cards * 4) DESC
            LIMIT 1
            """,
            (season, t1["team_id"], t2["team_id"]),
        ).fetchone()
        if phys_player:
            phys_player["cutout_proxy"] = proxied_media_url(phys_player["cutout_url"])
            phys_player["team_logo_proxy"] = proxied_media_url(phys_player["team_logo_dark"] or phys_player["team_logo"])
            phys_player["team_logo_light_proxy"] = proxied_media_url(phys_player["team_logo"] or phys_player["team_logo_dark"])

        # Red-card / high-foul risk player from either club (prefers anyone with red_cards > 0 or highest fouls)
        red_player = cur.execute(
            """
            SELECT p.*, t.short_name AS team_short, t.logo_url AS team_logo, t.logo_dark_url AS team_logo_dark,
                   pss.season, pss.appearances, pss.minutes, pss.fouls_committed,
                   pss.fouls_suffered, pss.yellow_cards, pss.red_cards, pss.offsides
            FROM player_season_stats pss
            JOIN players p ON p.player_id = pss.player_id
            JOIN teams t ON t.team_id = pss.team_id
            WHERE pss.season = %s AND pss.team_id IN (%s, %s) AND pss.appearances >= 3
            ORDER BY pss.red_cards DESC, pss.fouls_committed DESC, pss.yellow_cards DESC
            LIMIT 1
            """,
            (season, t1["team_id"], t2["team_id"]),
        ).fetchone()
        if red_player:
            red_player["cutout_proxy"] = proxied_media_url(red_player["cutout_url"])
            red_player["team_logo_proxy"] = proxied_media_url(red_player["team_logo_dark"] or red_player["team_logo"])
            red_player["team_logo_light_proxy"] = proxied_media_url(red_player["team_logo"] or red_player["team_logo_dark"])

        # Impact substitute candidate from Team 1 or Team 2 (highest sub_ins + attacking output)
        sub_in_player = cur.execute(
            """
            SELECT p.*, t.short_name AS team_short, t.abbreviation AS team_abbr,
                   t.logo_url AS team_logo, t.logo_dark_url AS team_logo_dark,
                   pss.season, pss.appearances, pss.starts, pss.sub_ins, pss.minutes,
                   pss.goals, pss.assists, pss.goals_per_90, pss.assists_per_90, pss.ga_per_90
            FROM player_season_stats pss
            JOIN players p ON p.player_id = pss.player_id
            JOIN teams t ON t.team_id = pss.team_id
            WHERE pss.season = %s AND pss.team_id IN (%s, %s) AND pss.sub_ins >= 2 AND p.player_id != %s
            ORDER BY (pss.sub_ins * 2 + pss.goals + pss.assists) DESC
            LIMIT 1
            """,
            (season, t1["team_id"], t2["team_id"], p1["player_id"]),
        ).fetchone()
        if sub_in_player:
            sub_in_player["cutout_proxy"] = proxied_media_url(sub_in_player["cutout_url"])
            sub_in_player["team_logo_proxy"] = proxied_media_url(sub_in_player["team_logo_dark"] or sub_in_player["team_logo"])
            sub_in_player["team_logo_light_proxy"] = proxied_media_url(sub_in_player["team_logo"] or sub_in_player["team_logo_dark"])

        # Injury watch: check live FPL injury feed on squads or pick high-workload player from t1/t2
        inj_map = get_fpl_injury_map()
        squad_candidates = cur.execute(
            """
            SELECT p.*, t.short_name AS team_short, t.logo_url AS team_logo, t.logo_dark_url AS team_logo_dark,
                   pss.season, pss.appearances, pss.starts, pss.minutes, pss.fouls_suffered
            FROM player_season_stats pss
            JOIN players p ON p.player_id = pss.player_id
            JOIN teams t ON t.team_id = pss.team_id
            WHERE pss.season = %s AND pss.team_id IN (%s, %s) AND pss.appearances >= 5
            ORDER BY pss.fouls_suffered DESC, pss.minutes DESC
            LIMIT 30
            """,
            (season, t1["team_id"], t2["team_id"]),
        ).fetchall()

        inj_player = None
        inj_info = None
        for cand in squad_candidates:
            code = cand.get("fpl_code")
            if code and code in inj_map and inj_map[code]["status"] in ("i", "d") and inj_map[code]["news"]:
                inj_player = cand
                inj_info = inj_map[code]
                break
        if not inj_player:
            inj_player = squad_candidates[0] if squad_candidates else p1
            fpl_hit = inj_map.get(inj_player.get("fpl_code") or -1)
            inj_info = fpl_hit or {"status": "w", "news": "Heavy minutes load — high-contact workload monitor", "chance_next_round": 75}
        inj_player["cutout_proxy"] = proxied_media_url(inj_player.get("cutout_url"))
        inj_player["team_logo_proxy"] = proxied_media_url(inj_player.get("team_logo_dark") or inj_player.get("team_logo"))
        inj_player["team_logo_light_proxy"] = proxied_media_url(inj_player.get("team_logo") or inj_player.get("team_logo_dark"))

        # MOTM Rating Score derived deterministically from real season output
        motm_rating = min(
            9.8,
            round(
                7.2
                + (p1_cur["goals_per_90"] if p1_cur else 0.4) * 1.4
                + (p1_cur["assists_per_90"] if p1_cur else 0.2) * 1.1
                + ((p1_cur["pct_goals_in_pos"] if p1_cur else 75) / 100.0) * 0.6,
                1,
            ),
        )

    return {
        "meta": {"season": season, "source": "immerse_postgres"},
        "card_1_spotlight": {
            "archetype": "PLAYER_SPOTLIGHT",
            "commentary_trigger": f"\"{p1['display_name']} is in lethal form again — look at his efficiency in front of goal.\"",
            "match_clock": "34:18",
            "player": p1,
            "season_stats": p1_cur,
            "career": p1_career,
        },
        "card_2_trajectory": {
            "archetype": "CAREER_TRAJECTORY",
            "commentary_trigger": f"\"Over the last few campaigns, {p1['display_name']} has sustained elite output per ninety.\"",
            "match_clock": "41:05",
            "player": p1,
            "seasons": p1_seasons,
            "career": p1_career,
        },
        "card_3_duel": {
            "archetype": "PLAYER_DUEL",
            "commentary_trigger": f"\"Compare the output of {p1['display_name']} and {p2['display_name']} across this campaign.\"",
            "match_clock": "52:40",
            "player_a": {"profile": p1, "season_stats": p1_cur, "career": p1_career},
            "player_b": {"profile": p2, "season_stats": p2_cur, "career": p2_career},
        },
        "card_4_physical": {
            "archetype": "PHYSICAL_AND_DISCIPLINE",
            "commentary_trigger": f"\"{(phys_player or p1)['display_name']} is right at the heart of every duel — drawing fouls and walking a tightrope.\"",
            "match_clock": "61:12",
            "player": phys_player or p1,
            "red_player": red_player or phys_player or p1,
            "fallback_stats": p1_cur,
        },
        "card_7_injury": {
            "archetype": "INJURY_ALERT",
            "match_clock": "54:20",
            "player": inj_player,
            "status": inj_info.get("status", "d"),
            "report": inj_info.get("news") or "High-contact workload monitor",
            "chance_next_round": inj_info.get("chance_next_round"),
        },
        "card_8_substitution": {
            "archetype": "SUBSTITUTION_IMPACT",
            "match_clock": "64:05",
            "player_off": p2,
            "off_stats": p2_cur,
            "player_on": sub_in_player or p1,
        },
        "card_9_manager": {
            "archetype": "MANAGER_WATCH",
            "match_clock": "66:15",
            "manager_name": CLUB_MANAGERS.get(t1["name"], f"{t1['short_name']} Head Coach"),
            "team": t1,
            "season_stats": t1_stats,
        },
        "card_10_motm": {
            "archetype": "MAN_OF_THE_MATCH",
            "match_clock": "89:10",
            "rating": motm_rating,
            "player": p1,
            "season_stats": p1_cur,
            "career": p1_career,
        },
        "card_5_club_h2h": {
            "archetype": "CLUB_FORM_AND_H2H",
            "commentary_trigger": f"\"This rivalry between {t1['short_name']} and {t2['short_name']} always swings on fine margins.\"",
            "match_clock": "67:50",
            "team_a": {"profile": t1, "season_stats": t1_stats},
            "team_b": {"profile": t2, "season_stats": t2_stats},
            "h2h": h2h,
        },
        "card_6_navigation": {
            "archetype": "STORY_SO_FAR_AND_SEEK",
            "live_edge_clock": "68:30",
            "team_a": t1["short_name"],
            "team_b": t2["short_name"],
            "story_beats": [
                {
                    "clock": "14:22",
                    "video_sec": 862,
                    "tag": "Early Press",
                    "headline": f"{t1['short_name']} pinned the right channel with three turnovers in four minutes",
                    "impact": "Momentum shifted +18%",
                },
                {
                    "clock": "34:18",
                    "video_sec": 2058,
                    "tag": "Booth Spotlight",
                    "headline": f"Commentary highlighted {p1['display_name']}'s finishing rate just before his half-chance",
                    "impact": "0.31 xG shot created",
                },
                {
                    "clock": "58:04",
                    "video_sec": 3484,
                    "tag": "Tactical Shift",
                    "headline": f"{t2['short_name']} pushed fullbacks higher, opening space behind the midfield line",
                    "impact": "4 box entries since 58'",
                },
            ],
            "seek_example": {
                "query": f"When did they discuss {p1['display_name']}'s finishing form?",
                "matched_clock": "34:18",
                "matched_quote": f"\"{p1['display_name']} is in lethal form again — look at his efficiency in front of goal.\"",
                "pre_roll_sec": 8,
            },
        },
    }


class AdvanceRequest(BaseModel):
    live_edge: int = 30


class SeekRequest(BaseModel):
    query: str
    live_edge: int = 30


def _pick_club_star(cur: Any, team_id: str) -> dict[str, Any] | None:
    row = cur.execute(
        """
        SELECT p.player_id, p.display_name, p.short_name, p.position_group, p.cutout_url
        FROM players p
        LEFT JOIN player_career_summary pcs ON pcs.player_id = p.player_id
        WHERE p.current_team_id = %s
          AND p.cutout_url IS NOT NULL
          AND p.cutout_url NOT ILIKE '%%wikimedia%%'
          AND p.cutout_url ILIKE '%%.png%%'
          AND p.photo_source IN ('fpl_cdn', 'thesportsdb_cutout')
        ORDER BY (p.photo_source = 'thesportsdb_cutout') DESC, COALESCE(pcs.total_goals, 0) DESC, COALESCE(pcs.total_appearances, 0) DESC
        LIMIT 1
        """,
        (team_id,),
    ).fetchone()
    if not row:
        return None
    row["cutout_proxy"] = proxied_media_url(row.get("cutout_url"))
    return row


def _presign_s3_get(object_key: str, expires: int = 86400) -> str | None:
    """Zero-dependency AWS SigV4 presigned GET URL for private S3/Tigris video buckets."""
    bucket = os.getenv("S3_BUCKET", "").strip()
    access_key = os.getenv("AWS_ACCESS_KEY_ID", "").strip()
    secret_key = os.getenv("AWS_SECRET_ACCESS_KEY", "").strip()
    endpoint = os.getenv("AWS_ENDPOINT_URL_S3", "https://t3.storage.dev").strip().rstrip("/")
    region = os.getenv("AWS_REGION", "auto").strip() or "auto"
    if not (bucket and access_key and secret_key and endpoint):
        return None
    parsed = urlparse(endpoint)
    host = f"{bucket}.{parsed.netloc}"
    canonical_uri = f"/{quote(object_key.lstrip('/'), safe='/~._-')}"
    now = datetime.now(timezone.utc)
    amz_date = now.strftime("%Y%m%dT%H%M%SZ")
    datestamp = now.strftime("%Y%m%d")
    scope = f"{datestamp}/{region}/s3/aws4_request"
    qp = {
        "X-Amz-Algorithm": "AWS4-HMAC-SHA256",
        "X-Amz-Credential": f"{access_key}/{scope}",
        "X-Amz-Date": amz_date,
        "X-Amz-Expires": str(expires),
        "X-Amz-SignedHeaders": "host",
    }
    canonical_qs = urlencode(sorted(qp.items()), quote_via=quote)
    canonical_req = f"GET\n{canonical_uri}\n{canonical_qs}\nhost:{host}\n\nhost\nUNSIGNED-PAYLOAD"
    str_to_sign = f"AWS4-HMAC-SHA256\n{amz_date}\n{scope}\n{hashlib.sha256(canonical_req.encode('utf-8')).hexdigest()}"

    def _sign(k: bytes, msg: str) -> bytes:
        return hmac.new(k, msg.encode("utf-8"), hashlib.sha256).digest()

    k_date = _sign(("AWS4" + secret_key).encode("utf-8"), datestamp)
    k_reg = _sign(k_date, region)
    k_svc = _sign(k_reg, "s3")
    k_sig = _sign(k_svc, "aws4_request")
    sig = hmac.new(k_sig, str_to_sign.encode("utf-8"), hashlib.sha256).hexdigest()
    return f"{parsed.scheme}://{host}{canonical_uri}?{canonical_qs}&X-Amz-Signature={sig}"


@app.get("/api/live/matches")
def live_matches() -> list[dict[str, Any]]:
    with get_conn() as conn, conn.cursor() as cur:
        rows = cur.execute(
            """
            SELECT dm.*,
                   ht.short_name AS home_short, ht.name AS home_name, ht.color AS home_color, ht.logo_url AS home_logo, ht.logo_dark_url AS home_logo_dark,
                   at.short_name AS away_short, at.name AS away_name, at.color AS away_color, at.logo_url AS away_logo, at.logo_dark_url AS away_logo_dark
            FROM demo_matches dm
            JOIN teams ht ON ht.team_id = dm.home_team_id
            JOIN teams at ON at.team_id = dm.away_team_id
            ORDER BY (dm.match_id = 'roma_monza') DESC, dm.match_date DESC
            """
        ).fetchall()
        for r in rows:
            r["home_star"] = _pick_club_star(cur, r["home_team_id"])
            r["away_star"] = _pick_club_star(cur, r["away_team_id"])
    cdn_base = os.getenv("VIDEO_CDN_BASE", "").strip().rstrip("/")
    for r in rows:
        clip = live_engine.MEDIA_DIR / r["video_filename"]
        signed_url = _presign_s3_get(r["video_filename"])
        external_url = r.get("video_url") or signed_url or (f"{cdn_base}/{r['video_filename']}" if cdn_base else None)
        r["video_url"] = external_url
        r["video_ready"] = bool(external_url) or (clip.exists() and clip.stat().st_size > 1_000_000)
        r["home_logo_proxy"] = proxied_media_url(r["home_logo_dark"] or r["home_logo"])
        r["home_logo_light_proxy"] = proxied_media_url(r["home_logo"] or r["home_logo_dark"])
        r["away_logo_proxy"] = proxied_media_url(r["away_logo_dark"] or r["away_logo"])
        r["away_logo_light_proxy"] = proxied_media_url(r["away_logo"] or r["away_logo_dark"])
    return rows


@app.get("/api/live/{match_id}/video")
def stream_match_video(match_id: str, request: Request) -> Response:
    with get_conn() as conn, conn.cursor() as cur:
        m = cur.execute("SELECT video_filename FROM demo_matches WHERE match_id = %s", (match_id,)).fetchone()
    if not m:
        raise HTTPException(status_code=404, detail="Unknown match")
    file_path = live_engine.MEDIA_DIR / m["video_filename"]
    if not file_path.exists() or file_path.stat().st_size < 1000:
        raise HTTPException(status_code=404, detail="Match video clip not ready yet")

    file_size = file_path.stat().st_size
    range_header = request.headers.get("range")
    chunk_size = 512 * 1024

    def iter_file(start: int, length: int):
        with open(file_path, "rb") as fh:
            fh.seek(start)
            remaining = length
            while remaining > 0:
                data = fh.read(min(chunk_size, remaining))
                if not data:
                    break
                remaining -= len(data)
                yield data

    if range_header and range_header.startswith("bytes="):
        spec = range_header.replace("bytes=", "").split(",")[0].strip()
        start_str, _, end_str = spec.partition("-")
        start = int(start_str) if start_str else 0
        end = int(end_str) if end_str else file_size - 1
        end = min(end, file_size - 1)
        if start > end or start >= file_size:
            raise HTTPException(status_code=416, detail="Requested Range Not Satisfiable")
        length = end - start + 1
        headers = {
            "Content-Range": f"bytes {start}-{end}/{file_size}",
            "Accept-Ranges": "bytes",
            "Content-Length": str(length),
        }
        return StreamingResponse(iter_file(start, length), status_code=206, media_type="video/mp4", headers=headers)

    return StreamingResponse(
        iter_file(0, file_size),
        status_code=200,
        media_type="video/mp4",
        headers={"Accept-Ranges": "bytes", "Content-Length": str(file_size)},
    )


@app.post("/api/live/{match_id}/advance")
def live_advance(match_id: str, body: AdvanceRequest) -> dict[str, Any]:
    try:
        return live_engine.advance_live_edge(match_id, body.live_edge)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.get("/api/live/{match_id}/state")
def live_state(match_id: str, live_edge: int = Query(30, ge=0)) -> dict[str, Any]:
    try:
        return live_engine.get_live_state(match_id, live_edge)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.get("/api/live/{match_id}/catch-up")
def live_catch_up(match_id: str, live_edge: int = Query(30, ge=0)) -> dict[str, Any]:
    try:
        return live_engine.generate_catch_up(match_id, live_edge)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/live/{match_id}/seek")
def live_seek(match_id: str, body: SeekRequest) -> dict[str, Any]:
    if not body.query.strip():
        raise HTTPException(status_code=400, detail="Query cannot be empty")
    try:
        return live_engine.semantic_seek(match_id, body.query, body.live_edge)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.get("/api/live/{match_id}/squad")
def live_squad(match_id: str) -> dict[str, Any]:
    try:
        return live_engine.get_match_squad_overview(match_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

