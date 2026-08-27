# Contributing to the Go2 monorepo

The repository combines related lab projects without turning them into one
runtime. Contributions should leave each component understandable, testable,
and usable by someone who has cloned only the public repository.

## Before making a change

Read the root [project map](README.md), the shared
[system overview](docs/system-overview.md), and the README in the component
being changed. Check [project status](docs/project-status.md) before relying on
a feature that may only have simulation or replay evidence.

Keep changes inside the component that owns the behaviour. Cross-component
integration should use a documented ROS topic, file format, container
interface, or operator procedure rather than importing another component's
environment.

## Adding another lab project

Before copying code into the monorepo, establish:

- who authored and maintains it;
- which repository and revision it came from;
- whether its licence permits redistribution;
- whether useful Git history can be preserved;
- what generated data, models, weights, or private configuration must remain
  external;
- which existing component, if any, owns its robot-facing command boundary.

A new top-level component should include:

1. A README that explains its purpose, limits, requirements, quickest safe
   workflow, interfaces, generated outputs, tests, and validation status.
2. A reproducible environment. Prefer a Docker image for ROS and system
   dependencies or a committed `uv.lock` for ROS-free Python. Do not require
   native ROS on the development host without an explicit project-wide
   decision.
3. Fast offline checks and tests that run without a robot. Hardware checks
   should be separately named and bounded.
4. A `.gitignore` that excludes credentials, filled environment files,
   datasets, build trees, virtual environments, and generated results.
5. Licence and third-party notices for code, models, images, weights, and
   source-built dependencies.
6. An entry in the root project map, documentation index, system overview, and
   project-status page where applicable.

Preserve original authorship in commit history and public provenance. Do not
describe an imported project as maintained or hardware-ready until its tests,
dependencies, and safety boundaries have been reviewed in this repository.

## Interfaces and units

Document every interface used outside its component. For ROS topics, include
the name, message type, direction, frame, QoS when it matters, and stale-input
behaviour. For files, include the directory layout, schema, units, time basis,
and whether a file is raw input or generated output.

The LiDAR boundary currently uses millimetres in PCD point coordinates and
metres for ROS poses and reported object positions. Convert explicitly and test
the boundary rather than relying on a reader to infer units.

## Robot safety

Read-only behaviour is the default. Configuration changes and actuation must
be explicit, bounded, and independently verifiable. A cleared stop request must
never command motion to resume automatically.

Tests involving a physical robot need a named operator, the handheld
controller, a clear or supported test area, and a written rollback or stop
condition. Do not infer one dog's firmware, network, storage, or attached
sensor from another dog's audit.

## Evidence and research claims

State whether a result came from a unit test, exact-ground-truth simulation,
Gazebo integration, exported recording, ROS bag replay, stationary hardware,
or a supervised field trial. Include the scenario or dataset, important
configuration, code revision, and date when reporting a measured result.

Keep negative results and rejected experiments. They prevent future work from
repeating an attractive approach that already failed under known conditions.
Do not weaken a reviewed acceptance threshold merely to make a scenario pass.

## Documentation

Update documentation in the same change when setup, commands, configuration,
interfaces, generated data, safety behaviour, or validation status changes.
Keep the root README concise, shared concepts under `docs/`, and detailed
operation beside the owning component.

Use relative Markdown links for tracked repository files and permanent public
URLs for external projects. A fresh clone must not depend on local sibling
directories, private notes, or an inherited dataset. Examples should use
placeholders instead of personal paths or credentials.

Run the documentation checks from the repository root:

```bash
python3 scripts/check_docs.py
python3 scripts/check_licenses.py
python3 -m unittest discover -s scripts/tests
```

## Testing

Run the smallest relevant test while developing, followed by the component's
maintained suite:

```bash
(cd control && scripts/check)
(cd provisioning && scripts/build-control)
(cd provisioning && scripts/check)
(cd lidar && uv run --locked pytest)
(cd simulation && uv run python -m unittest discover -s tests)
(cd gazebo && scripts/check)
```

Some checks require network access, container builds, recorded data, a GPU, or
hardware. State clearly which checks ran and why any applicable check did not.
Do not silently repair an unrelated failing test as part of a focused change.
