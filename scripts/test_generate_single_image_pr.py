#!/usr/bin/env python3
"""Unit tests for scripts/generate_single_image_pr.py."""
from __future__ import annotations

import base64
import io
import json
import pathlib
import tempfile
import unittest
import urllib.error

import scripts.generate_single_image_pr as gsi


def _tiny_png_bytes() -> bytes:
    from PIL import Image

    buf = io.BytesIO()
    Image.new("RGB", (64, 64), (20, 40, 60)).save(buf, format="PNG")
    return buf.getvalue()


class _FakeResponse:
    def __init__(self, payload: bytes) -> None:
        self._payload = payload

    def read(self) -> bytes:
        return self._payload

    def __enter__(self) -> "_FakeResponse":
        return self

    def __exit__(self, *args: object) -> None:
        return None


class GenerateSingleImagePrTests(unittest.TestCase):
    def test_validate_target_path_allows_whitelisted_webp(self) -> None:
        self.assertEqual(
            str(gsi.validate_target_path("blog-morning/img/2027-01-02-wave-today-20270102.webp")),
            "blog-morning/img/2027-01-02-wave-today-20270102.webp",
        )
        self.assertEqual(
            str(gsi.validate_target_path("ks-morning-wave/assets/writer/avatar.webp")),
            "ks-morning-wave/assets/writer/avatar.webp",
        )
        self.assertEqual(
            str(gsi.validate_target_path("ks-writer-forecast/assets/spots/ikumi/01.webp")),
            "ks-writer-forecast/assets/spots/ikumi/01.webp",
        )

    def test_validate_target_path_rejects_traversal_and_other_paths(self) -> None:
        bad_paths = [
            "../secret.webp",
            "/etc/passwd.webp",
            "index.html",
            "blog-morning/img/../other.webp",
            "scripts/foo.webp",
            "blog-morning/img/test.png",
            "blog-morning\\img\\test.webp",
        ]
        for bad in bad_paths:
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    gsi.validate_target_path(bad)

    def test_validate_model_allowlist(self) -> None:
        self.assertEqual(gsi.validate_model(""), gsi.DEFAULT_MODEL)
        self.assertEqual(gsi.validate_model("gemini-2.5-flash-image"), "gemini-2.5-flash-image")
        self.assertEqual(gsi.validate_model("gemini-3.1-flash-image"), "gemini-3.1-flash-image")
        with self.assertRaises(ValueError):
            gsi.validate_model("unknown-expensive-model")

    def test_call_gemini_once_makes_single_request_with_header_key(self) -> None:
        img_bytes = _tiny_png_bytes()
        calls: list[object] = []

        def fake_opener(req: object, timeout: int = 0) -> _FakeResponse:
            calls.append(req)
            body = {
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {
                                    "inlineData": {
                                        "mimeType": "image/png",
                                        "data": base64.b64encode(img_bytes).decode("ascii"),
                                    }
                                }
                            ]
                        }
                    }
                ]
            }
            return _FakeResponse(json.dumps(body).encode("utf-8"))

        out = gsi.call_gemini_once(
            "TEST_DUMMY_KEY_DO_NOT_LOG",
            "gemini-2.5-flash-image",
            "Kansai dark sand beach morning",
            opener=fake_opener,
        )
        self.assertEqual(len(calls), 1)
        self.assertEqual(out, img_bytes)
        req = calls[0]
        # Key must be in header, never in URL query string.
        self.assertNotIn("TEST_DUMMY_KEY_DO_NOT_LOG", req.full_url)  # type: ignore[attr-defined]
        self.assertEqual(req.get_header("X-goog-api-key"), "TEST_DUMMY_KEY_DO_NOT_LOG")  # type: ignore[attr-defined]

    def test_call_gemini_once_no_retry_and_redacts_error(self) -> None:
        calls = 0

        def failing_opener(req: object, timeout: int = 0) -> _FakeResponse:
            nonlocal calls
            calls += 1
            raise urllib.error.HTTPError(
                url="https://example.invalid",
                code=429,
                msg="SECRET_BODY_VALUE",
                hdrs=None,  # type: ignore[arg-type]
                fp=io.BytesIO(b"SECRET_BODY_VALUE"),
            )

        with self.assertRaises(RuntimeError) as ctx:
            gsi.call_gemini_once(
                "SECRET_KEY_VALUE",
                "gemini-2.5-flash-image",
                "test prompt",
                opener=failing_opener,
            )
        self.assertEqual(calls, 1)
        self.assertIn("HTTP 429", str(ctx.exception))
        self.assertNotIn("SECRET_KEY_VALUE", str(ctx.exception))
        self.assertNotIn("SECRET_BODY_VALUE", str(ctx.exception))

    def test_validate_ref_paths_allows_max_three_and_rejects_bad(self) -> None:
        self.assertEqual(gsi.validate_ref_paths(""), [])
        refs = gsi.validate_ref_paths(
            "ks-morning-wave/assets/writer/kiyama_reference_sheet.jpg, "
            "blog-morning/img/sample.webp"
        )
        self.assertEqual(len(refs), 2)
        with self.assertRaises(ValueError):
            gsi.validate_ref_paths(
                "blog-morning/img/1.webp blog-morning/img/2.webp "
                "blog-morning/img/3.webp blog-morning/img/4.webp"
            )
        with self.assertRaises(ValueError):
            gsi.validate_ref_paths("ks-morning-wave/assets/../secret.jpg")

    def test_call_gemini_once_includes_ref_images_as_inline_data(self) -> None:
        img_bytes = _tiny_png_bytes()
        captured_bodies: list[dict] = []

        def fake_opener(req: object, timeout: int = 0) -> _FakeResponse:
            captured_bodies.append(json.loads(req.data.decode("utf-8")))  # type: ignore[attr-defined]
            body = {
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {
                                    "inlineData": {
                                        "mimeType": "image/png",
                                        "data": base64.b64encode(img_bytes).decode("ascii"),
                                    }
                                }
                            ]
                        }
                    }
                ]
            }
            return _FakeResponse(json.dumps(body).encode("utf-8"))

        gsi.call_gemini_once(
            "TEST_DUMMY_KEY",
            "gemini-2.5-flash-image",
            "theatrical anime prompt",
            ref_images=[("image/jpeg", img_bytes)],
            opener=fake_opener,
        )
        parts = captured_bodies[0]["contents"][0]["parts"]
        self.assertEqual(len(parts), 2)
        self.assertEqual(parts[0]["inlineData"]["mimeType"], "image/jpeg")
        self.assertEqual(parts[1]["text"], "theatrical anime prompt")

    def test_convert_to_webp_produces_1200x675_within_limit(self) -> None:
        from PIL import Image

        with tempfile.TemporaryDirectory() as tmp:
            out = pathlib.Path(tmp) / "hero.webp"
            size = gsi.convert_to_webp(_tiny_png_bytes(), out)
            self.assertGreater(size, 0)
            self.assertLessEqual(size, gsi.DEFAULT_MAX_BYTES)
            with Image.open(out) as im:
                self.assertEqual(im.size, (1200, 675))
                self.assertEqual(im.format, "WEBP")


if __name__ == "__main__":
    unittest.main()
