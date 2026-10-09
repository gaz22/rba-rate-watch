FROM python:3.11-slim

WORKDIR /app

ENV MRW_PROJECT_ROOT=/app

COPY pyproject.toml ./
COPY src ./src
COPY models ./models
COPY data/processed ./data/processed
COPY data/forecasts ./data/forecasts
COPY data/analysis ./data/analysis
COPY data/reference ./data/reference

RUN pip install --no-cache-dir .

EXPOSE 8000

CMD ["sh", "-c", "exec python -m uvicorn mortgage_rate_watch.api.app:app --host 0.0.0.0 --port ${PORT:-8000}"]