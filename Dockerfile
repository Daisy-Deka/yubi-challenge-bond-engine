FROM python:3.11-slim

WORKDIR /app
COPY pyproject.toml .
COPY src/ ./src/
COPY tests/ ./tests/

RUN pip install --no-cache-dir .

CMD ["sh", "-c", "pytest -v && python -m src.main"]