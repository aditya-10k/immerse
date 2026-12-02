"""Dynamically sync matchday lineups from ESPN Summary API and active managers from Wikidata/Wikipedia."""

from __future__ import annotations

import json
from pathlib import Path
import re
import sys
from typing import Any

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent))
from db import apply_migrations, get_conn  # noqa: E402

USER_AGENT = "ImmerseSportsBot/1.0 (https://github.com/immerse-demo; immerse@example.org) httpx/0.28"

COMPETITION_SLUGS = ["ita.1", "esp.1", "ger.1", "ger.dfb_pokal", "eng.1", "fra.1", "usa.1", "ksa.1"]


def _find_espn_event(home_espn_id: str, away_espn_id: str, match_date: str) -> tuple[str, str] | None:
    date_str = match_date.replace("-", "")[:8]
    for slug in COMPETITION_SLUGS:
        try:
            r = httpx.get(
                f"https://site.api.espn.com/apis/site/v2/sports/soccer/{slug}/scoreboard?dates={date_str}",
                timeout=6.0,
            )
            if r.status_code != 200:
                continue
            for ev in r.json().get("events", []):
                comps = ev.get("competitions", [{}])[0].get("competitors", [])
                tids = {str(c.get("team", {}).get("id")) for c in comps}
                if home_espn_id in tids and away_espn_id in tids:
                    return str(ev["id"]), slug
        except Exception:
            continue
    return None


def _fetch_wikidata_manager(club_name: str) -> str | None:
    """Resolve current head coach/manager dynamically via Wikipedia search -> Wikidata P286 claim."""
    headers = {"User-Agent": USER_AGENT}
    candidates = [club_name, f"{club_name} F.C.", f"{club_name} Football Club"]
    for title_q in candidates:
        try:
            s = httpx.get(
                "https://en.wikipedia.org/w/api.php",
                params={"action": "query", "list": "search", "srsearch": f"{title_q} football club", "format": "json", "srlimit": 2},
                headers=headers,
                timeout=6.0,
            )
            hits = s.json().get("query", {}).get("search", []) if s.status_code == 200 else []
            for h in hits:
                title = h.get("title", "")
                pp = httpx.get(
                    "https://en.wikipedia.org/w/api.php",
                    params={"action": "query", "titles": title, "prop": "pageprops", "format": "json"},
                    headers=headers,
                    timeout=6.0,
                )
                pages = pp.json().get("query", {}).get("pages", {}) if pp.status_code == 200 else {}
                for page in pages.values():
                    qid = (page.get("pageprops") or {}).get("wikibase_item")
                    if not qid:
                        continue
                    wd = httpx.get(
                        "https://query.wikidata.org/sparql",
                        params={
                            "query": f'SELECT ?coachLabel WHERE {{ wd:{qid} wdt:P286 ?coach . SERVICE wikibase:label {{ bd:serviceParam wikibase:language "en". }} }} LIMIT 1',
                            "format": "json",
                        },
                        headers=headers,
                        timeout=8.0,
                    )
                    if wd.status_code == 200:
                        bindings = wd.json().get("results", {}).get("bindings", [])
                        if bindings:
                            coach = bindings[0]["coachLabel"]["value"]
                            if coach and not re.match(r"^Q\d+$", coach):
                                return coach
        except Exception:
            continue
    return None


def main() -> None:
    apply_migrations()
    with get_conn() as conn, conn.cursor() as cur:
        # 1. Sync matchday dressed lineups from ESPN Event Summary API
        matches = cur.execute(
            """
            SELECT dm.*, ht.espn_id AS home_espn, ht.name AS home_name,
                   at.espn_id AS away_espn, at.name AS away_name
            FROM demo_matches dm
            JOIN teams ht ON ht.team_id = dm.home_team_id
            JOIN teams at ON at.team_id = dm.away_team_id
            """
        ).fetchall()

        for m in matches:
            tm = cur.execute(
                """
                SELECT tm.espn_event_id, l.espn_slug
                FROM team_matches tm
                JOIN leagues l ON l.league_code = tm.league_code
                WHERE tm.home_team_id = %s AND tm.away_team_id = %s AND ABS(tm.match_date::date - %s::date) <= 2
                ORDER BY ABS(tm.match_date::date - %s::date) ASC
                LIMIT 1
                """,
                (m["home_team_id"], m["away_team_id"], m["match_date"], m["match_date"]),
            ).fetchone()
            found = (str(tm["espn_event_id"]), tm["espn_slug"]) if tm else _find_espn_event(str(m["home_espn"]), str(m["away_espn"]), str(m["match_date"]))
            if not found:
                print(f"No ESPN event found for {m['match_id']}")
                continue
            ev_id, slug = found
            sm = httpx.get(f"https://site.api.espn.com/apis/site/v2/sports/soccer/{slug}/summary?event={ev_id}", timeout=8.0)
            if sm.status_code != 200:
                continue
            data = sm.json()

            dressed_player_ids: list[str] = []
            dressed_names: list[str] = []
            for ro in data.get("rosters", []):
                t_espn = str(ro.get("team", {}).get("id") or "")
                db_team_id = f"espn_t_{t_espn}"
                for item in ro.get("roster", []):
                    ath = item.get("athlete", {})
                    aid = str(ath.get("id") or "")
                    dname = ath.get("displayName") or ""
                    if not aid:
                        continue
                    pid = f"espn_p_{aid}"
                    row = cur.execute("SELECT player_id, current_team_id FROM players WHERE player_id = %s", (pid,)).fetchone()
                    if row:
                        # Ensure player's current_team_id reflects the actual club they dressed for in this Nov/Dec 2026 game
                        if row["current_team_id"] != db_team_id:
                            cur.execute("UPDATE players SET current_team_id = %s WHERE player_id = %s", (db_team_id, pid))
                        dressed_player_ids.append(pid)
                        dressed_names.append(dname)

            # Build clean matchday-only Whisper prompt (< 850 chars)
            surnames = [m["home_name"], m["away_name"]] + [n.split()[-1] for n in dressed_names if len(n.split()[-1]) >= 3]
            seen: set[str] = set()
            packed: list[str] = []
            prefix = f"Live commentary for {m['title']}. Players: "
            cur_len = len(prefix)
            for tok in surnames:
                if tok.lower() not in seen and cur_len + len(tok) + 2 <= 840:
                    seen.add(tok.lower())
                    packed.append(tok)
                    cur_len += len(tok) + 2
            prompt = prefix + ", ".join(packed) + "."

            cur.execute(
                "UPDATE demo_matches SET espn_event_id = %s, matchday_player_ids = %s::jsonb, whisper_prompt = %s WHERE match_id = %s",
                (ev_id, json.dumps(dressed_player_ids), prompt, m["match_id"]),
            )
            print(f"Synced {m['match_id']} (event {ev_id} via {slug}): {len(dressed_player_ids)} dressed players")

        # 2. Populate current manager_name dynamically via Wikidata/Wikipedia P286 for all demo match teams
        demo_teams = cur.execute(
            """
            SELECT DISTINCT t.team_id, t.name
            FROM teams t
            JOIN demo_matches dm ON dm.home_team_id = t.team_id OR dm.away_team_id = t.team_id
            """
        ).fetchall()
        for t in demo_teams:
            mgr = _fetch_wikidata_manager(t["name"])
            if mgr:
                cur.execute("UPDATE teams SET manager_name = %s WHERE team_id = %s", (mgr, t["team_id"]))
            print(f"Manager {t['name']}: {mgr}")

        conn.commit()


if __name__ == "__main__":
    main()
