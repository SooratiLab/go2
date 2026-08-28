# Go2 documentation

This directory explains how the Go2 projects fit together and routes readers
to the component that owns each task. The five components deliberately keep
separate runtime environments, so there is no single setup command that starts
the whole research platform.

## Choose a reading path

### New to the repository

1. Read the root [project map](../README.md).
2. Follow [Getting started with a Go2](getting-started.md) for a fresh Linux
   workstation and a safe first task.
3. Use the [system overview](system-overview.md) to understand the runtime and
   data boundaries.
4. Check the [current project status](project-status.md) before relying on a
   feature in a hardware experiment.

### Working on perception or recorded data

1. Start with the [LiDAR project overview](../lidar/README.md).
2. Use the [export guide](../lidar/export/README.md) to turn a ROS bag into PCD
   frames and poses.
3. Use the [evaluation guide](../lidar/evaluation/README.md) for offline
   experiments, or the [simulation guide](../simulation/README.md) for exact
   ground truth.
4. Keep bags and generated results outside Git using the
   [external data archive](external-data-archive.md).

### Working with a physical robot

1. Begin with a read-only [Jetson audit](../provisioning/README.md#initial-connection).
2. Follow the [first live LiDAR run](../lidar/docker/README.md#first-live-run-on-a-go2-jetson)
   for sensor and FastLIO checks.
3. Use the [control guide](../control/README.md) for Unitree DDS state and the
   guarded stop boundary.
4. Use the [handover checklist](handover-checklist.md) to record the result and
   preserve external evidence.

Robot motion, provisioning changes, and Jetson flashing are separate safety
boundaries. None is an ordinary first-run step.

### Maintaining or adding project work

Read [CONTRIBUTING.md](../CONTRIBUTING.md) before importing another project or
changing an interface shared by components. It covers component ownership,
portable environments, evidence labels, documentation, licensing, and the
checks expected of a contribution.

## Shared guides

| Guide | Purpose |
|---|---|
| [Getting started](getting-started.md) | Fresh-host setup and the safest route to each common task |
| [System overview](system-overview.md) | Runtime ownership, ROS topics, files, units, networks, and evidence levels |
| [Project status](project-status.md) | Dated record of what has been demonstrated and what remains open |
| [Troubleshooting](troubleshooting.md) | Cross-component diagnosis before entering a detailed component guide |
| [Handover checklist](handover-checklist.md) | Repository, robot, recovery, acceptance, and dataset records |
| [External data archive](external-data-archive.md) | Data-only archive layout, catalogue, checksums, access, and retention |

## Component documentation

| Component | Entry point | Detailed guides |
|---|---|---|
| LiDAR | [LiDAR perception](../lidar/README.md) | [Containers and live operation](../lidar/docker/README.md), [perception](../lidar/perception/README.md), [evaluation](../lidar/evaluation/README.md), [export](../lidar/export/README.md), and [track fusion](../lidar/merge/README.md) |
| MuJoCo simulation | [Mid-360 simulation](../simulation/README.md) | Scenarios, exact-ground-truth scoring, parameter studies, and Docker use |
| Gazebo simulation | [Go2 Gazebo simulation](../gazebo/README.md) | ROS graph, approximate sensors, CHAMP control, and GUI options |
| Provisioning | [Jetson provisioning](../provisioning/README.md) | [Maintenance lifecycle](../provisioning/docs/maintenance-lifecycle.md) and [JetPack recovery](../provisioning/docs/jetpack-upgrade.md) |
| Control | [Go2 control](../control/README.md) | Read-only state, stop arbitration, dry-run adapter, and published images |

## Documentation conventions

Commands state the directory they expect, or appear in a guide whose opening
text establishes it. Maintained host commands use Docker or a locked `uv`
environment; ROS 2 Humble does not need to be installed natively. Examples use
placeholders for machine-specific interfaces, addresses, data paths, and
credentials.

Results distinguish unit tests, exact-ground-truth simulation, Gazebo
integration, recorded replay, stationary hardware, and supervised field
trials. These evidence levels answer different questions and must not be
presented as interchangeable.

After changing public Markdown, run:

```bash
python3 scripts/check_docs.py
python3 scripts/check_licenses.py
python3 -m unittest discover -s scripts/tests
```

The documentation checker validates local targets and section anchors and
rejects links to ignored files that would disappear from a fresh clone.
