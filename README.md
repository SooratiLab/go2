# Go2 research platform

Software and operating guidance for the Soorati Lab's Unitree Go2 EDU robots.
The repository keeps LiDAR perception, two complementary simulation paths,
Jetson provisioning, and the guarded robot-control boundary together without
coupling their dependencies or safety responsibilities.

## Projects

| Directory | Purpose |
|---|---|
| [`lidar/`](lidar/) | ROS 2 Humble LiDAR stack, online perception, offline evaluation, data export, and track-level multi-robot fusion |
| [`simulation/`](simulation/) | MuJoCo Mid-360 scenarios with exact ground truth and automatic perception scoring |
| [`gazebo/`](gazebo/) | Dockerised Go2 Gazebo simulation with ROS 2 control, CHAMP locomotion, and approximate onboard sensors |
| [`provisioning/`](provisioning/) | Read-only Jetson audits, bounded Ansible provisioning, and recovery planning |
| [`control/`](control/) | Read-only Go2 state monitoring and a disabled-by-default `StopMove` boundary |

Each project has its own README, dependency files, and tests. A provisioning
operator does not need the perception environment, and offline algorithm work
does not require access to a robot.

## Documentation

The [documentation home](docs/README.md) provides reading paths for new
students, perception work, physical-robot operation, and repository
maintenance. These are the main shared guides:

| Guide | Use it for |
|---|---|
| [Getting started](docs/getting-started.md) | Fresh-host setup and the safest first workflow for each task |
| [System overview](docs/system-overview.md) | Runtime ownership, topics, data formats, networks, and evidence levels |
| [Project status](docs/project-status.md) | What has been demonstrated, important limitations, and the next work |
| [Troubleshooting](docs/troubleshooting.md) | Locating a failure before entering a component-specific guide |
| [Handover checklist](docs/handover-checklist.md) | Robot, recovery, dataset, and acceptance records kept outside Git |

Detailed setup and operation remain in the README beside each component. See
[CONTRIBUTING.md](CONTRIBUTING.md) before importing another lab project or
changing an interface shared between components.

## Clone and choose a project

The common host baseline is Linux, Git, Docker Engine with the Compose plugin,
Python 3, and uv. Native ROS 2 Humble is not a host requirement; maintained
ROS workflows and apt packages run in the component containers. This keeps the
normal development workflow independent of the host Linux distribution and
works on both Ubuntu 22.04 and 24.04.

For most users, clone the repository normally, verify the host, and enter the
required directory:

```bash
git clone https://github.com/SooratiLab/go2.git
cd go2
scripts/check_host
(cd provisioning && scripts/build-control)
(cd provisioning && scripts/check)
```

Jetson recovery is the intentional exception. The pinned custom BSP workflow
has narrower x86-64 Ubuntu host requirements, documented in
[`provisioning/docs/jetpack-upgrade.md`](provisioning/docs/jetpack-upgrade.md).
Keep access to a validated recovery host or bootable recovery drive before
changing the main workstation OS.

The tracked repository contains source and documentation, not recorded bags,
generated point clouds, virtual environments, audit artifacts, or Jetson
backups. A normal clone therefore remains small.

Git sparse checkout is available when only one project should appear in the
working tree:

```bash
git clone --filter=blob:none --sparse https://github.com/SooratiLab/go2.git
cd go2
git sparse-checkout init --cone
git sparse-checkout set docs scripts provisioning
```

Root files remain available automatically; `docs` keeps the shared newcomer
and handover guides beside the selected project. Add another project later by
listing all required directories:

```bash
git sparse-checkout set docs scripts provisioning control
```

## Project boundaries

The projects integrate through explicit interfaces rather than importing each
other's runtime environments:

- LiDAR perception publishes ROS topics that the control boundary can consume.
- MuJoCo simulation runs the LiDAR algorithms from the neighbouring `lidar/`
  directory and does not copy their source.
- Gazebo provides a ROS-facing integration environment but does not claim
  exact Mid-360 scan patterns or physical Go2 controller behaviour.
- Provisioning manages machine state but does not start navigation or motion.
- Control owns the final Unitree command format and leaves actuation disabled
  unless an operator deliberately enables it for a bounded test.

The documentation distinguishes physical Dog 2 results, recorded-data replay,
exact-ground-truth simulation, Gazebo integration, and code paths that have not
been validated on hardware. These evidence levels are not interchangeable.
The dated [project status](docs/project-status.md) is the quickest way to see
the present validation boundary.

## Development checks

Run checks from the project being changed:

```bash
scripts/check_host
(cd control && scripts/check)
(cd provisioning && scripts/build-control)  # first run, or after lock changes
(cd provisioning && scripts/check)
(cd lidar && uv run --locked pytest)
(cd simulation && uv run python -m unittest discover -s tests)
(cd gazebo && scripts/check)
python3 -m unittest discover -s scripts/tests
python3 scripts/check_docs.py
python3 scripts/check_licenses.py
```

Some integration checks build containers or process recorded data and are
documented in the relevant project README.

The component-checks workflow runs the LiDAR, simulation and control unit
suites, provisioning checks, Gazebo static checks, and repository/documentation
checks on every pull request and push to `main`. Control image publication
remains in its separate workflow. The simulation unit suite does not substitute
for the scenario acceptance matrix, whose known moving-walker failure remains
documented in [Project status](docs/project-status.md).

## Licence

Repository-owned code is released under the [BSD 3-Clause licence](LICENSE),
with copyright held by the University of Southampton. The licence permits use,
modification, and redistribution provided that its copyright notice, conditions,
and disclaimer are retained.

[Project provenance](CONTRIBUTORS.md) credits the Soorati Lab internship work
by Ramis Bhatty and the earlier work by Kei Kheng Tan on which parts of the
LiDAR project are based.

External dependencies keep their own terms. See
[`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md), especially before
publishing the LiDAR container image.
