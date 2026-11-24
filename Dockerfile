# Small official Python image: Debian Linux with Python 3.13 and little else.
FROM python:3.13-slim

# Copy the uv binary from its official image instead of installing it with pip.
COPY --from=ghcr.io/astral-sh/uv:0.9.12 /uv /bin/uv

WORKDIR /app

# PYTHONUNBUFFERED: print output immediately, so logs show up in real time.
# UV_COMPILE_BYTECODE: precompile .py files, so the container starts faster.
ENV PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy

# Dependencies first, code second. Docker caches each step, so editing a .py file
# reuses the installed dependencies instead of reinstalling them on every build.
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project

COPY agent.py conversation.py tools.py main.py ./

# Don't run as root: if the agent were ever tricked into misbehaving, it can do less damage.
RUN useradd --create-home agent
USER agent

# Use the virtual environment uv created, so "python" finds the installed packages.
ENV PATH="/app/.venv/bin:$PATH"

CMD ["python", "main.py"]
