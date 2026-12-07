#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Offline tests for provider paths that need a graceful fallback."""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BACKEND = os.path.join(ROOT, "scripts", "trsub", "backend")
if BACKEND not in sys.path:
    sys.path.insert(0, BACKEND)

from core import HttpError, parse_media  # noqa: E402
from providers import onsraman  # noqa: E402


class FakeHttp:
    def __init__(self, rss):
        self.rss = rss
        self.urls = []

    def get_json(self, url, **kwargs):
        self.urls.append(url)
        raise HttpError(403, url, b"access denied")

    def get(self, url, **kwargs):
        self.urls.append(url)
        return type("Response", (), {"body": self.rss})()


class ProviderFallbackTests(unittest.TestCase):
    def test_onsraman_uses_public_rss_when_wordpress_api_returns_403(self):
        rss = b'''<?xml version="1.0"?><rss><channel><item>
          <title>Ballerina (2025) Turkce Altyazi</title>
          <link>https://onsraman.wordpress.com/ballerina-2025/</link>
          <pubDate>Mon, 01 Dec 2025 12:00:00 GMT</pubDate>
          <description><![CDATA[Altyazi yazisi]]></description>
        </item></channel></rss>'''
        http = FakeHttp(rss)
        query = parse_media({"filename": "Ballerina.2025.mkv", "title_override": "Ballerina 2025"})

        items = onsraman.search(http, query, {})

        self.assertEqual(len(items), 1)
        self.assertTrue(items[0]["browser_only"])
        self.assertEqual(items[0]["page"], "https://onsraman.wordpress.com/ballerina-2025/")
        self.assertIn("feed=rss2", http.urls[-1])


if __name__ == "__main__":
    unittest.main()
