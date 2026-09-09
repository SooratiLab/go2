# Go2 LiDAR perception

LiDAR sensing, motion detection, object tracking, recorded-data evaluation,
and track-level multi-robot fusion for the lab's Unitree Go2 EDU robots. ROS 2
Humble, the Livox driver, and FastLIO run in Docker. The offline algorithms and
tests use the locked `uv` environment and do not require ROS on the host.

This work was developed by Ramis Bhatty during a University of Southampton
summer internship, continuing earlier lab work by Kei Kheng Tan. See
[Project provenance](../CONTRIBUTORS.md),
[Third-party notices](../THIRD_PARTY_NOTICES.md), and
[Citations](CITATIONS.md) for authorship, inherited boundaries, software
licences, and research sources.

## What the project does

The pipeline accepts Livox Mid-360 LiDAR and IMU data, registers it with
FastLIO, detects changes between accumulated point-cloud frames, clusters the
changed points, and tracks confirmed objects. A separate response node can turn
nearby current tracks into a Boolean stop request. The included Unitree adapter
is disabled by default and only reports what it would send.

```text
/livox/lidar + /livox/imu
  -> FastLIO: /cloud_registered + /Odometry
  -> online perception: confirmed tracks and markers
  -> response policy: /online_perception/stop_requested
  -> disabled-by-default StopMove adapter
```

The maintained tracker adds Kalman filtering, global assignment, short
coasting, re-identification, confirmation, odometry plausibility checks, a
moving-sensor visibility gate, and a minimum-height gate to the inherited
frame-difference and DBSCAN approach.

## Current validation boundary

The complete ARM64 Humble stack ran on Dog 2 with its physical Mid-360 on
6 August 2026. In a stationary test, raw LiDAR remained near 10 Hz, IMU near
200 Hz, registered cloud and odometry near 10 Hz, and perception near 1 Hz with
no service restarts. A stationary-walker capture exercised the dry-run response
path without sending robot commands.

Recorded replay, bag export, offline tracking, and response evaluation have
also run end to end across several inherited sessions. Exact-ground-truth
MuJoCo scenarios cover static and moving sensor cases. These results do not yet
establish perception performance on a walking dog, enabled physical
`StopMove`, or simultaneous two-dog networking. See the dated
[project status](../docs/project-status.md) before planning a live experiment.

## Directory guide

| Directory | Purpose |
|---|---|
| [`docker/`](docker/) | Build and operate the Humble driver, FastLIO, replay, recording, export, perception, response, and optional sharing services |
| [`perception/`](perception/) | Online ROS nodes and ROS-free detection, tracking, response, and actuation policies |
| [`evaluation/`](evaluation/) | Offline replay, metrics, visual comparisons, response evaluation, and bounded detector experiments |
| [`export/`](export/) | Convert a supplied ROS bag into PCD frames and `poses.csv` through the Humble stack |
| [`merge/`](merge/) | Offline two-dog calibration/fusion and an optional authenticated track-exchange prototype |
| [`CITATIONS.md`](CITATIONS.md) | Research, algorithm, software, and standards references |

The detailed documents retain negative results and rejected experiments. In
particular, higher point density, overlapping frames, aggregate-frame temporal
detectors, and several surface/history gates did not solve every
moving-platform case. Those findings are part of the reproducible record, not
recommended defaults.

## Choose a workflow

### Offline evaluation

Use this path to change clustering or tracking without Docker, ROS, a sensor,
or a robot. From `lidar/`:

```bash
uv sync --locked

# DATASET contains pcd/frame_*.pcd and poses.csv.
uv run --locked python evaluation/compare_pipelines.py /path/to/DATASET

# Add an inherited reference CSV when one exists for the same export.
uv run --locked python evaluation/compare_pipelines.py /path/to/DATASET \
    --kei-tracks /path/to/reference_tracks.csv
```

Outputs are written under `output/<session>/`. A reference track CSV is
optional; the evaluator can run the maintained pipeline by itself. See
[LiDAR evaluation](evaluation/README.md) for parameters, output semantics, and
fair-comparison requirements.

Point coordinates in PCD files are millimetres. Poses, track positions, and
reported distances are metres.

### Export a ROS bag

Recorded bags are external inputs. To create the format used above:

```bash
cd docker
cp .env.example .env
BAG_PATH=/path/to/bag \
EXPORT_OUTPUT_DIR=../data/<session> \
docker compose --profile export up
```

Stop Compose after the bag service reports that playback has finished. The
exporter flushes buffered scans and writes `poses.csv` on either SIGINT or
SIGTERM. Each export requires a new or empty output directory; existing
contents are rejected to prevent mixed sessions. See [ROS bag export](export/README.md)
for the output contract and shutdown behaviour.

### Replay or use a physical Mid-360

From `lidar/docker/`:

```bash
cp .env.example .env

# Edit .env and set BAG_PATH to a directory with metadata.yaml and a .db3.
docker compose --profile replay up

# Or set the physical LiDAR and host addresses for one identified robot.
docker compose --profile hardware up
```

The hardware profile requires Linux host networking and the correct physical
interface and sensor address. Do not copy another dog's `.env`; an IP address
does not establish robot or sensor identity. Follow the
[first live run](docker/README.md#first-live-run-on-a-go2-jetson) from the
preflight checks onwards.

Keep `ACTUATION_ENABLED=false` for replay and initial stationary tests. The
LiDAR-local adapter exists to exercise the decision path. The separate
[`control/`](../control/) project is the intended long-lived arbitration
boundary when several projects can request a stop.

## Related components

| Component | When to use it |
|---|---|
| [MuJoCo simulation](../simulation/) | Repeatable Mid-360 patterns, exact object trajectories, and perception acceptance tests |
| [Gazebo simulation](../gazebo/) | Approximate Go2 sensors, locomotion, and wider ROS graph integration |
| [Provisioning](../provisioning/) | Jetson inventory, networking, bounded configuration, and recovery planning |
| [Control](../control/) | Read-only Unitree state, stop arbitration, and the guarded robot command boundary |

MuJoCo and Gazebo answer different questions. A simulated topic name or
controller does not establish physical sensor fidelity, and an exact geometric
scenario does not establish live timing or firmware compatibility.

## Tests

Run the complete ROS-free LiDAR suite from this directory:

```bash
uv run --locked pytest
```

The current suite contains 176 tests across Docker configuration, point-cloud
I/O, export, detection experiments, tracking, response policy, and track
fusion. It does not replace the replay or stationary-hardware checks for ROS
wiring and sensor networking.

Container builds and live benchmarks are documented in
[Go2 LiDAR on ROS 2 Humble](docker/README.md). Recorded bags, exported point
clouds, and generated plots remain outside Git and follow the shared
[external data archive](../docs/external-data-archive.md).
