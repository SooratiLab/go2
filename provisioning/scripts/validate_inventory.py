#!/usr/bin/env python3

"""Check relationships between the shared and per-dog inventory files."""

from __future__ import annotations

import ipaddress
import re
import sys
from pathlib import Path

import yaml


PROJECT_ROOT = Path(__file__).resolve().parents[1]
INVENTORY_ROOT = PROJECT_ROOT / "inventory"
HOST_NAME_PATTERN = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$")
MAC_PATTERN = re.compile(r"^(?:[0-9a-f]{2}:){5}[0-9a-f]{2}$")

COMMON_KEYS = {
    "ansible_user",
    "ansible_python_interpreter",
    "audit_schema_version",
    "expected_architecture",
    "field_wifi_network",
    "go2_internal_address",
    "livox_host_address",
    "wifi_adapter_usb_id",
    "wifi_connection_name",
    "wifi_credential_key",
    "wifi_driver_module",
    "wifi_interface",
    "wifi_nm_powersave",
    "wifi_ssid",
}
HOST_KEYS = {
    "desired_hostname",
    "dog_number",
    "field_wifi_address",
    "livox_device_address",
    "wifi_band",
    "wifi_cloned_mac",
}


class InventoryError(ValueError):
    """A relationship in the inventory is missing or unsafe."""


def load_yaml(path: Path) -> dict:
    with path.open(encoding="utf-8") as stream:
        value = yaml.safe_load(stream)
    if not isinstance(value, dict):
        raise InventoryError(f"{path.relative_to(PROJECT_ROOT)} must contain a mapping")
    return value


def require_keys(values: dict, required: set[str], source: Path) -> None:
    missing = sorted(required - values.keys())
    if missing:
        relative_source = source.relative_to(PROJECT_ROOT)
        raise InventoryError(f"{relative_source} is missing: {', '.join(missing)}")


def inventory_hosts() -> set[str]:
    hosts_path = INVENTORY_ROOT / "hosts.yml"
    values = load_yaml(hosts_path)
    try:
        hosts = values["all"]["children"]["go2"]["hosts"]
    except (KeyError, TypeError) as error:
        raise InventoryError("inventory/hosts.yml must define all.children.go2.hosts") from error
    if not isinstance(hosts, dict) or not hosts:
        raise InventoryError("inventory/hosts.yml does not define any dogs")
    return set(hosts)


def parse_unicast_mac(value: object, source: Path) -> str:
    mac = str(value).lower()
    if not MAC_PATTERN.fullmatch(mac):
        raise InventoryError(f"{source.name}: invalid wifi_cloned_mac {value!r}")
    if int(mac.split(":")[0], 16) & 1:
        raise InventoryError(f"{source.name}: wifi_cloned_mac must be unicast")
    return mac


def validate_host(
    host_name: str,
    values: dict,
    field_network: ipaddress.IPv4Network,
    livox_network: ipaddress.IPv4Network,
) -> dict[str, object]:
    source = INVENTORY_ROOT / "host_vars" / f"{host_name}.yml"
    require_keys(values, HOST_KEYS, source)

    desired_hostname = str(values["desired_hostname"])
    if not HOST_NAME_PATTERN.fullmatch(desired_hostname):
        raise InventoryError(f"{source.name}: invalid desired_hostname {desired_hostname!r}")

    dog_number = values["dog_number"]
    if not isinstance(dog_number, int) or isinstance(dog_number, bool) or dog_number < 1:
        raise InventoryError(f"{source.name}: dog_number must be a positive integer")

    field_address = ipaddress.IPv4Address(values["field_wifi_address"])
    if field_address not in field_network:
        raise InventoryError(
            f"{source.name}: field address {field_address} is outside {field_network}"
        )

    livox_address = ipaddress.IPv4Address(values["livox_device_address"])
    if livox_address not in livox_network:
        raise InventoryError(
            f"{source.name}: Livox address {livox_address} is outside {livox_network}"
        )

    wifi_band = values["wifi_band"]
    if wifi_band not in ("", "a", "bg"):
        raise InventoryError(
            f"{source.name}: wifi_band must be empty, 'a', or 'bg'"
        )

    return {
        "desired_hostname": desired_hostname,
        "dog_number": dog_number,
        "field_wifi_address": field_address,
        "livox_device_address": livox_address,
        "wifi_band": wifi_band,
        "wifi_cloned_mac": parse_unicast_mac(values["wifi_cloned_mac"], source),
    }


def reject_duplicates(host_values: dict[str, dict[str, object]]) -> None:
    unique_fields = (
        "desired_hostname",
        "dog_number",
        "field_wifi_address",
        "livox_device_address",
        "wifi_cloned_mac",
    )
    for field in unique_fields:
        seen: dict[object, str] = {}
        for host_name, values in host_values.items():
            value = values[field]
            if value in seen:
                raise InventoryError(
                    f"{host_name} and {seen[value]} share {field}={value!s}"
                )
            seen[value] = host_name


def main() -> int:
    common_path = INVENTORY_ROOT / "group_vars" / "all.yml"
    common = load_yaml(common_path)
    require_keys(common, COMMON_KEYS, common_path)
    if not isinstance(common["audit_schema_version"], int):
        raise InventoryError("audit_schema_version must be an integer")
    if common["wifi_nm_powersave"] != 2:
        raise InventoryError("wifi_nm_powersave must be 2 (disabled)")
    if not str(common["wifi_credential_key"]):
        raise InventoryError("wifi_credential_key must not be empty")

    internal_network = ipaddress.IPv4Interface(common["go2_internal_address"]).network
    livox_network = ipaddress.IPv4Interface(common["livox_host_address"]).network
    field_network = ipaddress.IPv4Network(common["field_wifi_network"])

    if len({internal_network, livox_network, field_network}) != 3:
        raise InventoryError("the internal, Livox and field networks must not overlap")

    declared_hosts = inventory_hosts()
    host_files = {
        path.stem
        for path in (INVENTORY_ROOT / "host_vars").glob("*.yml")
        if path.is_file()
    }
    if declared_hosts != host_files:
        missing_files = sorted(declared_hosts - host_files)
        undeclared_files = sorted(host_files - declared_hosts)
        details = []
        if missing_files:
            details.append(f"missing host_vars: {', '.join(missing_files)}")
        if undeclared_files:
            details.append(f"undeclared host_vars: {', '.join(undeclared_files)}")
        raise InventoryError("; ".join(details))

    checked_hosts = {
        host_name: validate_host(
            host_name,
            load_yaml(INVENTORY_ROOT / "host_vars" / f"{host_name}.yml"),
            field_network,
            livox_network,
        )
        for host_name in sorted(declared_hosts)
    }
    reject_duplicates(checked_hosts)

    print(
        f"Inventory is consistent: {len(checked_hosts)} dogs, "
        f"{internal_network} internal, {livox_network} Livox, "
        f"{field_network} field Wi-Fi"
    )
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (InventoryError, ipaddress.AddressValueError, ipaddress.NetmaskValueError) as error:
        print(f"Inventory error: {error}", file=sys.stderr)
        raise SystemExit(1) from error
