import json
import logging
from concurrent.futures import ThreadPoolExecutor
from typing import Dict

import requests
from chunking import generate_time_chunks, merge_query_results
from config import (
    CHUNK_DURATION,
    MAX_WORKERS,
    MIN_SPLIT_DURATION,
    PROMETHEUS_URL,
    REQUEST_TIMEOUT,
)
from decorators import extract_params, handle_errors
from flask import Response, request
from utils import parse_time, should_split_query

logger = logging.getLogger(__name__)


class PrometheusProxy:
    def __init__(self):
        self.session = requests.Session()
        self.session.timeout = REQUEST_TIMEOUT
        self.executor = ThreadPoolExecutor(max_workers=MAX_WORKERS)

    def _make_request_direct(
        self, url: str, params: Dict, method: str = "GET", headers: Dict = None
    ) -> requests.Response:
        """Send a request to Prometheus without Flask request context (used for chunked requests)"""
        full_url = f"{PROMETHEUS_URL.rstrip('/')}{url}"

        try:
            request_headers = headers or {}

            if method == "GET":
                response = self.session.get(
                    full_url, params=params, headers=request_headers
                )
            elif method == "POST":
                response = self.session.post(
                    full_url, data=params, headers=request_headers
                )

            response.raise_for_status()
            return response

        except requests.exceptions.RequestException as e:
            logger.error(f"Prometheus request failure: {e}")
            raise

    def _make_request(self, url: str, params: Dict) -> requests.Response:
        """Send a request to Prometheus using Flask request context (used for non-chunked reqests)"""
        full_url = f"{PROMETHEUS_URL.rstrip('/')}{url}"

        try:
            headers = {}
            if request.headers.get("Content-Type"):
                headers["Content-Type"] = request.headers.get("Content-Type")

            if request.method == "GET":
                response = self.session.get(full_url, params=params, headers=headers)
            elif request.method == "POST":
                response = self.session.post(full_url, data=params, headers=headers)
            else:
                response = self.session.request(
                    request.method, full_url, params=params, headers=headers
                )

            response.raise_for_status()
            return response

        except requests.exceptions.RequestException as e:
            logger.error(f"Prometheus request faliure: {e}")
            raise

    def _execute_chunk_query(
        self,
        url: str,
        params: Dict,
        start_time: float,
        end_time: float,
        method: str = "GET",
        headers: Dict = None,
    ) -> Dict:
        chunk_params = params.copy()
        chunk_params["start"] = str(start_time)
        chunk_params["end"] = str(end_time)

        try:
            response = self._make_request_direct(
                url, chunk_params, method, headers or {}
            )
            result = response.json()

            if result.get("status") != "success":
                logger.error(f"Chunk query failure: {result}")
                return {
                    "status": "error",
                    "error": result.get("error", "Unknown error"),
                }

            return result

        except Exception as e:
            logger.error(f"Chunk query failure: {e}")
            return {"status": "error", "error": str(e)}

    def _handle_range_query(self, url: str, params: Dict) -> Response:
        start_param = params.get("start")
        end_param = params.get("end")

        if not start_param or not end_param:
            # no time range
            response = self._make_request(url, params)
            return self._create_response(response)

        start_time = parse_time(str(start_param))
        end_time = parse_time(str(end_param))

        if not start_time or not end_time:
            # parsing failure - unexpected, but too lazy to throw an exception
            response = self._make_request(url, params)
            return self._create_response(response)

        if not should_split_query(start_time, end_time, MIN_SPLIT_DURATION):
            # below min_split_duration
            response = self._make_request(url, params)
            return self._create_response(response)

        # Capture context before threading
        method = request.method
        headers = {}
        if request.headers.get("Content-Type"):
            headers["Content-Type"] = request.headers.get("Content-Type")

        time_chunks = generate_time_chunks(start_time, end_time, CHUNK_DURATION)

        futures = []
        for chunk_start, chunk_end in time_chunks:
            future = self.executor.submit(
                self._execute_chunk_query,
                url,
                params,
                chunk_start,
                chunk_end,
                method,
                headers,
            )
            futures.append(future)

        chunk_results = []
        for future in futures:
            try:
                result = future.result(timeout=REQUEST_TIMEOUT)
                chunk_results.append(result)
            except Exception as e:
                logger.error(f"Chunk execution failure: {e}")
                chunk_results.append({"status": "error", "error": str(e)})

        merged_result = merge_query_results(chunk_results)
        return Response(
            json.dumps(merged_result),
            status=200,
            mimetype="application/json",
            headers={"Cache-Control": "no-cache"},
        )

    def _create_response(self, response: requests.Response) -> Response:
        """Generate a Flask response from request response"""
        return Response(
            response.content,
            response.status_code,
            headers={
                "Content-Type": response.headers.get(
                    "Content-Type", "application/json"
                ),
                "Cache-Control": "no-cache",
            },
        )

    @handle_errors
    @extract_params
    def handle_request(self, url_path: str, params: Dict) -> Response:
        """Primary proxy request handler"""
        if url_path.endswith("/api/v1/query_range"):
            return self._handle_range_query(url_path, params)

        # If not a range query - forward as is
        response = self._make_request(url_path, params)
        return self._create_response(response)
