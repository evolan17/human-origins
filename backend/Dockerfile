FROM python:3.14.5-slim
WORKDIR /srv
RUN pip install --no-cache-dir uv==0.11.2
COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --frozen
ENV PATH="/srv/.venv/bin:$PATH" PYTHONUNBUFFERED=1
COPY backend/ ./
RUN find app workers migrations tests -type f -name '*.py' -exec chmod 0644 {} +
COPY seed/ /seed/
