import requests
from config import (
    CHUNK_DURATION,
    MAX_WORKERS,
    MIN_SPLIT_DURATION,
    PROMETHEUS_URL,
    REQUEST_TIMEOUT,
)
from decorators import log_request
from flask import Blueprint, Response, jsonify
from proxy import PrometheusProxy

api = Blueprint("api", __name__)
proxy = PrometheusProxy()


@api.route("/health")
def health_check():
    try:
        response = requests.get(f"{PROMETHEUS_URL}/api/v1/status/config", timeout=5)
        prometheus_status = "healthy" if response.status_code == 200 else "unhealthy"
    except:
        prometheus_status = "unreachable"

    return jsonify(
        {
            "status": "healthy",
            "prometheus_url": PROMETHEUS_URL,
            "prometheus_status": prometheus_status,
            "config": {
                "chunk_duration_hours": CHUNK_DURATION,
                "min_split_duration_hours": MIN_SPLIT_DURATION,
                "max_workers": MAX_WORKERS,
                "request_timeout": REQUEST_TIMEOUT,
            },
        }
    )


@api.route("/", defaults={"path": ""}, methods=["GET", "POST", "PUT", "DELETE"])
@api.route("/<path:path>", methods=["GET", "POST", "PUT", "DELETE"])
@log_request
def prometheus_proxy(path: str) -> Response:
    url_path = f"/{path}" if path else "/"
    return proxy.handle_request(url_path)
