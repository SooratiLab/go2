# Go2 Mid-360 simulation testbed

MuJoCo testbed for checking the clustering and tracking algorithms in
[`lidar-work-ramis`](../lidar-work-ramis) against scripted scenes with exact
ground truth. MuJoCo-LiDAR generates the Livox Mid-360 non-repetitive scan
pattern, and the exporter writes the same PCD and pose layout used by
`lidar-work-ramis/evaluation/offline_pipeline.py`.

The current bypass-first workflow uses perfect ground-truth registration. It
tests point-cloud clustering, tracking, and scoring without requiring a Go2,
Mid-360, recorded bag, or hand-labelled experiment. It does not yet validate
FastLIO, ROS transport, registration jitter, reflectivity, sensor noise, or
robot actuation.

## Role in the wider project

This is the primary correctness environment while access to the physical dogs
is intermittent. It can reproduce a scenario exactly, vary one condition at a
time and score detections against exact trajectories. Results can then be
checked selectively on Dog 2 without making scarce hardware time the main test
loop. Live two-dog experiments are deferred because Dog 1 cannot currently be
scheduled consistently.

The sibling [`go2-ros2-gazebo-docker`](../go2-ros2-gazebo-docker) project has a
different role: it checks ROS 2, TF, locomotion, SLAM and Nav2 integration.
This repository remains focused on Mid-360 perception accuracy and controlled
ground truth.

## Verified baseline

The `stationary_walker` scenario contains a static sensor and one capsule that
stands, walks across a bounded room at 1.2 m/s, then stands again. The default
20-second run produces 200 scans at 10 Hz and accumulates them into twenty
one-second frames.

The current local CPU baseline finds one confirmed track with no false tracks,
6/7 moving-frame coverage, one track ID, 1.9 s detection latency, 0.429 m
planar position RMSE, and 0.048 m/s speed MAE. The latency includes the
one-second accumulation window and two-hit confirmation. The centroid of the
visible capsule surface is expected to differ from its centre-line ground
truth.

The scenario matrix also includes stationary and moving empty-room checks.
`stationary_empty` passes with no confirmed tracks. `moving_empty` currently
fails its zero-false-track gate with two tracks on floor-level static returns.
This is a recorded perception limitation, not a passing baseline: perfect
registration does not by itself prevent sparse non-repetitive scans and a
changing viewpoint from creating clustered change candidates.

## Local workflow

Requires Python 3.10 through 3.13 and
[`uv`](https://docs.astral.sh/uv/getting-started/installation/).

```bash
uv sync --locked

uv run python sim/mid360_sim.py export \
    --session-dir data/stationary_walker

uv run python harness/score_session.py data/stationary_walker \
    --lidar-work ../lidar-work-ramis \
    --out output/stationary_walker/metrics.json

uv run python -m unittest discover -s tests
```

Choose `stationary_empty`, `stationary_walker`, or `moving_empty` with
`--scenario`. Scoring evaluates `harness/acceptance.json`, includes every
check in `metrics.json`, and exits non-zero when a reviewed correctness gate
fails. Use `--no-enforce-acceptance` to retain metrics from a known failing or
experimental run without hiding its failed status.

An existing export is not replaced implicitly. Pass `--overwrite` when the
generated PCD, pose, ground-truth, and scenario files in that session should be
recreated.

## Container workflow

The image uses ROS 2 Humble's apt-provided NumPy, SciPy, scikit-learn, and
matplotlib packages to match the algorithm runtime in `lidar-work-ramis`.
Only the PyPI-only MuJoCo layer is installed separately.

```bash
cd docker

docker compose --profile export up --build
docker compose --profile score up
```

The default export is written to `data/docker_run`; scoring writes
`output/docker_run/metrics.json`. Override those locations when needed:

```bash
SIM_SESSION_DIR=/absolute/path/to/session \
SIM_OUTPUT_DIR=/absolute/path/to/output \
LIDAR_WORK_PATH=/absolute/path/to/lidar-work-ramis \
docker compose --profile score up
```

Compose writes bind-mounted files as UID/GID 1000 by default. Set `SIM_UID`
and `SIM_GID` as well when the host account uses different IDs.

## Export contract

Each session contains:

- `pcd/frame_NNNNNN.pcd`: binary PCD v0.7 with `x y z intensity` float32
  fields. Coordinates are millimetres and simulated intensity is zero.
- `poses.csv`: one timestamped sensor pose per raw scan, in metres with ROS
  quaternion ordering.
- `ground_truth.csv`: one exact object state per scan.
- `scenario.json`: scenario parameters and dependency provenance.

The first two files deliberately match `lidar-work-ramis` exports. The latter
two add the information needed for automatic accuracy scoring.

## Planned increments

The next scenario work adds crossing trajectories with one-to-one association
and ID-switch scoring, followed by stop-and-go motion and bounded occlusion.
After that, the simulator will publish perfectly registered
`/cloud_registered` and `/Odometry` messages so the live ROS perception node
can run unchanged. A later increment will synthesize raw Livox and IMU messages
and put FastLIO in the loop. Actuation is outside this repository's scope.

MuJoCo is Apache-2.0 licensed. MuJoCo-LiDAR is MIT licensed and provides the
Mid-360 scan generator used here.
