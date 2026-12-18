import csv
import importlib.util
import os
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / "multi_source_driver_image_manager.py"
spec = importlib.util.spec_from_file_location("image_manager", SCRIPT)
manager = importlib.util.module_from_spec(spec)
assert spec.loader is not None
spec.loader.exec_module(manager)


class DriverCatalogTests(unittest.TestCase):
    def test_catalog_has_48_drivers_and_288_slots(self):
        drivers = manager.load_catalog()
        self.assertEqual(len(drivers), 48)
        self.assertEqual(sum(len(item["queries"]) for item in drivers), 288)
        self.assertEqual(sum(item["scope"] == "current" for item in drivers), 24)
        self.assertEqual(sum(item["scope"] == "legacy" for item in drivers), 24)

    def test_remaining_47_excludes_completed_albon(self):
        drivers = manager.filter_discovery_drivers(
            manager.load_catalog(), exclude_slugs="alexander-albon"
        )
        self.assertEqual(len(drivers), 47)
        self.assertEqual(sum(d["scope"] == "current" for d in drivers), 23)
        self.assertEqual(sum(d["scope"] == "legacy" for d in drivers), 24)
        self.assertNotIn("alexander-albon", {d["slug"] for d in drivers})

    def test_driver_scope_and_include_filters_compose(self):
        drivers = manager.filter_discovery_drivers(
            manager.load_catalog(), scope="current",
            include_slugs="isack-hadjar, kimi-antonelli",
            exclude_slugs="kimi-antonelli",
        )
        self.assertEqual([d["slug"] for d in drivers], ["isack-hadjar"])

    def test_unknown_driver_slug_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "Unknown driver slug"):
            manager.filter_discovery_drivers(manager.load_catalog(), exclude_slugs="not-a-driver")

    def test_manifest_relative_image_path_resolves_to_frontend_library(self):
        final_path = manager.IMAGE_DIR / "current" / "isack-hadjar" / "profile.jpg"
        relative = manager.backend_relative_image_path(final_path)
        self.assertEqual(relative, "../frontend/public/driver-images/current/isack-hadjar/profile.jpg")
        self.assertEqual((manager.BACKEND_DIR / relative).resolve(), final_path.resolve())


class IdentityTests(unittest.TestCase):
    def test_alex_albon_alias_matches_alexander_albon_catalogue_entry(self):
        driver = next(d for d in manager.load_catalog() if d["name"] == "Alexander Albon")
        self.assertIn("Alex Albon", manager.driver_name_variants(driver))
        self.assertEqual(manager.identity_score(driver["name"], "Alex Albon at the 2024 Formula One Grand Prix", driver.get("aliases", [])), 1.0)

    def test_distinctive_five_letter_surname_with_racing_context_is_accepted(self):
        self.assertGreater(manager.identity_score("Alexander Albon", "Albon at the Formula One Grand Prix"), 0.7)

    def test_broad_queries_precede_slot_hints(self):
        driver = next(d for d in manager.load_catalog() if d["name"] == "Alexander Albon")
        queries = manager.build_search_queries(driver, "gallery-1")
        self.assertEqual(queries[0], "Alexander Albon")
        self.assertIn("Alex Albon", queries)
        self.assertIn("Alexander Albon race", queries)

    def test_full_identity_match(self):
        self.assertEqual(manager.identity_score("Isack Hadjar", "File: Isack Hadjar at the 2026 Australian Grand Prix"), 1.0)

    def test_unrelated_driver_is_rejected(self):
        self.assertEqual(manager.identity_score("Gilles Villeneuve", "Lewis Hamilton at the Canadian Grand Prix"), 0.0)

    def test_ambiguous_short_surname_is_rejected(self):
        self.assertEqual(manager.identity_score("Graham Hill", "Hill at Formula One Grand Prix"), 0.0)

    def test_distinctive_surname_with_f1_context_is_accepted(self):
        self.assertGreater(manager.identity_score("Max Verstappen", "Verstappen at Formula One Grand Prix"), 0.7)


