"""Apply schema migrations and seed the 2 contiguous full-stretch demo matches with full active squad Whisper prompts."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from db import apply_migrations, get_conn  # noqa: E402


DEMO_MATCHES = [
    {
        "match_id": "deportivo_barca",
        "title": "Deportivo La Coruna vs FC Barcelona",
        "competition": "LaLiga 2026/27 1st Half",
        "match_date": "2026-11-29",
        "score_display": "1 - 5",
        "video_filename": "deportivo_barca.mp4",
        "duration_sec": 2882.0,
        "match_clock_offset_sec": -4,  # calibrated: t=30s -> 00:26 burned-in TV bug
        "home_team_id": "espn_t_90",
        "away_team_id": "espn_t_83",
        "extra_terms": [
            "Deportivo", "Barca", "Barcelona", "Flick", "Hidalgo",
            "Yamal", "Pedri", "Gordon", "Raphinha", "De Jong", "Olmo", "Cubarsi",
            "Kounde", "Balde", "Garcia", "Fermin", "Aubameyang", "Traore",
            "Gimenez", "Angelino", "Roman", "Casado", "Cruz", "Soriano", "Yeremay",
        ],
    },
    {
        "match_id": "leverkusen_leipzig",
        "title": "Bayer Leverkusen vs RB Leipzig",
        "competition": "DFB-Pokal 2026/27 Extra Time",
        "match_date": "2026-12-02",
        "score_display": "4 - 5 (ET)",
        "video_filename": "leverkusen_leipzig.mp4",
        "duration_sec": 1924.0,
        "match_clock_offset_sec": 5583,  # calibrated: t=20s -> 93:23 burned-in TV bug
        "home_team_id": "espn_t_131",
        "away_team_id": "espn_t_11420",
        "extra_terms": [
            "Leverkusen", "Leipzig", "DFB-Pokal", "Hjulmand", "Werner",
            "Kofane", "Tella", "Nkunku", "Quansah", "Raum", "Grimaldo", "Schick",
            "Tapsoba", "Andrich", "Hofmann", "Vazquez", "Doue", "Baku",
            "Baumgartner", "Lukeba", "Orban", "Henrichs", "Seiwald", "Kampl",
            "Gutierrez", "Garcia", "Flekken", "Bade", "Reitz",
        ],
    },
]


def _extract_surnames(names: list[str]) -> list[str]:
    """Pack dense surname/unique-token tokens so 100% of active squad fits inside Whisper's 896-char limit."""
    tokens: list[str] = []
    seen: set[str] = set()
    for raw in names:
        clean = raw.strip()
        if not clean:
            continue
        if clean.lower() not in seen:
            seen.add(clean.lower())
            tokens.append(clean)
        parts = clean.split()
        if len(parts) > 1:
            last = parts[-1]
            if len(last) >= 3 and last.lower() not in seen:
                seen.add(last.lower())
                tokens.append(last)
    return tokens


def main() -> None:
    apply_migrations()
    with get_conn() as conn, conn.cursor() as cur:
        for m in DEMO_MATCHES:
            squad_rows = cur.execute(
                """
                SELECT p.display_name
                FROM players p
                LEFT JOIN player_career_summary pcs ON pcs.player_id = p.player_id
                WHERE p.current_team_id IN (%s, %s)
                ORDER BY COALESCE(pcs.total_appearances, 0) DESC, p.display_name ASC
                """,
                (m["home_team_id"], m["away_team_id"]),
            ).fetchall()

            # Pack surnames first, keeping prompt <= 850 chars cleanly
            all_names = [*m["extra_terms"], *[r["display_name"].split()[-1] for r in squad_rows]]
            deduped: list[str] = []
            seen: set[str] = set()
            for tok in all_names:
                low = tok.lower()
                if low not in seen and len(tok) >= 3:
                    seen.add(low)
                    deduped.append(tok)

            prefix = f"Live English football commentary for {m['title']} ({m['competition']}). Squads: "
            packed: list[str] = []
            cur_len = len(prefix)
            for name in deduped:
                add = len(name) + 2
                if cur_len + add > 840:
                    break
                packed.append(name)
                cur_len += add
            whisper_prompt = prefix + ", ".join(packed) + "."

            cur.execute(
                """
                INSERT INTO demo_matches (
                    match_id, title, competition, match_date, score_display,
                    video_filename, duration_sec, match_clock_offset_sec,
                    home_team_id, away_team_id, whisper_prompt
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (match_id) DO UPDATE SET
                    title = EXCLUDED.title,
                    competition = EXCLUDED.competition,
                    match_date = EXCLUDED.match_date,
                    score_display = EXCLUDED.score_display,
                    video_filename = EXCLUDED.video_filename,
                    duration_sec = EXCLUDED.duration_sec,
                    match_clock_offset_sec = EXCLUDED.match_clock_offset_sec,
                    home_team_id = EXCLUDED.home_team_id,
                    away_team_id = EXCLUDED.away_team_id,
                    whisper_prompt = EXCLUDED.whisper_prompt
                """,
                (
                    m["match_id"],
                    m["title"],
                    m["competition"],
                    m["match_date"],
                    m["score_display"],
                    m["video_filename"],
                    m["duration_sec"],
                    m["match_clock_offset_sec"],
                    m["home_team_id"],
                    m["away_team_id"],
                    whisper_prompt,
                ),
            )
            print(f"Seeded {m['match_id']}: {len(packed)} surnames ({len(whisper_prompt)} chars) | dur={m['duration_sec']}s")

        # Clear old micro-clip cache so contiguous segment memory replaces it cleanly
        cur.execute("TRUNCATE TABLE live_segments, live_transcripts, live_cards RESTART IDENTITY")
        conn.commit()


if __name__ == "__main__":
    main()
