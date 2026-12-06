# Node 22: Claude Code 2.1.281 declares engines node >=22.0.0.
FROM node:22-bookworm

ENV LANG=C.UTF-8 \
    LC_ALL=C.UTF-8

# No GUI packages and no sudo (hardening, 2026-09-28). The terminal now runs on
# the HOST (claude-docker --gui starts the host's xterm), so the container needs
# no X11, Wayland or sound, and never gets the /mnt/wslg mount: that mount
# included /mnt/wslg/distro, a read-only view of the whole WSL filesystem. sudo
# is gone so the agent has no route to root inside the container.
#
# python3 is listed explicitly so a session can run small checks of its own (it
# used to arrive only implicitly with this base image); python3-openpyxl so it can
# read spreadsheets.
RUN apt-get update && apt-get install -y --no-install-recommends \
        git \
        curl \
        ca-certificates \
        less \
        python3 \
        python3-openpyxl \
    && rm -rf /var/lib/apt/lists/*

# The version is a build argument so that a new version is a new layer. With a
# bare `npm install -g @anthropic-ai/claude-code`, Docker reused the cached layer
# on every rebuild and the image stayed on the June release. `claude-docker
# --upgrade` looks up the newest version and passes it here. The label lets the
# wrapper see which version an image has without starting a container.
ARG CLAUDE_CODE_VERSION=latest
RUN npm install -g "@anthropic-ai/claude-code@${CLAUDE_CODE_VERSION}"
LABEL claude_code_version="${CLAUDE_CODE_VERSION}"
# Bumped when this file changes in a way an old image must not survive; the
# wrapper rebuilds any image whose label differs (IMAGE_LAYOUT in claude-docker).
LABEL claude_docker_layout="2"

# The container's Claude Code keeps its whole config (including .claude.json) in
# the per-session folder claude-docker mounts here, never the host's ~/.claude.
# Telemetry, error reports and the auto-updater are off, which leaves only the
# Anthropic hosts the network allow-list admits. claude.ai connectors (Gmail,
# Microsoft 365, ...) are off: they would be a way out through Anthropic's MCP
# proxy. The managed policy (/etc/claude-code, mounted read-only at run time)
# says the same and cannot be changed from inside.
ENV CLAUDE_CONFIG_DIR=/home/node/.claude \
    CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1 \
    DISABLE_AUTOUPDATER=1 \
    DISABLE_UPDATES=1 \
    CLAUDE_CODE_DISABLE_OFFICIAL_MARKETPLACE_AUTOINSTALL=1 \
    ENABLE_CLAUDEAI_MCP_SERVERS=false

# Mount points. The root filesystem is read-only at run time, so they must exist
# in the image. /etc/claude-code receives the managed policy, /opt/claude-docker/in
# the brief / prompt / settings files, both read-only.
RUN install -d -o node -g node /workspace /home/node/.claude \
    && install -d /etc/claude-code /opt/claude-docker/in

USER node
WORKDIR /workspace
CMD ["bash"]
