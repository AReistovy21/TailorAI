# Image for the D3 sandbox (`tailorai-sandbox:latest`, setting SANDBOX_IMAGE).
# Build: docker build -t tailorai-sandbox:latest backend/sandbox
# The app never pulls it at run time and runs it with --network none, a
# read-only root and the uid below; this file only keeps the image small.
FROM python:3.12.8-slim-bookworm

# No package manager left behind, so model code cannot fetch network tools.
RUN rm -rf /var/lib/apt/lists/* /usr/bin/apt* /usr/bin/dpkg* \
    && mkdir /work && chown 65534:65534 /work

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

USER 65534:65534
WORKDIR /work
CMD ["python"]
