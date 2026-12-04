"""Orchestrated weekly TrackSide data refresh.

Runs in this order: reference profiles -> standings -> schedule -> race results
-> historical team derivation -> recent news + retention -> embeddings.
ELO is preserved by default. The manually curated updates/update_elo.py script is
never called. Pass --refresh-elo only to recompute TrackSide's project-defined
pairwise ELO from stored race classifications.
"""
from __future__ import annotations

import argparse
import importlib
import json
import logging
import os
import sys
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Callable

BACKEND_DIR = Path(__file__).resolve().parents[1]
PROJECT_ROOT = BACKEND_DIR.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from dotenv import load_dotenv
load_dotenv(BACKEND_DIR / ".env")

LOG_DIR = BACKEND_DIR / "logs"
LOG_DIR.mkdir(parents=True, exist_ok=True)
RUN_ID = datetime.now().strftime("%Y%m%d_%H%M%S")
LOG_FILE = LOG_DIR / f"weekly_update_{RUN_ID}.log"
SUMMARY_FILE = LOG_DIR / f"weekly_update_{RUN_ID}.json"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    handlers=[logging.FileHandler(LOG_FILE, encoding="utf-8"), logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger("trackside-weekly-update")


def run_stage(name: str, callback: Callable[[], Any], results: dict) -> bool:
    logger.info("START: %s", name)
    started = datetime.now(timezone.utc)
    try:
        output = callback()
        duration = (datetime.now(timezone.utc) - started).total_seconds()
        results[name] = {
            "status": "success",
            "duration_seconds": round(duration, 2),
            "output": output if isinstance(output, (dict, list, str, int, float, type(None))) else str(output),
        }
        logger.info("SUCCESS: %s (%.1fs) | %s", name, duration, output)
        return True
    except Exception as exc:
        duration = (datetime.now(timezone.utc) - started).total_seconds()
        results[name] = {"status": "failed", "duration_seconds": round(duration, 2), "error": repr(exc)}
        logger.exception("FAILED: %s", name)
        return False


def mark_skipped(results: dict, name: str, reason: str) -> None:
    results[name] = {"status": "skipped", "reason": reason}
    logger.warning("SKIPPED: %s — %s", name, reason)


def check_only() -> int:
    """Validate local prerequisites and Firestore read access without writes."""
    logger.info("TrackSide weekly pipeline preflight (READ ONLY)")
    expected = [
        "updates.sync_reference_data",
        "updates.update_standings",
        "updates.update_schedule",
        "updates.update_race_results",
        "updates.backfill_historical_team_data",
        "updates.update_news",
        "updates.update_embeddings",
        "services.historical_team_history",
        "services.news_retention",
        "services.firestore_services",
    ]
    for module_name in expected:
        importlib.import_module(module_name)
        logger.info("Module OK: %s", module_name)

    adc_path = os.getenv("GOOGLE_APPLICATION_CREDENTIALS") or os.getenv("FIREBASE_CREDENTIALS")
    if adc_path and not Path(adc_path).expanduser().is_file():
        raise FileNotFoundError(f"Credential file does not exist: {adc_path}")

    from services.firestore_services import db
    first_doc = next(db.collection("drivers").limit(1).stream(), None)
    logger.info("Firestore read access OK; drivers sample: %s", first_doc.id if first_doc else "collection empty")
    logger.info("Preflight passed. No Firestore writes, deletes or embeddings were performed.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the full weekly TrackSide data refresh.")
    parser.add_argument("--year", type=int, default=date.today().year, help="Active F1 season (defaults to current year).")
    parser.add_argument("--history-start-year", type=int, default=2018, help="First season for derived team history.")
    parser.add_argument("--refresh-elo", action="store_true", help="Recalculate project-defined pairwise ELO; skipped by default.")
    parser.add_argument("--skip-news", action="store_true", help="Skip fetching new articles (retention cleanup still runs).")
    parser.add_argument("--skip-embeddings", action="store_true", help="Skip the local ChromaDB incremental index refresh.")
    parser.add_argument("--check-only", action="store_true", help="Check imports and Firestore read access without changing data.")
    args = parser.parse_args()

    if args.year < 1950 or args.history_start_year < 1950 or args.history_start_year > args.year:
        parser.error("Use valid F1 season years; history start must be <= active year.")
    if args.check_only:
        try:
            return check_only()
        except Exception:
            logger.exception("Preflight failed")
            return 2

    year = args.year
    previous_year = max(2014, year - 1)
    standings_start = max(2020, year - 1)
    results: dict[str, dict] = {}

    logger.info("=" * 72)
    logger.info("TRACKSIDE WEEKLY DATA REFRESH")
    logger.info("Project root: %s", PROJECT_ROOT)
    logger.info("Season: %s | previous season: %s", year, previous_year)
    logger.info("Log: %s", LOG_FILE)
    logger.info("Embeddings: %s", "skipped" if args.skip_embeddings else "enabled (local ChromaDB)")
    logger.info("ELO: %s", "recompute requested" if args.refresh_elo else "preserve existing values")
    logger.info("=" * 72)

    def refresh_profiles():
        from updates.sync_reference_data import sync_reference_data
        return sync_reference_data(year)
    run_stage("reference_profiles", refresh_profiles, results)

    def refresh_standings():
        from updates.update_standings import update_driver_standings, update_constructor_standings
        driver_count = update_driver_standings(standings_start, year, dry_run=False)
        constructor_count = update_constructor_standings(standings_start, year, dry_run=False)
        return {"seasons": [standings_start, year], "driver_records_written": driver_count,
                "constructor_records_written": constructor_count}
    run_stage("standings", refresh_standings, results)

    def refresh_schedule():
        from updates.update_schedule import update_schedule
        count = update_schedule(year, year, prune_stale=False)
        return {"season": year, "schedule_documents_upserted": count, "stale_documents_deleted": 0}
    run_stage("schedule", refresh_schedule, results)

    def refresh_race_results():
        from updates.update_race_results import update_race_results
        historical_new = update_race_results(previous_year, previous_year, refresh=False)
        active_refresh = update_race_results(year, year, refresh=True)
        return {"previous_season": previous_year, "previous_season_new_documents": historical_new,
                "active_season": year, "active_season_documents_saved_or_refreshed": active_refresh}
    race_results_ok = run_stage("race_results", refresh_race_results, results)

    if race_results_ok:
        def refresh_historical_team_history():
            from updates.backfill_historical_team_data import load_live_races, write_derived_collection
            from services.historical_team_history import build_historical_team_data
            races = load_live_races()
            driver_docs, constructor_docs = build_historical_team_data(
                races, start_year=args.history_start_year, end_year=year
            )
            if not driver_docs or not constructor_docs:
                raise RuntimeError("No usable historical driver/constructor history was built; no derived writes performed.")
            drivers_written = write_derived_collection("driver_team_history", driver_docs)
            constructors_written = write_derived_collection("constructor_season_history", constructor_docs)
            return {"race_documents_read": len(races), "driver_season_documents_written": drivers_written,
                    "constructor_season_documents_written": constructors_written}
        run_stage("historical_team_history", refresh_historical_team_history, results)
    else:
        mark_skipped(results, "historical_team_history", "Race-result refresh failed; dependent history was not rebuilt.")

    if args.refresh_elo and race_results_ok:
        def refresh_computed_elo():
            from updates.update_elo_from_results import update_elo_from_results
            return update_elo_from_results(start_year=2014, end_year=year)
        run_stage("computed_elo", refresh_computed_elo, results)
    elif args.refresh_elo:
        mark_skipped(results, "computed_elo", "Race-result refresh failed; ELO calculation not run.")
    else:
        mark_skipped(results, "computed_elo", "ELO is project-defined. Existing values preserved; pass --refresh-elo to recompute.")

    if not args.skip_news:
        def refresh_news():
            from updates.update_news import update_news
            return update_news()
        run_stage("news", refresh_news, results)
    else:
        mark_skipped(results, "news", "--skip-news was supplied.")

    def cleanup_news_retention():
        from services.firestore_services import db
        from services.news_retention import cleanup_old_news
        return cleanup_old_news(db, months=6)
    run_stage("news_retention_cleanup", cleanup_news_retention, results)

    if not args.skip_embeddings:
        def refresh_embeddings():
            from updates.update_embeddings import update_embeddings
            return update_embeddings()
        run_stage("embeddings", refresh_embeddings, results)
    else:
        mark_skipped(results, "embeddings", "--skip-embeddings was supplied.")

    success_count = sum(item.get("status") == "success" for item in results.values())
    failure_count = sum(item.get("status") == "failed" for item in results.values())
    skipped_count = sum(item.get("status") == "skipped" for item in results.values())
    summary = {
        "run_id": RUN_ID,
        "project_id": os.getenv("GOOGLE_CLOUD_PROJECT", "f1-info-87b20"),
        "started_at_local": datetime.now().astimezone().isoformat(),
        "season": year,
        "success_count": success_count,
        "failure_count": failure_count,
        "skipped_count": skipped_count,
        "results": results,
        "log_file": str(LOG_FILE),
    }
    SUMMARY_FILE.write_text(json.dumps(summary, indent=2, default=str), encoding="utf-8")
    logger.info("SUMMARY: %s succeeded, %s failed, %s skipped", success_count, failure_count, skipped_count)
    logger.info("JSON summary: %s", SUMMARY_FILE)
    if failure_count:
        logger.error("Weekly refresh completed with failures. Inspect the log and JSON summary.")
        return 1
    logger.info("Weekly refresh completed successfully.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
