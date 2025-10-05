import json
import logging
from functools import wraps
from typing import Callable

import requests
from flask import Response, request

logger = logging.getLogger(__name__)


def handle_errors(func: Callable) -> Callable:
    """Handle request errors"""

    @wraps(func)
    def wrapper(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except requests.exceptions.RequestException as e:
            logger.error(f"Upstream request faliure: {e}")
            return Response(
                json.dumps({"status": "error", "error": str(e)}),
                status=502,
                mimetype="application/json",
            )
        except Exception as e:
            logger.error(f"Unexpected error: {e}")
            return Response(
                json.dumps({"status": "error", "error": "Internal server error"}),
                status=500,
                mimetype="application/json",
            )

    return wrapper


def extract_params(func: Callable) -> Callable:
    """Normalize request parameters"""

    @wraps(func)
    def wrapper(self, url_path: str):
        if request.method == "GET":
            params = dict(request.args)
        elif request.method == "POST":
            params = dict(request.form)
            params.update(dict(request.args))
        else:
            params = dict(request.args)

        for key, value in params.items():
            if isinstance(value, list) and len(value) == 1:
                params[key] = value[0]

        logger.info(
            f"Processing {request.method} {url_path} with params: {list(params.keys())}"
        )

        return func(self, url_path, params)

    return wrapper


def log_request(func: Callable) -> Callable:
    """Local logger"""

    @wraps(func)
    def wrapper(*args, **kwargs):
        logger.debug(f"Request: {request.method} {request.path}")
        logger.debug(f"Query params: {dict(request.args)}")
        logger.debug(f"Form data: {dict(request.form)}")
        return func(*args, **kwargs)

    return wrapper
