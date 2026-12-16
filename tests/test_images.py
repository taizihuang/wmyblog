from __future__ import annotations

import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
POPUP_CSS = ROOT / "html" / "popup.css"
POPUP_SCRIPT = ROOT / "html" / "popup.js"


class ArticleImageTests(unittest.TestCase):
    def test_article_images_are_responsively_sized(self) -> None:
        css = POPUP_CSS.read_text(encoding="utf-8")
        self.assertIn(".POST img {", css)
        self.assertIn("width: auto !important;", css)
        self.assertIn("height: auto !important;", css)
        self.assertIn("max-height: min(70vh, 640px) !important;", css)
        self.assertIn("cursor: zoom-in;", css)

    def test_article_images_open_in_zoomable_popup(self) -> None:
        css = POPUP_CSS.read_text(encoding="utf-8")
        script = POPUP_SCRIPT.read_text(encoding="utf-8")
        self.assertIn(".IMAGE_POPUP {", css)
        self.assertIn(".IMAGE_POPUP.open {", css)
        self.assertIn("IMAGE_POPUP_IMAGE", css)
        self.assertIn("IMAGE_POPUP_IMAGE", script)
        self.assertIn("data-image-action=\"zoom-in\"", script)
        self.assertIn("data-image-action=\"zoom-out\"", script)
        self.assertIn("data-image-action=\"close\"", script)
        self.assertIn("event.preventDefault();", script)


if __name__ == "__main__":
    unittest.main()
