FROM python:3.13.12-slim-bookworm@sha256:a58daefb915e1e03ad48f3ca4df8832065412c5c35cacb9d39f4229184de12b6

# Copy the installer from a digest-pinned release image. Keeping uv out of
# the runtime requirements lock separates the build tool from the controller
# environment it installs.
COPY --from=ghcr.io/astral-sh/uv:0.12.3@sha256:2d890623d310b57771ce840f0da5eed5fc6d657da05ffaa45d82797b53fa3abc \
    /uv /uvx /bin/

ARG DEBIAN_FRONTEND=noninteractive
ARG CONTROLLER_UID=1000
ARG CONTROLLER_GID=1000

RUN apt-get update && apt-get install -y --no-install-recommends \
        git \
        openssh-client \
        shellcheck \
    && rm -rf /var/lib/apt/lists/*

COPY requirements-controller.txt /tmp/requirements-controller.txt
COPY requirements-controller.lock /tmp/requirements-controller.lock

RUN uv pip install \
        --system \
        --no-cache \
        --requirement /tmp/requirements-controller.lock

RUN groupadd --gid "${CONTROLLER_GID}" ansible \
    && useradd \
        --uid "${CONTROLLER_UID}" \
        --gid "${CONTROLLER_GID}" \
        --home-dir /home/ansible \
        --create-home \
        --shell /bin/bash \
        ansible \
    && install -d \
        --owner "${CONTROLLER_UID}" \
        --group "${CONTROLLER_GID}" \
        --mode 0700 \
        /home/ansible/.ssh

ENV HOME=/home/ansible

WORKDIR /workspace
