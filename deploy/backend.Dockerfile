FROM python:3.12-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PORT=8000 DATA_PATH=/app/data/prices.csv STATE_DIR=/app/state
WORKDIR /app
COPY backend/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt && useradd --uid 10001 --create-home appuser && mkdir -p /app/state && chown 10001:10001 /app/state
COPY backend/ ./
FROM base AS test
COPY tests/ /app/tests/
COPY tools/ /app/tools/
COPY pytest.ini /app/pytest.ini
USER 10001
CMD ["python", "-m", "pytest", "-q", "-p", "no:cacheprovider"]

FROM base AS runtime
ARG DATA_FILE=data/private/prices.csv
ARG DATA_MANIFEST=data/private/prices.meta.json
COPY ${DATA_FILE} /app/data/prices.csv
COPY ${DATA_MANIFEST} /app/data/prices.meta.json
USER 10001
EXPOSE 8000
HEALTHCHECK --interval=5s --timeout=2s --retries=3 CMD python -c "import os,urllib.request; urllib.request.urlopen('http://127.0.0.1:'+os.environ.get('PORT','8000')+'/health',timeout=1)"
CMD ["gunicorn", "--config", "gunicorn.conf.py", "simulator.app:create_app()"]
