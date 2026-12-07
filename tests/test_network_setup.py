#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Offline checks for DoH fallback and the in-player settings writer."""
import io
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BACKEND = os.path.join(ROOT, "scripts", "trsub", "backend")
if BACKEND not in sys.path:
    sys.path.insert(0, BACKEND)

from core import Http, _DoHHTTPSConnection  # noqa: E402
from trsub import cmd_set_option  # noqa: E402


class FakeResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()


class NetworkSetupTests(unittest.TestCase):
    @mock.patch("urllib.request.urlopen")
    def test_doh_resolution_is_cached(self, urlopen):
        payload = {"Status": 0, "Answer": [{"name": "blocked.example", "type": 1,
                                             "TTL": 120, "data": "203.0.113.8"}]}
        urlopen.return_value = FakeResponse(json.dumps(payload).encode("utf-8"))
        client = Http({"dns_over_https": "cloudflare"})

        self.assertEqual(client._resolve_doh("blocked.example"), ["203.0.113.8"])
        self.assertEqual(client._resolve_doh("blocked.example"), ["203.0.113.8"])
        self.assertEqual(urlopen.call_count, 1)
        self.assertIn("cloudflare-dns.com/dns-query", urlopen.call_args.args[0].full_url)

    @mock.patch("core.socket.create_connection")
    def test_https_connection_uses_resolved_ip(self, create_connection):
        marker = object()
        create_connection.return_value = marker
        conn = _DoHHTTPSConnection("blocked.example", doh_resolver=lambda host: ["203.0.113.9"])
        self.assertIs(conn._create_connection(("blocked.example", 443), 4, None), marker)
        create_connection.assert_called_once_with(("203.0.113.9", 443), 4, None)

    def test_interactive_key_save_preserves_other_settings(self):
        with tempfile.TemporaryDirectory() as temp:
            config_dir = os.path.join(temp, "script-opts")
            os.makedirs(config_dir)
            config_path = os.path.join(config_dir, "trsub.conf")
            with open(config_path, "w", encoding="utf-8") as f:
                f.write("auto_search=no\n#subdl_api_key=\nproxy=http://127.0.0.1:8080\n")

            result = cmd_set_option({
                "option": "subdl_api_key", "value": "test-key-123", "config_path": config_path,
            })

            self.assertTrue(result["ok"], result)
            with open(config_path, encoding="utf-8") as f:
                contents = f.read()
            self.assertIn("auto_search=no", contents)
            self.assertIn("subdl_api_key=test-key-123", contents)
            self.assertIn("proxy=http://127.0.0.1:8080", contents)
            self.assertNotIn("#subdl_api_key=", contents)

    def test_proxy_and_doh_values_are_validated(self):
        with tempfile.TemporaryDirectory() as temp:
            config_path = os.path.join(temp, "script-opts", "trsub.conf")
            bad_doh = cmd_set_option({"option": "dns_over_https", "value": "invalid", "config_path": config_path})
            bad_proxy = cmd_set_option({"option": "proxy", "value": "socks5://localhost:1080", "config_path": config_path})
            self.assertFalse(bad_doh["ok"])
            self.assertFalse(bad_proxy["ok"])


if __name__ == "__main__":
    unittest.main()
