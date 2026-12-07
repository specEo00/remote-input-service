FROM python:3.11-slim AS builder

WORKDIR /build
COPY requirements.txt .
RUN apt-get update \
    && apt-get install -y --no-install-recommends build-essential python3-dev linux-libc-dev \
    && pip wheel --no-cache-dir --wheel-dir /wheels -r requirements.txt \
    && apt-get purge -y --auto-remove build-essential python3-dev linux-libc-dev \
    && rm -rf /var/lib/apt/lists/*

FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt .
COPY --from=builder /wheels /wheels
RUN pip install --no-cache-dir --no-index --find-links=/wheels -r requirements.txt \
    && rm -rf /wheels

COPY src ./src
COPY config ./config

CMD ["python", "-m", "src.main"]
