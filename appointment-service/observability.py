import json
import logging
import time
from datetime import datetime, timezone

from flask import Response, g, request
from prometheus_client import (
    CollectorRegistry,
    Counter,
    Histogram,
    CONTENT_TYPE_LATEST,
    generate_latest,
)


REGISTRY = CollectorRegistry()

HTTP_REQUESTS = Counter(
    "http_requests_total",
    "Total number of HTTP requests",
    ["service", "method", "endpoint", "status_code"],
    registry=REGISTRY,
)

HTTP_REQUEST_DURATION = Histogram(
    "http_request_duration_seconds",
    "HTTP request duration in seconds",
    ["service", "method", "endpoint"],
    registry=REGISTRY,
)


class JsonFormatter(logging.Formatter):
    def __init__(self, service_name):
        super().__init__()
        self.service_name = service_name

    def format(self, record):
        event = {
            "timestamp": datetime.now(timezone.utc).isoformat(
                timespec="milliseconds"
            ).replace("+00:00", "Z"),
            "service": self.service_name,
            "severity": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }

        http_data = getattr(record, "http", None)
        if http_data:
            event["http"] = http_data

        if record.exc_info:
            event["exception_type"] = record.exc_info[0].__name__

        return json.dumps(event)


def configure_observability(app, service_name):
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter(service_name))

    app.logger.handlers.clear()
    app.logger.addHandler(handler)
    app.logger.setLevel(logging.INFO)
    app.logger.propagate = False

    # Prevent raw HTTP access logs from exposing request paths.
    werkzeug_logger = logging.getLogger("werkzeug")
    werkzeug_logger.disabled = True

    # Flask default exception logging includes request.path.
    # Log only a generic message and the exception type.
    def safe_log_exception(exc_info):
        app.logger.error(
            "Unhandled application exception",
            exc_info=exc_info,
        )

    app.log_exception = safe_log_exception

    @app.before_request
    def start_request_timer():
        g.request_started_at = time.perf_counter()

    @app.after_request
    def record_request(response):
        if request.path == "/metrics":
            return response

        duration = time.perf_counter() - getattr(
            g, "request_started_at", time.perf_counter()
        )

        endpoint = (
            request.url_rule.rule
            if request.url_rule is not None
            else "unmatched"
        )

        labels = {
            "service": service_name,
            "method": request.method,
            "endpoint": endpoint,
        }

        HTTP_REQUESTS.labels(
            **labels,
            status_code=str(response.status_code),
        ).inc()

        HTTP_REQUEST_DURATION.labels(**labels).observe(duration)

        app.logger.info(
            "HTTP request completed",
            extra={
                "http": {
                    "method": request.method,
                    "endpoint": endpoint,
                    "status_code": response.status_code,
                    "duration_ms": round(duration * 1000, 2),
                }
            },
        )

        return response

    @app.route("/metrics", methods=["GET"])
    def metrics():
        return Response(
            generate_latest(REGISTRY),
            headers={"Content-Type": CONTENT_TYPE_LATEST},
        )