class LicenceTests(unittest.TestCase):
    def test_openverse_licence_allowlist(self):
        self.assertTrue(manager.licence_allowed("by"))
        self.assertTrue(manager.licence_allowed("by-sa"))
        self.assertTrue(manager.licence_allowed("cc0"))
        self.assertTrue(manager.licence_allowed("Public Domain Mark 1.0"))
        self.assertFalse(manager.licence_allowed("by-nc"))
        self.assertFalse(manager.licence_allowed("by-nd"))

    def test_commons_licence_labels(self):
        self.assertTrue(manager.commons_licence_allowed("CC BY-SA 4.0"))
        self.assertTrue(manager.commons_licence_allowed("Creative Commons Attribution 4.0 International"))
        self.assertTrue(manager.commons_licence_allowed("Attribution-ShareAlike License"))
        self.assertFalse(manager.commons_licence_allowed("CC BY-NC-SA 4.0"))
        self.assertFalse(manager.commons_licence_allowed("CC BY-ND 4.0"))


    def test_provider_order_has_no_paid_or_keyed_photo_api(self):
        self.assertEqual(manager.PROVIDER_ORDER, ("openverse", "commons"))
        source_text = SCRIPT.read_text(encoding="utf-8").lower()
        self.assertNotIn("flickr_api_key", source_text)
        self.assertNotIn("www.flickr.com/services/rest", source_text)
        self.assertNotIn("def search_flickr", source_text)

    def test_removed_provider_and_hosts_are_rejected(self):
        self.assertTrue(manager.is_excluded_image_source("Flickr", "https://live.staticflickr.com/image.jpg"))
        self.assertTrue(manager.is_excluded_image_source("Openverse Wikimedia Commons", "https://images.example/image.jpg"))
        self.assertFalse(manager.is_excluded_image_source("Openverse IndependentArchive", "https://images.example/image.jpg"))

    def test_openverse_request_does_not_send_unvalidated_excluded_source(self):
        driver = {"scope": "current", "name": "Alexander Albon", "slug": "alexander-albon"}
        captured = {}
        def fake_request_json(session, provider, url, params, **kwargs):
            captured.update(params)
            return {"results": []}
        with patch.object(manager, "request_json", side_effect=fake_request_json):
            rows = manager.search_openverse(object(), driver, "profile", "Alexander Albon Formula One driver portrait", 8)
        self.assertEqual(rows, [])
        self.assertNotIn("excluded_source", captured)
        self.assertNotIn("size", captured)
        self.assertEqual(captured["page_size"], 8)
        self.assertEqual(captured["category"], "photograph")

    def test_openverse_reports_raw_and_accepted_counts(self):
        driver = {"scope": "current", "name": "Alexander Albon", "slug": "alexander-albon"}
        stats = {}
        payload = {"results": [
            {"provider": "Openverse", "source": "IndependentArchive", "title": "Alexander Albon portrait", "creator": "Photographer", "license": "by", "license_url": "https://creativecommons.org/licenses/by/4.0/", "thumbnail": "https://images.example/thumb.jpg", "url": "https://images.example/photo.jpg", "foreign_landing_url": "https://archive.example/photo/1", "filetype": "jpg", "width": 1200, "height": 800}
        ]}
        with patch.object(manager, "request_json", return_value=payload):
            rows = manager.search_openverse(object(), driver, "profile", "Alexander Albon", 8, stats)
        self.assertEqual(len(rows), 1)
        self.assertEqual(stats, {"raw": 1, "accepted": 1})

    def test_commons_uses_original_image_url_and_thumbnail_for_preview(self):
        driver = {"scope": "current", "name": "Alexander Albon", "slug": "alexander-albon", "aliases": ["Alex Albon"]}
        payload = {"query": {"pages": [{
            "title": "File:Alex Albon.jpg",
            "categories": [{"title": "Category:Alexander Albon"}],
            "imageinfo": [{
                "url": "https://upload.wikimedia.org/original.jpg",
                "thumburl": "https://upload.wikimedia.org/thumb/1800px-original.jpg",
                "mime": "image/jpeg", "thumbmime": "image/jpeg",
                "width": 5472, "height": 3080, "thumbwidth": 1800, "thumbheight": 1012,
                "extmetadata": {
                    "LicenseShortName": {"value": "CC BY-SA 4.0"},
                    "UsageTerms": {"value": "CC BY-SA 4.0"},
                    "LicenseUrl": {"value": "https://creativecommons.org/licenses/by-sa/4.0/"},
                    "Artist": {"value": "Photographer"},
                },
            }],
        }]}}
        with patch.object(manager, "request_json", return_value=payload):
            rows = manager.search_commons(object(), driver, "profile", "Alexander Albon", 8)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["Image URL"], "https://upload.wikimedia.org/original.jpg")
        self.assertEqual(rows[0]["Preview URL"], "https://upload.wikimedia.org/thumb/1800px-original.jpg")

    def test_openverse_filters_wikimedia_and_flickr_indexed_results(self):
        driver = {"scope": "current", "name": "Isack Hadjar", "slug": "isack-hadjar"}
        def fake_request_json(*args, **kwargs):
            return {"results": [
                {"provider": "Openverse", "source": "IndependentArchive", "title": "Isack Hadjar portrait", "creator": "Photographer", "license": "by", "license_url": "https://creativecommons.org/licenses/by/4.0/", "thumbnail": "https://images.example/thumb.jpg", "url": "https://images.example/photo.jpg", "foreign_landing_url": "https://archive.example/photo/1", "filetype": "jpg", "width": 1200, "height": 800},
                {"provider": "Flickr", "source": "Flickr", "title": "Isack Hadjar portrait", "creator": "Photographer", "license": "by", "thumbnail": "https://live.staticflickr.com/thumb.jpg", "url": "https://live.staticflickr.com/photo.jpg", "foreign_landing_url": "https://www.flickr.com/photos/owner/1", "filetype": "jpg"},
                {"provider": "Wikimedia Commons", "source": "Wikimedia Commons", "title": "Isack Hadjar portrait", "creator": "Photographer", "license": "by", "thumbnail": "https://upload.wikimedia.org/thumb.jpg", "url": "https://upload.wikimedia.org/photo.jpg", "foreign_landing_url": "https://commons.wikimedia.org/wiki/File:Example", "filetype": "jpg"},
            ]}
        with patch.object(manager, "request_json", side_effect=fake_request_json):
            rows = manager.search_openverse(object(), driver, "profile", "Isack Hadjar portrait", 10)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["Source Provider"], "IndependentArchive")

    def test_public_domain_mark_can_be_kept_without_creator_name(self):
        driver = {"name": "Isack Hadjar", "slug": "isack-hadjar"}
        item = manager.make_candidate(
            scope="current", driver=driver, slot="profile", search_provider="Openverse",
            source_provider="example", title="Isack Hadjar portrait", attribution="",
            license_name="Public Domain Mark 1.0", license_url="https://creativecommons.org/publicdomain/mark/1.0/",
            preview_url="https://images.example/preview.jpg", image_url="https://images.example/full.jpg",
            source_url="https://source.example/photo/1", mime_type="image/jpeg",
            query="Isack Hadjar portrait", identity_text="Isack Hadjar Formula One portrait",
        )
        self.assertIsNotNone(item)
        self.assertEqual(item["Attribution"], "Creator not listed by source")




