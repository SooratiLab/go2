# Control project guidance

## Scope

- Keep the base image limited to ROS 2 Humble, CycloneDDS, pinned Unitree
  interfaces, and the small robot-facing boundary nodes.
- LiDAR processing, navigation, simulation, GUI, vision, and general machine
  learning dependencies belong outside this project.
- Other projects integrate through ROS topics rather than importing this source
  tree.

## Safety

- Read-only operation is the default.
- New command paths must be disabled by default, bounded, stale-input-safe, and
  testable without publishing a Unitree command.
- Never add automatic resume behaviour after a stop.
- Low-level motor control requires a separate design and physical safety review.

## Verification

- Run `scripts/check` after code or configuration changes.
- Build and smoke-test both supported architectures when changing the image or
  pinned Unitree interface revision.
- Physical command tests require a clear area, an operator holding the
  controller, and a successful read-only and dry-run validation first.
