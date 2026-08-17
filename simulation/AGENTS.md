# Simulation project guidance

## Scope

- This project owns MuJoCo/Mid-360 scene generation, session export, exact
  ground truth, and scoring. Perception algorithms remain in `../lidar`.
- Mount or import the LiDAR project read-only. Do not copy detector code into
  the simulation tree.
- Actuation and robot command topics are outside this project's scope.

## Contracts and evidence

- Preserve byte compatibility with the LiDAR session layout: PCD coordinates
  in millimetres and ROS-style poses in metres.
- Perfect-registration results test perception, not FastLIO, DDS transport, or
  real sensor noise. Keep that limitation visible in reported results.
- Do not weaken reviewed acceptance gates to make an experiment pass. Negative
  results remain useful regression evidence.

## Verification

- Run `uv run python -m unittest discover -s tests` after local changes.
- Exercise export and scoring together when changing scenes, session I/O, or
  metrics. Container changes also require the documented Compose workflow.
- Record parameters with every metric artifact so density and timing results
  remain reproducible.
