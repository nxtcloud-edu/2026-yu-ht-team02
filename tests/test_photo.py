"""photo 값을 화면 주소로 바꾸는 규칙을 확인한다(DB 없이)."""
import pathlib
import sys
import unittest
sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))
import db  # noqa: E402
class PhotoUrlTest(unittest.TestCase):
    def test_uploaded_file_name_goes_under_uploads(self):
        self.assertEqual(db.photo_url("0123456789abcdef.png"), "/uploads/0123456789abcdef.png")
    def test_external_url_is_kept_as_is(self):
        for url in ("http://13.125.243.138/images/products/30.jpg", "https://cdn.example.com/a/b.webp"):
            with self.subTest(url=url):
                self.assertEqual(db.photo_url(url), url)
    def test_empty_means_no_photo(self):
        for empty in (None, ""):
            with self.subTest(value=empty):
                self.assertIsNone(db.photo_url(empty))
    def test_name_that_only_looks_like_a_url_gets_the_prefix(self):
        self.assertEqual(db.photo_url("httpfile.png"), "/uploads/httpfile.png")
if __name__ == "__main__":
    unittest.main()
