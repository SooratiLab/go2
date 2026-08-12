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

The four-scene matrix combines stationary/moving sensors with empty/walker
scenes. Both stationary cases pass. After `lidar-work-ramis` added a 0.01 m
minimum cluster-height gate, `moving_empty` also passes with no tracks and the
floor false positive no longer contaminates `moving_walker`. The latter still
fails latency and observed-frame coverage: one walker ID is confirmed after
3.9 s and observed in 3/7 moving frames. Perfect registration does not by
itself prevent sparse non-repetitive scans and a changing viewpoint from
reducing genuine-object coverage.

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

# Run all four scenarios. This currently returns 1 because moving_walker fails.
uv run python harness/run_matrix.py --overwrite

# Preserve the same failed checks but return 0 while collecting a baseline.
uv run python harness/run_matrix.py --overwrite --no-enforce-acceptance

# Add the sloped-surface and low-hazard regression guards.
uv run python harness/run_matrix.py \
    --include-guards --overwrite --no-enforce-acceptance

# Test local point-to-plane rejection without the cluster-height gate.
uv run python harness/run_matrix.py \
    --point-to-plane --min-cluster-height 0 --include-guards \
    --overwrite --no-enforce-acceptance

# Run one density configuration without changing the established defaults.
uv run python harness/run_matrix.py \
    --session-root data/density_sweep/stride_2_voxel_003 \
    --output-root output/density_sweep/stride_2_voxel_003 \
    --ray-stride 2 --voxel-size 0.03 \
    --overwrite --no-enforce-acceptance

# Test half-second frames with cluster support scaled to the shorter window.
uv run python harness/run_matrix.py \
    --session-root data/short_window/stride_2 \
    --output-root output/short_window/stride_2 \
    --ray-stride 2 --accumulate 5 \
    --cluster-eps 0.4 --cluster-min-points 6 \
    --include-guards --overwrite --no-enforce-acceptance

# Screen scan-level multi-depth events on individual 10 Hz scans.
uv run python harness/run_matrix.py \
    --session-root data/multi_depth/stride_4 \
    --output-root output/multi_depth/stride_4 \
    --ray-stride 4 --accumulate 1 \
    --cluster-eps 0.7 --cluster-min-points 3 \
    --max-missed-frames 30 --multi-depth-events \
    --include-guards --overwrite --no-enforce-acceptance
