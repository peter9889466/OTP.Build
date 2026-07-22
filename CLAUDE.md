# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

OTP.build — a Korean-language web app that curates League of Legends "One-Trick Pony" (장인) build data for high-tier players, plus an off-meta "Joker Pick" detector. Product spec lives in `OTP.build 프로젝트 기획서.md`; UI/UX spec lives in `DESIGN.md` (colors, typography, layout, the "Mastery Seal" signature component, motion rules, writing tone). Read `DESIGN.md` before making any visual/UI change — it defines a strict, intentional design system (Brass vs. Lab Cyan never share a screen, all numeric data must render in monospace, etc).

Monorepo, not a git repo at the root currently: `frontend/` (Next.js) and `backend/` (FastAPI), talking over plain HTTP on localhost.

## Commands

### Backend (from `backend/`)
```
python -m venv ../.venv          # venv already exists at repo root as .venv
pip install -r requirements.txt  # pytest is NOT in requirements.txt — pip install pytest if running tests
playwright install chromium      # needed once for the op.gg scraper (seeder_client.py)

uvicorn app.main:app --reload --port 9000   # backend must run on :9000 — frontend hardcodes this
pytest                                       # run all tests (rootdir must be backend/, no conftest.py/pytest.ini — app/ has no __init__.py files, relies on implicit namespace packages + CWD)
pytest tests/test_joker_detector.py -v       # single file
python run_seeder.py --champion Garen --limit 5        # scrape op.gg + sync via Riot API into DB
python run_seeder.py --champion Garen --skip-scrape    # reuse cached data/opgg_otp_raw.json instead of re-scraping
```
Requires `backend/.env` with `RIOT_API_KEY`, `API_REGION`, `DATABASE_URL`, `REDIS_URL` (see `app/config.py`, pydantic-settings).

`docker-compose.yml` (repo root) only provisions Postgres (`localhost:5432`, db `otp_build`) and Redis (`localhost:6379`) — the FastAPI app and Next.js app are run natively, not containerized.

### Frontend (from `frontend/`)
```
npm run dev     # Next.js dev server on :3000
npm run build
npm run lint
```
This repo pins a Next.js version newer than typical training data (`frontend/AGENTS.md`, aliased from `frontend/CLAUDE.md`): **read `node_modules/next/dist/docs/` before writing Next.js code here**, APIs/conventions may differ from what you expect.

## Architecture

### Backend data flow — two independent ingestion paths
There are two separate ways data gets into Postgres, with **different, non-identical eligibility scoring logic**. Be aware which one you're touching:

1. **`app/services/scheduler.py`** — an APScheduler job (`start_scheduler`, started in `main.py`'s FastAPI `lifespan`) that runs every 3 hours. Pulls the Challenger league directly from Riot (`LEAGUE-V4`), samples the first 15 entries, fetches matches/masteries via `RiotAPIClient`, and upserts `Summoner`/`Match` rows. Eligibility here is simple: most-played-champion ratio ≥ 50% AND win rate ≥ 52% over the last 20 matches.
2. **`run_seeder.py` → `app/services/seeder_client.py`** — a manual CLI seeding path. `SeederClient.scrape_opgg_rankers` uses Playwright to scrape op.gg champion pages for candidate Riot IDs (cached to `backend/data/opgg_otp_raw.json`), then `sync_summoner_and_matches` validates each via Riot API and computes a weighted 100-point `mastery_score` / `mastery_grade` (S/SS/SSS/A) from tier, win rate, play count, and play ratio — a more elaborate scoring model than the scheduler's.

Both paths independently call `JokerDetector.detect_joker_build` (`app/services/joker_detector.py`, pure/static, unit-tested in `backend/tests/test_joker_detector.py`) to flag off-meta "joker build" rows in `JokerBuild` and stamp `Match.is_joker_build`. The algorithm requires all of: target-lane share of the champion's total plays < 5%, ≥ 30 games by that summoner in that lane, ≥ 55% win rate in that lane, and a troll-pick filter (≥ 7 of the summoner's last 10 games in that lane).

### Backend models (`app/models.py`)
- `Summoner` — one row per qualifying OTP player (tier, LP, win rate, most-played champion + ratio, mastery score/grade).
- `Match` — one row per collected match; `runes`/`items_timeline`/`skills_tree`/`spells` are JSONB blobs shaped like Riot's MATCH-V5/timeline API, denormalized for query simplicity. `opponent_champion_id` enables the counter-matchup filtering feature.
- `JokerBuild` — verification results feeding the "뉴메타 연구소" (New Meta Lab) UI.

### API surface (`app/main.py`)
`GET /api/champion/{id}/rankers`, `/api/search/autocomplete`, `/api/champion/{id}` (lane + counter_champion_id filters, auto-detects main lane if unspecified), `/api/summoner/{summoner_id}/build`. Note: the frontend's `joker-lab/page.tsx` fetches `GET /api/joker-lab`, which does **not** exist in `main.py` yet — that endpoint still needs to be implemented against the `JokerBuild` table.

### Frontend
Next.js App Router, no component library — pages (`app/page.tsx`, `app/[champion]/page.tsx`, `app/joker-lab/page.tsx`) are single large client components (`"use client"`) using inline `style={{}}` objects that reference the CSS custom properties defined in `app/globals.css` (`--color-ink`, `--color-brass`, `--color-cyan`, `--font-data`, etc — mirrors `DESIGN.md`'s palette/type system). Tailwind is a devDependency but not the primary styling mechanism in current code.

- Backend base URL is hardcoded as `http://127.0.0.1:9000` inline in each page's `fetch()` calls (not an env var) — keep the backend on port 9000 or update all three call sites.
- `app/utils/champion.ts` — hardcoded `CHAMPION_MAP` from Riot's numeric champion ID to `{ name (Korean), key (DDragon key) }`. All champion art, splash images, rune/spell/skill icons are fetched live from Data Dragon CDN (patch `14.12.1` is hardcoded across multiple fetch URLs — bump in all locations together if updating).
- Bookmarks are stored client-side only (`localStorage`, key `otp_bookmarks`), no backend persistence yet.
