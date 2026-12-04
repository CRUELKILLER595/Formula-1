import sys
import unittest
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))

from services.translation_parser import parse_translations  # noqa: E402


class TranslationParseTests(unittest.TestCase):
    def test_parse_json_object(self):
        self.assertEqual(
            parse_translations('{"translations":["नमस्ते","दौड़"]}', 2),
            ["नमस्ते", "दौड़"],
        )

    def test_parse_json_fenced_response(self):
        self.assertEqual(
            parse_translations('```json\n{"translations":["नमस्ते"]}\n```', 1),
            ["नमस्ते"],
        )

    def test_reject_wrong_item_count(self):
        with self.assertRaises(ValueError):
            parse_translations('{"translations":["एक"]}', 2)


if __name__ == "__main__":
    unittest.main()
