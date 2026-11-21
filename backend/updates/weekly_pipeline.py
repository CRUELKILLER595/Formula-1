"""Weekly refresh pipeline for the Phase 1/2 Formula-1 project.

Refreshes active profiles, current and previous season standings, this season's
calendar and recent news. It does not probe an unpublished next-season calendar,
does not use the F1 live-timing login, and skips old static ELO/unsafe embeddings.
"""
import argparse
import json
import logging
import sys
from datetime import date, datetime, timezone
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
PROJECT_ROOT = BACKEND_DIR.parent

backend_path = str(BACKEND_DIR)
if backend_path not in sys.path:
    sys.path.insert(0, backend_path)

from dotenv import load_dotenv

LOG_DIR = BACKEND_DIR / "logs"
LOG_DIR.mkdir(parents=True, exist_ok=True)
load_dotenv(BACKEND_DIR / ".env")

RUN_ID = datetime.now().strftime("%Y%m%d_%H%M%S")
LOG_FILE = LOG_DIR / f"weekly_update_{RUN_ID}.log"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    handlers=[
        logging.FileHandler(LOG_FILE, encoding="utf-8"),
        logging.StreamHandler(sys.stdout),
    ],
)
logger = logging.getLogger("f1-weekly-update")


def run_stage(name, callback, results):
    logger.info("START: %s", name)
    started = datetime.now(timezone.utc)

    try:
        output = callback()
        elapsed = (datetime.now(timezone.utc) - started).total_seconds()

        results[name] = {
            "status": "success",
            "duration_seconds": round(elapsed, 2),
            "output": output if isinstance(
                output, (dict, list, str, int, float, type(None))
            ) else str(output),
        }

        logger.info("SUCCESS: %s (%.1fs)", name, elapsed)
        return True

    except Exception as exc:
        elapsed = (datetime.now(timezone.utc) - started).total_seconds()

        results[name] = {
            "status": "failed",
            "duration_seconds": round(elapsed, 2),
            "error": repr(exc),
        }

        logger.exception("FAILED: %s", name)
        return False


def main():
    parser = argparse.ArgumentParser(
        description="Run weekly Formula-1 Firestore refresh."
    )
    parser.add_argument(
        "--year",
        type=int,
        default=date.today().year,
        help="Season year. Defaults to this calendar year.",
    )
    parser.add_argument(
        "--skip-news",
        action="store_true",
        help="Skip GNews refresh for this run.",
    )
    args = parser.parse_args()

    year = args.year
    results = {}

    logger.info("=" * 72)
    logger.info("FORMULA 1 WEEKLY DATA REFRESH")
    logger.info("Project: %s", PROJECT_ROOT)
    logger.info("Season: %s", year)
    logger.info("Log: %s", LOG_FILE)
    logger.info("=" * 72)

    def refresh_profiles():
        from updates.sync_reference_data import sync_reference_data
        return sync_reference_data(year)

    run_stage("reference_profiles", refresh_profiles, results)

    def refresh_standings():
        from updates.update_standings import (
            update_driver_standings,
            update_constructor_standings,
        )

        first_year = max(2022, year - 1)
        update_driver_standings(first_year, year)
        update_constructor_standings(first_year, year)

        return {
            "seasons": [first_year, year]
        }

    run_stage("standings", refresh_standings, results)

    def refresh_schedule():
        from updates.update_schedule import update_schedule
        return {
            "races_updated": update_schedule(year, year),
            "season": year,
        }

    run_stage("schedule", refresh_schedule, results)

    if not args.skip_news:
        def refresh_news():
            from updates.update_news import update_news
            return update_news()

        run_stage("news", refresh_news, results)

    results["elo"] = {
        "status": "skipped",
        "reason": "Phase 1 ELO data is manually authored; use race-result-based ELO in the analytics phase.",
    }
    results["embeddings"] = {
        "status": "skipped",
        "reason": "Legacy embedding rebuild clears collections; use the safe incremental indexer in the AI phase.",
    }

    successful = sum(
        item.get("status") == "success"
        for item in results.values()
    )
    failed = sum(
        item.get("status") == "failed"
        for item in results.values()
    )
    skipped = sum(
        item.get("status") == "skipped"
        for item in results.values()
    )

    summary = {
        "run_id": RUN_ID,
        "started_at_local": datetime.now().astimezone().isoformat(),
        "season": year,
        "success_count": successful,
        "failure_count": failed,
        "skipped_count": skipped,
        "results": results,
    }

    summary_path = LOG_DIR / f"weekly_update_{RUN_ID}.json"
    summary_path.write_text(
        json.dumps(summary, indent=2, default=str),
        encoding="utf-8",
    )

    logger.info(
        "SUMMARY: %s succeeded, %s failed, %s skipped",
        successful,
        failed,
        skipped,
    )
    logger.info("Summary: %s", summary_path)

    if failed:
        logger.error("Weekly update finished with failures.")
        return 1

    logger.info("Weekly update finished successfully.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