class DiscoveryProviderSelectionTests(unittest.TestCase):
    def test_discover_parser_allows_commons_only_mode(self):
        args = manager.build_parser().parse_args([
            "discover", "--providers", "commons", "--contact", "mailto:trackside@example.org"
        ])
        self.assertEqual(args.providers, ["commons"])

    def test_commons_only_requires_contact_before_search(self):
        args = manager.build_parser().parse_args([
            "discover", "--providers", "commons", "--limit-drivers", "1"
        ])
        with patch.object(manager, "load_environment"), patch.dict(os.environ, {"TRACKSIDE_CONTACT": ""}, clear=False):
            with self.assertRaisesRegex(SystemExit, "no contact was supplied"):
                manager.command_discover(args)

    def test_slot_search_skips_openverse_when_commons_only_selected(self):
        driver = next(d for d in manager.load_catalog() if d["slug"] == "charles-leclerc")
        args = SimpleNamespace(
            providers=["commons"], contact="mailto:trackside@example.org",
            per_provider=8, candidates_per_slot=4, minimum_hosts=1, delay=0,
        )
        with patch.object(manager, "search_openverse") as openverse, \
             patch.object(manager, "search_commons", return_value=[]) as commons, \
             patch.object(manager.time, "sleep"):
            candidates, attempted, errors, queries, stats = manager.search_for_slot(
                manager.new_session(args.contact), driver, "profile", args, set()
            )
        openverse.assert_not_called()
        self.assertGreater(commons.call_count, 0)
        self.assertEqual(attempted, ["commons"])
        self.assertEqual(candidates, [])

