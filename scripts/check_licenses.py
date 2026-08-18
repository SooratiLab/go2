#!/usr/bin/env python3
"""Check that component and Docker-context licence copies match the root."""

from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
CANONICAL_LICENSE = ROOT / "LICENSE"
IMAGE_LICENSES = (
    ROOT / "control" / "LICENSE",
    ROOT / "gazebo" / "LICENSE",
    ROOT / "lidar" / "docker" / "LICENSE",
)


def main() -> int:
    expected = CANONICAL_LICENSE.read_bytes()
    mismatches = [
        path.relative_to(ROOT)
        for path in IMAGE_LICENSES
        if not path.is_file() or path.read_bytes() != expected
    ]
    if mismatches:
        for path in mismatches:
            print(f"{path} does not match LICENSE")
        return 1

    print("Component and Docker-context licence copies match LICENSE")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
