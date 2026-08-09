FROM ghcr.io/astral-sh/uv:0.12.3 AS uv

FROM ros:humble-ros-base

ARG DEBIAN_FRONTEND=noninteractive

# Keep the numerical stack aligned with lidar-work's ROS Humble image. The
# simulator only adds packages that Ubuntu does not provide at the versions
# needed by MuJoCo-LiDAR.
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        libgl1 \
        libglfw3 \
        python3-matplotlib \
        python3-numpy \
        python3-opengl \
        python3-pynput \
        python3-scipy \
        python3-sklearn \
    && rm -rf /var/lib/apt/lists/*

COPY --from=uv /uv /uvx /bin/
COPY docker/requirements-pypi.txt /tmp/requirements-pypi.txt

# Dependencies supplied by apt are deliberately omitted here. Installing the
# pinned remainder without dependency resolution prevents a future PyPI solve
# from replacing ROS-compatible NumPy/SciPy wheels behind our backs.
RUN uv pip install --system --no-cache --no-deps \
        --requirement /tmp/requirements-pypi.txt

WORKDIR /opt/go2-mid360-sim
COPY sim ./sim
COPY harness ./harness
COPY scenes ./scenes
COPY tests ./tests
COPY docker/entrypoint.sh /opt/entrypoint.sh
RUN chmod +x /opt/entrypoint.sh

ENTRYPOINT ["/opt/entrypoint.sh"]
CMD ["help"]