class CandidateTests(unittest.TestCase):
    def test_candidates_prefer_different_hosts(self):
        rows = [
            {"Candidate ID": "a", "Source Host": "cdn-a.example", "Source URL": "a", "Image URL": "a", "Identity Score": "1", "Slot Score": "1", "Attribution": "A"},
            {"Candidate ID": "b", "Source Host": "cdn-a.example", "Source URL": "b", "Image URL": "b", "Identity Score": "1", "Slot Score": "1", "Attribution": "B"},
            {"Candidate ID": "c", "Source Host": "cdn-b.example", "Source URL": "c", "Image URL": "c", "Identity Score": "0.9", "Slot Score": "0.4", "Attribution": "C"},
        ]
        selected = manager.choose_diverse_candidates(rows, 2)
        self.assertEqual({x["Source Host"] for x in selected}, {"cdn-a.example", "cdn-b.example"})

    def test_image_payload_mime_signature(self):
        jpeg = b"\xff\xd8\xff" + b"x" * 1500
        body, mime = manager.validate_image_bytes(jpeg, "image/jpeg; charset=binary")
        self.assertEqual(mime, "image/jpeg")
        self.assertEqual(body, jpeg)
        with self.assertRaises(ValueError):
            manager.validate_image_bytes(b"<html>" + b"x" * 1500, "text/html")


class ProviderErrorDetailTests(unittest.TestCase):
    def test_http_400_keeps_json_validation_message(self):
        class FakeResponse:
            status_code = 400
            headers = {}
            def __enter__(self): return self
            def __exit__(self, *args): return False
            def raise_for_status(self):
                import requests
                raise requests.HTTPError("400 Client Error")
            def json(self): return {"detail": "Unknown source slug"}
        class FakeSession:
            def get(self, *args, **kwargs): return FakeResponse()
        with self.assertRaises(manager.ProviderError) as caught:
            manager.request_json(FakeSession(), "openverse", "https://api.example", {})
        self.assertEqual(caught.exception.status, 400)
        self.assertIn("Unknown source slug", str(caught.exception))

class ProviderCredentialTests(unittest.TestCase):
    def test_openverse_token_is_not_attached_to_global_session(self):
        with patch.dict(os.environ, {"OPENVERSE_ACCESS_TOKEN": "test-secret"}):
            session = manager.new_session("")
        self.assertNotIn("Authorization", session.headers)


