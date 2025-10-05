import json
import logging
from typing import Dict, List, Tuple

logger = logging.getLogger(__name__)


def generate_time_chunks(
    start_time: float, end_time: float, chunk_duration_hours: int
) -> List[Tuple[float, float]]:
    """Spilt up epoch timestamps to chunks"""
    chunks = []
    chunk_duration_seconds = chunk_duration_hours * 3600

    current_start = start_time
    while current_start < end_time:
        current_end = min(current_start + chunk_duration_seconds, end_time)
        chunks.append((current_start, current_end))
        current_start = current_end

    logger.info(f"Split query into {len(chunks)} chunks ({chunk_duration_hours}h)")
    return chunks


def merge_query_results(chunk_results: List[Dict]) -> Dict:
    if not chunk_results:
        return {"status": "error", "error": "No results to merge"}

    chunk_failed = [r for r in chunk_results if r.get("status") != "success"]
    if chunk_failed:
        errors = [r.get("error", "Unknown error") for r in chunk_failed]
        return {
            "status": "error",
            "error": f"Chunk queries failed: {'; '.join(errors)}",
        }

    merged_result = chunk_results[0].copy()

    if "data" not in merged_result or "result" not in merged_result["data"]:
        return merged_result

    all_series = {}

    for chunk_result in chunk_results:
        chunk_data = chunk_result.get("data", {})
        chunk_results_list = chunk_data.get("result", [])

        for series in chunk_results_list:
            metric = series.get("metric", {})
            metric_key = json.dumps(metric, sort_keys=True)

            if metric_key not in all_series:
                all_series[metric_key] = {"metric": metric, "values": []}

            values = series.get("values", [])
            all_series[metric_key]["values"].extend(values)

    for series_data in all_series.values():
        series_data["values"].sort(key=lambda x: float(x[0]))

        seen_timestamps = set()
        unique_values = []
        for timestamp, value in series_data["values"]:
            if timestamp not in seen_timestamps:
                unique_values.append([timestamp, value])
                seen_timestamps.add(timestamp)

        series_data["values"] = unique_values

    merged_result["data"]["result"] = list(all_series.values())

    logger.info(f"Merged {len(chunk_results)} chunks into {len(all_series)} series")
    return merged_result
