FROM python:3.13.12-slim-bookworm@sha256:a58daefb915e1e03ad48f3ca4df8832065412c5c35cacb9d39f4229184de12b6

ARG DEBIAN_FRONTEND=noninteractive

RUN apt-get update && apt-get install -y --no-install-recommends \
        git \
        openssh-client \
        shellcheck \
    && rm -rf /var/lib/apt/lists/*

COPY requirements-controller.txt /tmp/requirements-controller.txt
COPY requirements-controller.lock /tmp/requirements-controller.lock

RUN python3 -m pip install \
        --no-cache-dir \
        --requirement /tmp/requirements-controller.lock

RUN mkdir -p /home/ansible/.ssh && chmod 0777 /home/ansible /home/ansible/.ssh

ENV HOME=/home/ansible

WORKDIR /workspace