class ApprovedCandidateFilterTests(unittest.TestCase):
    def test_flickr_approved_rows_are_filtered_but_commons_is_kept(self):
        with tempfile.TemporaryDirectory(prefix="image-manager-approved-") as temp_name:
            csv_path = Path(temp_name) / "approved_candidates.csv"
            rows = []
            for provider, source_host, image_url, source_url in (
                ("Flickr", "live.staticflickr.com", "https://live.staticflickr.com/photo.jpg", "https://www.flickr.com/photos/owner/1"),
                ("Openverse", "images.example", "https://images.example/photo.jpg", "https://archive.example/photo/1"),
                ("Wikimedia Commons", "upload.wikimedia.org", "https://upload.wikimedia.org/photo.jpg", "https://commons.wikimedia.org/wiki/File:Example"),
            ):
                row = {field: "" for field in manager.CSV_FIELDS}
                row.update({"Use": "YES", "Search Provider": provider, "Source Provider": provider,
                            "Source Host": source_host, "Image URL": image_url,
                            "Preview URL": image_url, "Source URL": source_url})
                rows.append(row)
            with csv_path.open("w", newline="", encoding="utf-8-sig") as handle:
                writer = csv.DictWriter(handle, fieldnames=manager.CSV_FIELDS)
                writer.writeheader()
                writer.writerows(rows)
            selected = manager.read_approved(csv_path)
            self.assertEqual(len(selected), 2)
            self.assertEqual({r["Search Provider"] for r in selected}, {"Openverse", "Wikimedia Commons"})

    def test_all_six_commons_rows_from_albon_approval_are_eligible(self):
        with tempfile.TemporaryDirectory(prefix="image-manager-albon-approved-") as temp_name:
            csv_path = Path(temp_name) / "approved_candidates.csv"
            rows = []
            slots = ["profile", "gallery-1", "gallery-2", "gallery-3", "gallery-4", "gallery-5"]
            for i, slot in enumerate(slots):
                image_url = f"https://upload.wikimedia.org/wikipedia/commons/example-{i}.jpg"
                row = {field: "" for field in manager.CSV_FIELDS}
                row.update({"Use": "YES", "Scope": "current", "Driver": "Alexander Albon",
                            "Driver Slug": "alexander-albon", "Slot": slot,
                            "Search Provider": "Wikimedia Commons", "Source Provider": "Wikimedia Commons",
                            "Source Host": "upload.wikimedia.org", "Image URL": image_url,
                            "Preview URL": image_url, "Source URL": f"https://commons.wikimedia.org/wiki/File:Example_{i}"})
                rows.append(row)
            with csv_path.open("w", newline="", encoding="utf-8-sig") as handle:
                writer = csv.DictWriter(handle, fieldnames=manager.CSV_FIELDS)
                writer.writeheader()
                writer.writerows(rows)
            selected = manager.read_approved(csv_path)
            self.assertEqual(len(selected), 6)
            self.assertTrue(all(r["Search Provider"] == "Wikimedia Commons" for r in selected))


class RetryAfterTests(unittest.TestCase):
    def test_delta_seconds(self):
        self.assertEqual(manager.parse_retry_after("17"), 17.0)

    def test_http_date(self):
        future = datetime.now(timezone.utc) + timedelta(seconds=90)
        parsed = manager.parse_retry_after(format_datetime(future, usegmt=True))
        self.assertIsNotNone(parsed)
        self.assertGreater(parsed, 0)
        self.assertLessEqual(parsed, 90)


