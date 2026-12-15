FROM python:3.11.14-slim
WORKDIR /app
COPY requirements.txt .
RUN --mount=type=secret,id=ca,target=/etc/ssl/certs/ca-certificates.crt pip install --cert /etc/ssl/certs/ca-certificates.crt --no-cache-dir -r requirements.txt
COPY configs configs
COPY src src
COPY migrations migrations
COPY alembic.ini .
ENV PYTHONPATH=src
CMD ["sh","-c","alembic upgrade head && exec uvicorn fraudshield.api:app --host 0.0.0.0 --port 8100 --no-access-log"]
