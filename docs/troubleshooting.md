# Troubleshooting

Start at the lowest failing boundary. A silent ROS topic can be caused by a
host interface, Docker, DDS, a sensor, or an application node; changing
algorithm parameters before locating that boundary usually hides the useful
evidence.

## Check the development host

From the repository root, run:

```bash
scripts/check_host
```

The host needs Linux, Git, Docker Engine with the Compose plugin, Python 3, and
`uv`. A missing host `ros2` command is expected. ROS 2 Humble belongs in the
component containers.

If Docker is installed but the check cannot reach the daemon, inspect
`docker info` as the current account. Fix the host installation or account
access using the organisation's normal Docker procedure; do not work around it
by placing `sudo` in project scripts.

Recreate, rather than copy, a stale Python environment:

```bash
(cd lidar && uv sync --locked)
(cd simulation && uv sync --locked)
```

The lock files support Python 3.10 through 3.13. A `.venv` created by an older
distribution is disposable and should not be committed or transferred.

## Check Compose before starting services

Run Compose from the component directory named by its README. Render the
configuration before a live session:

```bash
docker compose config
docker compose config --profiles
```

An empty service list without `--profile` is normal for the LiDAR and MuJoCo
files because their jobs are profile-selected. Use only profiles documented by
that component. Filled `.env` files are local configuration and must remain
outside Git.

If an image is unexpectedly stale, rebuild the component rather than installing
its ROS packages on the host. The LiDAR guide includes a middleware-library
check specifically for this case.

## Locate a missing ROS topic

For physical LiDAR and Unitree DDS, confirm all of the following before
changing node code:

1. The container uses host networking.
2. The selected interface exists in current `ip -br addr` output.
3. The interface has the required robot or LiDAR subnet address.
4. Every participating container has the same `ROS_DOMAIN_ID` and compatible
   RMW implementation.
5. The lowest-level expected topic is publishing at a plausible rate.

Work upwards through the LiDAR chain:

```text
/livox/lidar and /livox/imu
  -> /cloud_registered and /Odometry
  -> /online_perception/confirmed_tracks
  -> /online_perception/stop_requested
  -> dry-run actuation status
```

The [live LiDAR troubleshooting table](../lidar/docker/README.md#live-troubleshooting-by-symptom)
contains service-specific checks. For Unitree state and stop arbitration, use
the [control guide](../control/README.md#read-only-first-run).

Both known dogs use `192.168.123.18` on separate wired networks. That address
does not establish physical identity. Confirm the robot label and SSH host key,
and do not copy another dog's LiDAR address, interface name, or storage layout.

## Diagnose recorded data

The replay profile expects a directory containing `metadata.yaml` and at least
one ROS bag database. Keep an untouched copy of inherited data before repairing
metadata or testing write access. The bag directory is mounted read-write
because the SQLite storage plugin may need sidecar files even during playback.

An exported session must contain:

```text
session/
  pcd/frame_*.pcd
  poses.csv
```

Point coordinates in the PCD files are millimetres. Poses and reported object
positions are metres. A missing or empty pose file changes which evaluation and
fusion operations are meaningful; it is not a harmless warning.

Use the [export guide](../lidar/export/README.md) for bag conversion and the
[external archive verifier](external-data-archive.md#catalogue-and-verify) after
copying datasets between systems.

## Route component-specific failures

| Symptom | Start here |
|---|---|
| SSH, Wi-Fi, disk, Docker, JetPack, or recovery | [Provisioning](../provisioning/README.md) |
| Livox packets, FastLIO, replay, recording, or export | [LiDAR containers](../lidar/docker/README.md) |
| Clustering, tracking, response, or recorded-session metrics | [Perception](../lidar/perception/README.md) and [evaluation](../lidar/evaluation/README.md) |
| Exact-ground-truth scenario or acceptance failure | [MuJoCo simulation](../simulation/README.md) |
| Gazebo launch, controller, GUI, or simulated topics | [Gazebo](../gazebo/README.md) |
| Unitree state, stop arbitration, or command boundary | [Control](../control/README.md) |

## Record a useful failure

Preserve the source commit, date, host architecture, component, exact command,
exit status, and the smallest relevant log. For hardware work also record the
physical robot and sensor, interface addresses, image digest, and whether the
result came from stationary or moving operation. Remove credentials and
private storage locations before sharing a report publicly.

Do not describe a workaround as a fix unless the original failure can be
reproduced and the changed condition is known. A dated partial or negative
result is more useful than an unexplained success on one machine.
