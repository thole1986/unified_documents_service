FROM python:3.12.10-slim
WORKDIR /service

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app
COPY observability/__init__.py observability/telemetry.py ./observability/
COPY mock-services ./mock-services

USER 65534:65534
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--no-access-log"]
