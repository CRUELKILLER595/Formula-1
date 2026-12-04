import unittest

from services.profile_payload import without_gallery_fields


class ProfilePayloadTests(unittest.TestCase):
    def test_removes_known_gallery_fields_recursively(self):
        source = {
            "name": "Example Driver",
            "imageUrl": "https://example.test/portrait.jpg",
            "imageurl": "/static/portrait.png",
            "logoUrl": "/static/logo.png",
            "galleryImages": [{"url": "https://example.test/1.jpg"}],
            "photo_gallery": ["https://example.test/2.jpg"],
            "images": ["https://example.test/3.jpg"],
            "career": {"wins": 2, "mediaGallery": ["x"]},
        }
        result = without_gallery_fields(source)
        self.assertEqual(result["name"], "Example Driver")
        self.assertEqual(result["imageUrl"], source["imageUrl"])
        self.assertEqual(result["imageurl"], source["imageurl"])
        self.assertEqual(result["logoUrl"], source["logoUrl"])
        self.assertNotIn("galleryImages", result)
        self.assertNotIn("photo_gallery", result)
        self.assertNotIn("images", result)
        self.assertNotIn("mediaGallery", result["career"])
        self.assertEqual(result["career"]["wins"], 2)
        self.assertIn("galleryImages", source, "The original Firestore payload must not be mutated")

    def test_keeps_circuit_layout_and_regular_profile_image(self):
        source = {
            "name": "Albert Park",
            "imageUrl": "/static/images/circuits/albert_park.webp",
            "trackLayout": {"turns": 14},
            "gallery": ["legacy"],
        }
        result = without_gallery_fields(source)
        self.assertEqual(result["imageUrl"], source["imageUrl"])
        self.assertEqual(result["trackLayout"], {"turns": 14})
        self.assertNotIn("gallery", result)

    def test_supports_lists_and_tuples(self):
        result = without_gallery_fields(({"images": [1], "value": 4},))
        self.assertEqual(result, [{"value": 4}])


if __name__ == "__main__":
    unittest.main()