```

Choose `stationary_empty`, `stationary_walker`, `moving_empty`, or
`moving_walker` with `--scenario`. Scoring evaluates
`harness/acceptance.json`, includes every check in `metrics.json`, and exits
non-zero when a reviewed correctness gate fails. Accuracy and coverage use
real observations; Kalman-only coasting rows are reported separately. Use
`--no-enforce-acceptance` to retain metrics from a known failing or
experimental run without hiding its failed status.

The matrix defaults to ray stride 4, ten-scan frames and 0.05 m perception
voxels. Density and timing experiments use `--ray-stride`, `--accumulate`,
`--voxel-size`, `--change-threshold`, `--cluster-eps` and
`--cluster-min-points`. Detector timing experiments can also set
`--max-missed-frames`; `--multi-depth-events` selects the experimental
one-scan detector. These values are written to `matrix_summary.json` and
the perception parameters are also written to each detailed metrics file.
Each score records the mean, minimum and maximum point count after loading,
cropping and voxelisation. Use separate session and output roots for every
combination so generated clouds cannot be mixed accidentally.

The initial density sweep kept all three passing scenarios unchanged but did
not make `moving_walker` pass:

| Ray stride | Rays/scan | Voxel | Walker coverage | Position RMSE | Speed MAE | Pipeline time |
|---:|---:|---:|---:|---:|---:|---:|
| 4 | 6,000 | 0.05 m | 3/7 | 0.420 m | 0.154 m/s | 49 ms/frame |
| 4 | 6,000 | 0.03 m | 3/7 | 0.422 m | 0.171 m/s | 62 ms/frame |
| 2 | 12,000 | 0.05 m | 4/7 | 0.454 m | 0.179 m/s | 84 ms/frame |
| 2 | 12,000 | 0.03 m | 4/7 | 0.455 m | 0.187 m/s | 110 ms/frame |
| 1 | 24,000 | 0.05 m | 4/7 | 0.442 m | 0.201 m/s | 132 ms/frame |
| 1 | 24,000 | 0.03 m | 4/7 | 0.444 m | 0.214 m/s | 177 ms/frame |

Every moving-empty run retained zero tracks and every walker run retained one
ID, but detection latency stayed at 3.9 s. Extra raw samples therefore provide
only one additional covered frame and worsen the accuracy/cost tradeoff in
this setup. Ray stride 4 and 0.05 m voxels remain the baseline; the next
detector experiment should improve surface discrimination rather than rely on
density alone.

`--include-guards` appends two conservative transfer checks without changing
the established four-scene default:

- `moving_slope_empty` exposes a static 10-degree ramp to the moving sensor
  and requires zero confirmed, false, or unmatched tracks.
- `stationary_low_hazard` moves a 0.30 m-tall object along the walker path. It
  must be detected within 3 s, cover at least half its moving frames, retain
  one ID, and stay within the reviewed position and speed limits.

Both guards pass at the default density. The slope produces zero tracks. The
low hazard is detected after 1.9 s with 8/9 moving-frame coverage, one ID,
0.250 m position RMSE, and 0.091 m/s speed MAE. These are regression guards
for later surface-aware filtering, not evidence of articulated animal or wheel
modelling.

The default-off point-to-plane experiment fits local surfaces in the previous
registered frame and may reject only points already selected by the normal
change detector. With a 0.5 m support radius and the cluster-height gate
disabled, all empty and guard scenarios remain clear, the stationary walker
and low hazard remain detected, and `moving_walker` still fails at 3.9 s
latency and 3/7 coverage. At 12,000 rays per scan coverage rises to 4/7, the
same limited gain as the earlier density-only sweep, while processing cost
rises to about 98 ms/frame. The experiment therefore improves surface
discrimination but does not address the missing early walker evidence.

The default-off multi-depth event experiment evaluates several recent
pose-attached depth images instead of comparing only adjacent frames. It must
use `--accumulate 1`, because one aggregate PCD cannot be projected correctly
from its final sensor pose. The 30-update tracker coast in the example retains
the baseline's three-second time horizon at the resulting 10 Hz update rate.

At 6,000 rays per scan, the moving walker improves to 1.8 s latency, 47/76
moving-frame coverage, one ID, 0.154 m position RMSE and 0.069 m/s speed MAE.
Both flat empty scenes remain clear, but the 10-degree moving-slope scene
creates two false tracks and coverage remains below the 85% gate. Increasing
the stationary-map radius until the slope clears removes the low hazard and
most walker evidence.

The density result is also negative. A sparse 750-ray scan leaves only 2/76
moving-walker observations. A full 24,000-ray scan raises this to only 48/76,
creates two tracks in `moving_empty`, and costs roughly 157 to 201 ms/frame in
the tested scenes. Requiring three historical votes lowers coverage to 40/76
without clearing those false tracks. More samples therefore strengthen both
real moving-object evidence and viewpoint-dependent static events; they do not
separate the two classes. The detector remains a reproducible research screen,
not a new baseline.

## Short-window and density calibration

Five-scan frames reduce motion smear and provide twice as many detector updates.
At ray stride 2, `cluster_eps=0.4` and `cluster_min_points=6`, both simulated
empty scenes and the slope guard remain clear. The moving walker improves from
3/7 to 10/15 moving-frame coverage, from 3.9 s to 2.4 s latency and from
0.420 m to 0.208 m position RMSE, but still misses the reviewed 85% coverage
and 2.0 s latency limits. It remains an experiment rather than a new default.

The raw ray count is not a sufficient density match. The original stride-4
default was selected from the reported 5-7k FastLIO points per scan. A fresh
five-scan export of the soton recording averages 2,825 points per frame after
the pipeline's crop and 0.05 m voxel filter. The corresponding stride-2 and
stride-4 simulations average about 31,949 and 19,908 points. A stride-40
simulation averages 2,837 points, closely matching that replay, but detects
the moving walker in only 1/15 moving frames and also fails the stationary
walker and low-hazard coverage guards. The simulator's stride-4 setting is
therefore a historical algorithm baseline, not a calibrated claim about the
current FastLIO export density.

On the real five-scan soton export, `cluster_eps=0.4` and
`cluster_min_points=6` preserve the two known walking trajectories with 6 and
12 observed rows, compared with 5 and 6 rows in the ten-scan baseline. A
minimum of five also creates a short third trajectory, while six removes it.
This is promising transfer evidence, but the recording has no point-level
ground truth, so it cannot establish latency, recall or false-positive rates.

An existing export is not replaced implicitly. Pass `--overwrite` when the
generated PCD, pose, ground-truth, and scenario files in that session should be
recreated.

## Container workflow

The image uses ROS 2 Humble's apt-provided NumPy, SciPy, scikit-learn, and
matplotlib packages to match the algorithm runtime in `lidar-work-ramis`.
Only the PyPI-only MuJoCo layer is installed separately.

```bash
mkdir -p data/matrix output/matrix
cd docker

docker compose --profile export up --build
docker compose --profile score up

# Strict four-scene run; currently exits non-zero on moving_walker.
docker compose --profile matrix up --build
```

Pre-create matrix bind-mount directories as the host user. If Docker creates
them during Compose startup, a non-root container may not be able to create
the per-scenario subdirectories.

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

The fixed matrix now covers the first ground-aware false-positive experiment in
`lidar-work-ramis`. Scenario expansion next adds one-to-one association and
ID-switch scoring before crossing trajectories, varying walker speeds,
stop-and-go motion and bounded occlusion. Richer traffic scenes can follow once
multi-object scores are interpretable. After that, the simulator will publish
perfectly registered `/cloud_registered` and `/Odometry` messages so the live
ROS perception node can run unchanged. A later increment will synthesize raw
Livox and IMU messages and put FastLIO in the loop. Actuation is outside this
repository's scope.

MuJoCo is Apache-2.0 licensed. MuJoCo-LiDAR is MIT licensed and provides the
Mid-360 scan generator used here.
