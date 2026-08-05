"""Safety-focused tests for the live maintenance helpers."""

from __future__ import annotations

import os
import subprocess
import unittest
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
GATEWAY = PROJECT_ROOT / "scripts" / "maintenance-gateway"
BENCHMARK = PROJECT_ROOT / "scripts" / "wifi-benchmark"


class MaintenanceGatewayTests(unittest.TestCase):
    def run_gateway(self, *arguments: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [str(GATEWAY), *arguments],
            check=False,
            capture_output=True,
            text=True,
            env={**os.environ, "GO2_GATEWAY_DNS": "152.78.255.75 152.78.255.76"},
        )

    def test_plan_is_scoped_to_one_dog_address(self) -> None:
        result = self.run_gateway(
            "plan",
            "wlp59s0",
            "enx0c379682287f",
            "192.168.123.18",
            "192.168.123.10",
            "eth0",
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("permitted source: 192.168.123.18/32", result.stdout)
        self.assertIn("metric 25", result.stdout)
        self.assertIn("--on-active=20m", result.stdout)
        self.assertIn("rollback_unit=", result.stdout)
        self.assertIn("resolvectl dns eth0 152.78.255.75 152.78.255.76", result.stdout)
        self.assertIn("resolvectl revert eth0", result.stdout)
        self.assertIn("route delete default", result.stdout)

    def test_plan_rejects_same_laptop_interfaces(self) -> None:
        result = self.run_gateway("plan", "wlan0", "wlan0")

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("must be different", result.stderr)

    def test_plan_rejects_invalid_dog_address(self) -> None:
        result = self.run_gateway("plan", "wlan0", "eth0", "192.168.123.999")

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Invalid IPv4 address", result.stderr)


class WifiBenchmarkTests(unittest.TestCase):
    def test_rejects_unknown_dog_before_ssh(self) -> None:
        result = subprocess.run(
            [str(BENCHMARK), "dog3", "192.168.123.18"],
            check=False,
            capture_output=True,
            text=True,
        )

        self.assertEqual(result.returncode, 2)
        self.assertIn("Unknown dog", result.stderr)


if __name__ == "__main__":
    unittest.main()
