from pathlib import Path

from django.contrib.staticfiles import finders
from django.test import SimpleTestCase


class StaticAssetsTests(SimpleTestCase):
    def test_custom_css_is_discoverable(self):
        css_path = finders.find("css/style.css")

        self.assertIsNotNone(css_path)
        self.assertTrue(Path(css_path).is_file())

    def test_theme_javascript_is_discoverable(self):
        js_path = finders.find("js/theme.js")

        self.assertIsNotNone(js_path)
        self.assertTrue(Path(js_path).is_file())