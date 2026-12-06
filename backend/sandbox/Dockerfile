# Image for the D3 sandbox (`tailorai-sandbox:latest`, setting SANDBOX_IMAGE).
# Build: docker build -t tailorai-sandbox:latest backend/sandbox
# The app never pulls it at run time and runs it with --network none (user MCP servers: full network), a
# read-only root and the uid below; this file only keeps the image small.
# shortcut: base pinned by tag, not digest; pin the digest when builds must be reproducible.
FROM python:3.12.8-slim-bookworm

# Node and npm for user MCP servers (npx). Harness runs have no network, so they
# cannot fetch anything with them; only MCP containers get network access.
COPY --from=node:24-slim /usr/local/bin/node /usr/local/bin/node
COPY --from=node:24-slim /usr/local/lib/node_modules /usr/local/lib/node_modules
RUN ln -s ../lib/node_modules/npm/bin/npm-cli.js /usr/local/bin/npm \
    && ln -s ../lib/node_modules/npm/bin/npx-cli.js /usr/local/bin/npx

# ruff for the P7.2 lint gate, pinned (same version as backend/uv.lock), no cache.
# No package manager left behind, so model code cannot fetch network tools;
# no setuid/setgid binaries, so nothing in the image can raise privileges.
RUN pip install --no-cache-dir --disable-pip-version-check ruff==0.17.5 \
    && rm -rf /var/lib/apt/lists/* /usr/bin/apt* /usr/bin/dpkg* \
    && find / -xdev -perm /6000 -type f -exec chmod a-s {} + \
    && mkdir /work && chown 65534:65534 /work

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

USER 65534:65534
WORKDIR /work
CMD ["python"]
