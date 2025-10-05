import logging
from datetime import datetime
from typing import Optional

logger = logging.getLogger(__name__)


def parse_time(time_value: str) -> Optional[float]:
    """Parses received time format - convert epoch to float, or RFC3339 to +0 timestamp"""
    if not time_value:
        return None

    try:
        if time_value.replace(".", "").isdigit():
            return float(time_value)

        """RFC3339 format is sometimes (for now - no idea why, probably has to do with scope of ranges) generated for Grafana GET requests. These are quite unstable out of box, so not a big deal.
        They seem to work correctly on Prometheus API, but fail on VM API. Such GET requests are bound to fail if that format is used - still investigating"""
        if "T" in time_value:
            dt = datetime.fromisoformat(time_value.replace("Z", "+00:00"))
            return dt.timestamp()

    except Exception as e:
        logger.warning(f"Failed to parse time parameter '{time_value}': {e}")

    return None


def should_split_query(
    start_time: float, end_time: float, min_duration_hours: int
) -> bool:
    duration_hours = (end_time - start_time) / 3600
    return duration_hours > min_duration_hours
