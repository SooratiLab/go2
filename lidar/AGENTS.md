# LiDAR project guidance

## Scope

- Keep the ROS 2 Humble driver/FastLIO image, online perception, offline
  evaluation, session export, and track-level fusion usable as distinct layers.
- Keep algorithm code independent of `rclpy` where practical so recorded-data
  and simulation tests exercise the same implementation as the live node.
- Treat bags, PCD exports, reference tracks, and inherited project checkouts as
  user-supplied data. They do not belong in Git.

## Data contracts

- ROS point clouds and poses use metres. Exported PCD point coordinates use
  millimetres, while `poses.csv` remains in metres.
- Document the frame, units, timestamp basis, and QoS at every new boundary.
- Preserve the existing session layout consumed by `evaluation/` and
  `simulation/` unless both producers and consumers change together.

## Safety and verification

- Perception may request a stop but must not resume motion.
- Keep real actuation disabled by default. Replay, simulation, and initial
  hardware checks must not publish Unitree commands.
- Run `uv run --locked pytest` for the ROS-free suites. Run the Docker config
  and profile-specific checks documented in `docker/README.md` when changing
  the container or ROS integration.
- State whether a result came from live hardware, bag replay, simulation, or an
  implementation-only check.