class StageFallbackTests(unittest.TestCase):
    def test_commons_original_429_falls_back_to_thumb_host(self):
        jpeg = b"\xff\xd8\xff" + b"x" * 1500

        class FakeResponse:
            def __init__(self, url, status, headers=None):
                self.url = url
                self.status_code = status
                self.headers = headers or {}
            def __enter__(self): return self
            def __exit__(self, *args): return False
            def raise_for_status(self):
                if self.status_code >= 400:
                    import requests
                    raise requests.HTTPError(f"HTTP {self.status_code}")
            def iter_content(self, chunk_size=128 * 1024):
                yield jpeg

        class FakeSession:
            def __init__(self): self.calls = []
            def get(self, url, **kwargs):
                self.calls.append(url)
                if "upload.wikimedia.org" in url:
                    return FakeResponse(url, 429, {"Retry-After": "10"})
                return FakeResponse(url, 200, {"Content-Type": "image/jpeg"})

        session = FakeSession()
        blocked = {}
        candidate = {
            "Image URL": "https://upload.wikimedia.org/wikipedia/commons/original.jpg",
            "Preview URL": "https://thumb.wikimedia.org/wikipedia/commons/thumb/original/1920px-original.jpg",
        }
        body, mime, downloaded_url, downloaded_host, failures = manager.download_candidate(session, candidate, blocked)
        self.assertEqual(body, jpeg)
        self.assertEqual(mime, "image/jpeg")
        self.assertEqual(downloaded_host, "thumb.wikimedia.org")
        self.assertEqual(downloaded_url, candidate["Preview URL"])
        self.assertIn("upload.wikimedia.org", blocked)
        self.assertEqual(len(session.calls), 2)
        self.assertTrue(any("HTTP 429" in item for item in failures))

    def test_429_host_is_skipped_and_second_host_is_used(self):
        root = manager.ROOT
        with tempfile.TemporaryDirectory(prefix="image-manager-test-", dir=root) as temp_name:
            temp = Path(temp_name)
            work = temp / "work"
            stage_dir = work / "staging"
            report = work / "stage_report.csv"
            staged_review = work / "staged_review.html"
            approved = temp / "approved_candidates.csv"

            rows = []
            for rank, host in ((1, "cdn-a.example"), (2, "cdn-b.example")):
                row = {field: "" for field in manager.CSV_FIELDS}
                row.update({
                    "Candidate ID": f"candidate-{rank}", "Scope": "current", "Driver": "Isack Hadjar",
                    "Driver Slug": "isack-hadjar", "Slot": "profile", "Candidate Rank": str(rank),
                    "Use": "YES", "Search Provider": "Openverse", "Source Provider": "example",
                    "Source Host": host, "Title": f"Isack Hadjar portrait {rank}",
                    "Attribution": "Photographer", "License": "CC BY 4.0",
                    "License URL": "https://creativecommons.org/licenses/by/4.0/",
                    "Preview URL": f"https://{host}/preview.jpg", "Image URL": f"https://{host}/profile.jpg",
                    "Source URL": f"https://source.example/{rank}", "Mime Type": "image/jpeg",
                })
                rows.append(row)
            with approved.open("w", newline="", encoding="utf-8-sig") as handle:
                writer = csv.DictWriter(handle, fieldnames=manager.CSV_FIELDS)
                writer.writeheader()
                writer.writerows(rows)

            jpeg = b"\xff\xd8\xff" + b"x" * 1500
            args = SimpleNamespace(approved=approved, contact="")
            with patch.object(manager, "WORK_DIR", work), \
                 patch.object(manager, "STAGING_DIR", stage_dir), \
                 patch.object(manager, "STAGE_REPORT", report), \
                 patch.object(manager, "STAGED_REVIEW_HTML", staged_review), \
                 patch.object(manager, "load_environment"), \
                 patch.object(manager, "new_session", return_value=object()), \
                 patch.object(manager, "download_candidate", side_effect=[manager.HostRateLimited("cdn-a.example", 25), (jpeg, "image/jpeg", "https://cdn-b.example/profile.jpg", "cdn-b.example", [])]):
                result = manager.command_stage(args)

            self.assertEqual(result, 0)
            staged_rows, _ = manager.read_csv(report)
            self.assertEqual(len(staged_rows), 1)
            self.assertEqual(staged_rows[0]["Download Status"], "STAGED_OK")
            self.assertEqual(staged_rows[0]["Source Host"], "cdn-b.example")
            self.assertIn("HTTP 429", staged_rows[0]["Download Error"])
            self.assertTrue((root / staged_rows[0]["Staged File"]).is_file())


if __name__ == "__main__":
    unittest.main(verbosity=2)
