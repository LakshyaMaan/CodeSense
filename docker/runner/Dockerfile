# Official Python 3.10 slim base image
FROM python:3.10-slim

# Set environment variables for non-interactive and unbuffered execution
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONFAULTHANDLER=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    DEBIAN_FRONTEND=noninteractive

# Install essential execution tools and security updates
RUN apt-get update && apt-get install -y --no-install-recommends \
    tini \
    && rm -rf /var/lib/apt/lists/*

# Create sandboxed, non-root runner user with explicit UID and GID (1000:1000)
RUN groupadd -g 1000 runner && \
    useradd -u 1000 -g runner -m -s /bin/bash runner

# Install isolated standard testing and analysis packages for the sandbox
RUN pip install --no-cache-dir \
    pytest>=8.0.0 \
    coverage>=7.4.0

# Set working directory to runner home
WORKDIR /home/runner

# Switch to non-root user
USER 1000:1000

# Use tini as the process supervisor init system
ENTRYPOINT ["/usr/bin/tini", "--"]

# Default command: display python version
CMD ["python3", "-c", "import sys; print('CodeSense Runner Ready:', sys.version)"]
