"""Six-calendar-month retention helpers for Firestore news documents."""
from __future__ import annotations

import calendar
from datetime import date, datetime, time, timezone
from typing import Any


def retention_cutoff(now: datetime | None = None, months: int = 6) -> datetime:
    """Return the UTC cutoff exactly N calendar months before ``now``."""
    if months < 1:
        raise ValueError("months must be at least 1")
    current = now or datetime.now(timezone.utc)
    if current.tzinfo is None:
        current = current.replace(tzinfo=timezone.utc)
    current = current.astimezone(timezone.utc)

    month_index = current.year * 12 + (current.month - 1) - months
    year, month_zero_based = divmod(month_index, 12)
    month = month_zero_based + 1
    day = min(current.day, calendar.monthrange(year, month)[1])
    return current.replace(year=year, month=month, day=day)


def parse_published_at(value: Any) -> datetime | None:
    """Parse the published field formats used by TrackSide/GNews/Firestore."""
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        parsed = value
    elif isinstance(value, date):
        parsed = datetime.combine(value, time.min)
    elif isinstance(value, (int, float)) and not isinstance(value, bool):
        try:
            parsed = datetime.fromtimestamp(float(value), tz=timezone.utc)
        except (OverflowError, OSError, ValueError):
            return None
    elif isinstance(value, str):
        raw = value.strip()
        if not raw:
            return None
        if raw.endswith("Z"):
            raw = raw[:-1] + "+00:00"
        try:
            parsed = datetime.fromisoformat(raw)
        except ValueError:
            return None
    else:
        # Firestore Timestamp wrappers may expose to_datetime().
        converter = getattr(value, "to_datetime", None)
        if not callable(converter):
            return None
        try:
            parsed = converter()
        except Exception:
            return None
        if not isinstance(parsed, datetime):
            return None

    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def is_recent_news(value: Any, cutoff: datetime | None = None) -> bool:
    published = parse_published_at(value)
    threshold = cutoff or retention_cutoff()
    if threshold.tzinfo is None:
        threshold = threshold.replace(tzinfo=timezone.utc)
    return published is not None and published >= threshold.astimezone(timezone.utc)


def cleanup_old_news(db_client: Any, months: int = 6, batch_size: int = 400) -> dict[str, Any]:
    """Delete out-of-window documents in safe Firestore batch sizes.

    Documents with missing/unparseable ``published`` values are retained and
    counted for manual review. This avoids deleting legacy records whose date
    format may need a separate migration.
    """
    if not 1 <= batch_size <= 450:
        raise ValueError("batch_size must be between 1 and 450")

    cutoff = retention_cutoff(months=months)
    collection = db_client.collection("news")
    batch = db_client.batch()
    pending = 0
    deleted = 0
    undated_retained = 0

    for document in collection.stream():
        data = document.to_dict() or {}
        published = parse_published_at(data.get("published"))
        if published is None:
            undated_retained += 1
            continue
        if published >= cutoff:
            continue

        batch.delete(document.reference)
        pending += 1
        deleted += 1

        if pending >= batch_size:
            batch.commit()
            batch = db_client.batch()
            pending = 0

    if pending:
        batch.commit()

    return {
        "deleted": deleted,
        "undated_retained_for_review": undated_retained,
        "retained_months": months,
        "cutoff_utc": cutoff.isoformat(),
    }
