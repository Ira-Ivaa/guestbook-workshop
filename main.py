import time
from contextlib import asynccontextmanager

import psycopg
import structlog
from fastapi import FastAPI, HTTPException, Request, Response
from prometheus_client import (
    CONTENT_TYPE_LATEST,
    Counter,
    Histogram,
    generate_latest,
)
from pydantic import BaseModel

from config import settings

structlog.configure(
    processors=[
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.JSONRenderer(ensure_ascii=False),
    ],
)
logger = structlog.get_logger() 

REQUESTS = Counter(
    "http_requests_total",
    "Всего HTTP-запросов",
    ["method", "path", "status"],
)
LATENCY = Histogram(
    "http_request_duration_seconds",
    "Время ответа в секундах",
    ["method", "path"],
)

def connect():
    return psycopg.connect(settings.database_url)


@asynccontextmanager
async def lifespan(app: FastAPI):
    with connect() as conn:
        conn.execute(
            "CREATE TABLE IF NOT EXISTS messages ("
            "id SERIAL PRIMARY KEY, author TEXT, text TEXT)"
        )
    yield

app = FastAPI(lifespan=lifespan)

@app.middleware("http")
async def observe_requests(request: Request, call_next):
    start = time.perf_counter()
    status = 500
    try:
        response = await call_next(request)
        status = response.status_code
        return response
    finally:
        duration = time.perf_counter() - start
        REQUESTS.labels(request.method, request.url.path, status).inc()
        LATENCY.labels(request.method, request.url.path).observe(duration)
        logger.info("http_request", method=request.method, path=request.url.path,
                    status=status, duration_ms=round(duration * 1000, 1))


class Message(BaseModel):
    author: str
    text: str

@app.get("/")
def index():
    return {"message": settings.greeting, "version": "1.3.0"}


@app.get("/health")
def liveness():
    return {"status": "alive"}

@app.get("/ready")
def readiness():
    try:
        with psycopg.connect(settings.database_url, connect_timeout=2) as conn:
            conn.execute("SELECT 1")
    except psycopg.Error:
        logger.warning("readiness_failed", reason="database_unavailable")
        raise HTTPException(status_code=503, detail="not ready")
    return {"status": "ready"}

class Alert(BaseModel):
    status: str
    labels: dict[str, str]
    annotations: dict[str, str] = {}

class AlertmanagerWebhook(BaseModel):
    status: str
    alerts: list[Alert]

@app.post("/alerts/webhook")
def alerts_webhook(payload: AlertmanagerWebhook):
    for alert in payload.alerts:
        logger.warning(
            "alert_received",
            alertname=alert.labels.get("alertname"),
            severity=alert.labels.get("severity"),
            status=alert.status,
            summary=alert.annotations.get("summary"),
        )
    return {"received": len(payload.alerts)}

@app.get("/metrics")
def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)

@app.get("/messages")
def list_messages():
    with connect() as conn:
        rows = conn.execute(
            "SELECT author, text FROM messages ORDER BY id DESC"
        ).fetchall()
    return [{"author": author, "text": text} for author, text in rows]


@app.post("/messages")
def add_message(message: Message):
    with connect() as conn:
        conn.execute(
            "INSERT INTO messages (author, text) VALUES (%s, %s)",
            (message.author, message.text),
        )
    return {"ok": True}
