"""Tests for preventing credentials from entering local audit reports."""

from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path

import yaml


PROJECT_ROOT = Path(__file__).resolve().parents[1]
MODULE_PATH = PROJECT_ROOT / "filter_plugins" / "sanitize_netplan.py"
SPEC = importlib.util.spec_from_file_location("sanitize_netplan", MODULE_PATH)
assert SPEC is not None and SPEC.loader is not None
sanitize_netplan = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(sanitize_netplan)


class SanitizeNetplanTests(unittest.TestCase):
    def test_redacts_nested_credentials_and_preserves_network_details(self) -> None:
        source = """
network:
  version: 2
  wifis:
    wlan0:
      addresses: [192.168.50.11/24]
      access-points:
        SOTON-IoT:
          password: top-secret-password
          auth:
            key-management: psk
            private-key: private-material
          credentials: nested-credentials
      optional-token: one-use-token
  tunnels:
    wg0:
      key: wireguard-private-key
      peers:
        - keys:
            public: safe-public-key
            shared: wireguard-shared-key
"""

        result = sanitize_netplan.sanitize_netplan_yaml(source)
        parsed = yaml.safe_load(result)

        wlan = parsed["network"]["wifis"]["wlan0"]
        access_point = wlan["access-points"]["SOTON-IoT"]
        self.assertEqual(wlan["addresses"], ["192.168.50.11/24"])
        self.assertEqual(access_point["password"], "REDACTED")
        self.assertEqual(access_point["auth"]["key-management"], "psk")
        self.assertEqual(access_point["auth"]["private-key"], "REDACTED")
        self.assertEqual(access_point["credentials"], "REDACTED")
        self.assertEqual(wlan["optional-token"], "REDACTED")
        tunnel = parsed["network"]["tunnels"]["wg0"]
        self.assertEqual(tunnel["key"], "REDACTED")
        self.assertEqual(tunnel["peers"][0]["keys"]["public"], "safe-public-key")
        self.assertEqual(tunnel["peers"][0]["keys"]["shared"], "REDACTED")
        self.assertNotIn("top-secret-password", result)
        self.assertNotIn("private-material", result)
        self.assertNotIn("nested-credentials", result)
        self.assertNotIn("one-use-token", result)
        self.assertNotIn("wireguard-private-key", result)
        self.assertNotIn("wireguard-shared-key", result)

    def test_omits_malformed_content_without_echoing_it(self) -> None:
        source = "password: secret-that-must-not-leak\n  invalid-indentation: true\n"

        result = sanitize_netplan.sanitize_netplan_yaml(source)

        self.assertEqual(result, sanitize_netplan.OMITTED_DOCUMENT)
        self.assertNotIn("secret-that-must-not-leak", result)

    def test_omits_non_mapping_documents(self) -> None:
        for source in ("", "plain text", "- password: secret"):
            with self.subTest(source=source):
                self.assertEqual(
                    sanitize_netplan.sanitize_netplan_yaml(source),
                    sanitize_netplan.OMITTED_DOCUMENT,
                )

    def test_omits_recursive_aliases(self) -> None:
        source = (
            "network: &network\n"
            "  nested: *network\n"
            "  password: recursive-value-must-not-leak\n"
        )

        result = sanitize_netplan.sanitize_netplan_yaml(source)

        self.assertEqual(result, sanitize_netplan.OMITTED_DOCUMENT)
        self.assertNotIn("recursive-value-must-not-leak", result)


if __name__ == "__main__":
    unittest.main()
