# Build from the repo root:  docker build -f demo/Dockerfile -t gc-job-intel-demo .
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app

COPY demo/requirements.txt demo/requirements.txt
RUN pip install --no-cache-dir -r demo/requirements.txt

# Only what the demo needs: the demo itself and the existing agent's models/redaction (plus the
# small settings file that agent imports).
COPY fde-field-kit/agent/pipeline.py fde-field-kit/agent/pipeline.py
COPY fde-field-kit/rag/common.py fde-field-kit/rag/common.py
COPY demo/ demo/

RUN useradd --create-home --uid 10001 appuser
USER appuser

ENV PORT=8080
CMD ["sh", "-c", "exec uvicorn demo.app:app --host 0.0.0.0 --port ${PORT}"]
