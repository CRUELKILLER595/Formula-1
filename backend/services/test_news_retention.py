import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))

from services.news_retention import (  # noqa: E402
    cleanup_old_news,
    is_recent_news,
    parse_published_at,
    retention_cutoff,
)


class NewsRetentionTests(unittest.TestCase):
    def test_six_month_cutoff_uses_calendar_months(self):
        now = datetime(2026, 12, 3, 12, 0, tzinfo=timezone.utc)
        self.assertEqual(retention_cutoff(now), datetime(2026, 6, 3, 12, 0, tzinfo=timezone.utc))

    def test_cutoff_clamps_month_end(self):
        now = datetime(2026, 8, 31, 12, 0, tzinfo=timezone.utc)
        self.assertEqual(retention_cutoff(now), datetime(2026, 2, 28, 12, 0, tzinfo=timezone.utc))

    def test_parse_gnews_iso_timestamp(self):
        parsed = parse_published_at("2026-11-20T10:30:00Z")
        self.assertEqual(parsed, datetime(2026, 11, 20, 10, 30, tzinfo=timezone.utc))

    def test_recent_and_old_articles(self):
        cutoff = datetime(2026, 6, 3, tzinfo=timezone.utc)
        self.assertTrue(is_recent_news("2026-06-03T00:00:00Z", cutoff))
        self.assertFalse(is_recent_news("2026-06-02T23:59:59Z", cutoff))
        self.assertFalse(is_recent_news("not-a-date", cutoff))

    def test_cleanup_deletes_old_and_undated_documents_in_batches(self):
        class Doc:
            def __init__(self, doc_id, published):
                self.id = doc_id
                self.reference = doc_id
                self._data = {"published": published} if published is not None else {}

            def to_dict(self):
                return self._data

        class Batch:
            def __init__(self, owner):
                self.owner = owner
                self.deleted = []

            def delete(self, reference):
                self.deleted.append(reference)

            def commit(self):
                self.owner.committed.extend(self.deleted)
                self.deleted = []

        class Collection:
            def __init__(self, docs):
                self.docs = docs

            def stream(self):
                return iter(self.docs)

        class FakeDB:
            def __init__(self, docs):
                self.docs = docs
                self.committed = []

            def collection(self, name):
                self.assert_name = name
                return Collection(self.docs)

            def batch(self):
                return Batch(self)

        fake = FakeDB([
            Doc("recent", "2026-11-01T00:00:00Z"),
            Doc("old", "2025-01-01T00:00:00Z"),
            Doc("undated", None),
        ])
        result = cleanup_old_news(fake, months=6, batch_size=1)
        self.assertEqual(fake.committed, ["old"])
        self.assertEqual(result["deleted"], 1)
        self.assertEqual(result["undated_retained_for_review"], 1)


if __name__ == "__main__":
    unittest.main()
