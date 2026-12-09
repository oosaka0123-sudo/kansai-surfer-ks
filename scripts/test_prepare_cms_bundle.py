import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
import zipfile

from prepare_cms_bundle import encoded, save_bundle, transaction


class BundleTests(unittest.TestCase):
    def setUp(self):
        self.draft = dict(slug="2026-12-31-wave-forecast-20270101", date="2026.12.31",
                          title="Test title", excerpt="Test excerpt", body="Test body",
                          category="forecast", region="", status="draft")
        self.row = dict(self.draft, htmlBody="<p>Test body</p>", thumb="", status="published")
        self.index = [{"slug":"old-post","status":"published","private-extension": [1,2]}]
        self.post = b"<?php echo 'independent renderer fixture';"
        self.digest = hashlib.sha256(self.post).hexdigest()

    def build(self):
        return transaction(encoded(self.index), encoded(self.draft), encoded(self.row),
                           self.post, self.digest)

    def test_exact_path_pair_and_rollback(self):
        m, payload = self.build()
        post_path = m["target_paths"][0]
        with zipfile.ZipFile(io.BytesIO(payload)) as z:
            self.assertEqual(set(z.namelist()), {"manifest.json",post_path,"articles.json","rollback/articles.json"})
            self.assertEqual(z.read(post_path), self.post)
            self.assertEqual(json.loads(z.read("articles.json")), [self.row, *self.index])
            self.assertEqual(z.read("rollback/articles.json"), encoded(self.index))
        self.assertEqual(m["target_date"],"2027-01-01")
        self.assertEqual(m["state"],"review-only")

    def test_duplicate_rejected_case_insensitively(self):
        self.index.append({"slug": self.draft["slug"].upper()})
        with self.assertRaisesRegex(ValueError,"existing article"): self.build()

    def test_modified_renderer_metadata_rejected(self):
        self.row["body"] = "different draft"
        with self.assertRaisesRegex(ValueError,"changed"): self.build()

    def test_mismatched_review_hash_rejected(self):
        self.digest = "0"*64
        with self.assertRaisesRegex(ValueError,"reviewed PHP"): self.build()

    def test_bad_date_rejected(self):
        self.draft["date"] = "2027.01.01"
        with self.assertRaisesRegex(ValueError,"dates"): self.build()

    def test_no_overwrite_and_no_partial_pair(self):
        m, data = self.build()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            first = save_bundle(root,m["slug"],data,())
            self.assertEqual(save_bundle(root,m["slug"],data,()), first)
            with self.assertRaisesRegex(ValueError,"overwrite"):
                save_bundle(root,m["slug"],b"conflict",())
            self.assertEqual(first.read_bytes(),data)
            self.assertEqual(list(root.iterdir()),[first])

    def test_production_index_dir_rejected(self):
        m, data = self.build()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "articles.json").write_text("[]")
            with self.assertRaisesRegex(ValueError,"private staging"):
                save_bundle(root,m["slug"],data,())

    def test_duplicate_json_key_rejected(self):
        with self.assertRaisesRegex(ValueError,"duplicate JSON key"):
            transaction(b'[{"slug":"older","slug":"other"}]', encoded(self.draft),
                        encoded(self.row), self.post, self.digest)


if __name__ == "__main__":
    unittest.main()
