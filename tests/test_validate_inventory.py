"""Focused tests for relationships that prevent dog identity collisions."""

from __future__ import annotations

import importlib.util
import ipaddress
import unittest
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
MODULE_PATH = PROJECT_ROOT / "scripts" / "validate_inventory.py"
SPEC = importlib.util.spec_from_file_location("validate_inventory", MODULE_PATH)
assert SPEC is not None and SPEC.loader is not None
validate_inventory = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(validate_inventory)


class InventoryValidationTests(unittest.TestCase):
    def test_accepts_current_unicast_mac(self) -> None:
        source = PROJECT_ROOT / "inventory" / "host_vars" / "dog1.yml"
        result = validate_inventory.parse_unicast_mac("58:04:4F:D7:8C:F9", source)
        self.assertEqual(result, "58:04:4f:d7:8c:f9")

    def test_rejects_multicast_mac(self) -> None:
        source = PROJECT_ROOT / "inventory" / "host_vars" / "dog1.yml"
        with self.assertRaisesRegex(validate_inventory.InventoryError, "must be unicast"):
            validate_inventory.parse_unicast_mac("59:04:4f:d7:8c:f9", source)

    def test_rejects_duplicate_wireless_identity(self) -> None:
        shared_mac = "58:04:4f:d7:8c:f9"
        hosts = {
            "dog1": {
                "desired_hostname": "go2-dog1",
                "dog_number": 1,
                "field_wifi_address": ipaddress.IPv4Address("192.168.50.10"),
                "livox_device_address": ipaddress.IPv4Address("192.168.1.137"),
                "wifi_band": "",
                "wifi_cloned_mac": shared_mac,
            },
            "dog2": {
                "desired_hostname": "go2-dog2",
                "dog_number": 2,
                "field_wifi_address": ipaddress.IPv4Address("192.168.50.11"),
                "livox_device_address": ipaddress.IPv4Address("192.168.1.120"),
                "wifi_band": "bg",
                "wifi_cloned_mac": shared_mac,
            },
        }
        with self.assertRaisesRegex(
            validate_inventory.InventoryError,
            "dog2 and dog1 share wifi_cloned_mac",
        ):
            validate_inventory.reject_duplicates(hosts)

    def test_rejects_livox_address_outside_sensor_subnet(self) -> None:
        values = {
            "desired_hostname": "go2-dog1",
            "dog_number": 1,
            "field_wifi_address": "192.168.50.10",
            "livox_device_address": "192.168.2.137",
            "wifi_band": "",
            "wifi_cloned_mac": "58:04:4f:d7:8c:f9",
        }
        with self.assertRaisesRegex(
            validate_inventory.InventoryError,
            "outside 192.168.1.0/24",
        ):
            validate_inventory.validate_host(
                "dog1",
                values,
                ipaddress.IPv4Network("192.168.50.0/24"),
                ipaddress.IPv4Network("192.168.1.0/24"),
            )

    def test_rejects_unknown_wifi_band(self) -> None:
        values = {
            "desired_hostname": "go2-dog1",
            "dog_number": 1,
            "field_wifi_address": "192.168.50.10",
            "livox_device_address": "192.168.1.137",
            "wifi_band": "6ghz",
            "wifi_cloned_mac": "58:04:4f:d7:8c:f9",
        }

        with self.assertRaisesRegex(
            validate_inventory.InventoryError,
            "wifi_band must be empty, 'a', or 'bg'",
        ):
            validate_inventory.validate_host(
                "dog1",
                values,
                ipaddress.IPv4Network("192.168.50.0/24"),
                ipaddress.IPv4Network("192.168.1.0/24"),
            )


if __name__ == "__main__":
    unittest.main()
