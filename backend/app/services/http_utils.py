"""Shared HTTP client helpers with bounded retry for transient upstream LLM errors."""

from __future__ import annotations

import logging
import time
from typing import Any

import httpx

logger = logging.getLogger(__name__)

_TRANSIENT_STATUS_CODES = frozenset({429, 502, 503, 504})


def post_json_with_retry(
    url: str,
    *,
    payload: dict[str, Any],
    headers: dict[str, str],
    timeout_seconds: float,
    max_retries: int = 2,
    backoff_seconds: float = 0.3,
) -> dict[str, Any]:
    """Send a JSON POST request and retry briefly on transient upstream status errors."""
    last_exc: httpx.HTTPStatusError | None = None
    with httpx.Client(timeout=timeout_seconds) as client:
        for attempt in range(max_retries + 1):
            resp = client.post(url, json=payload, headers=headers)
            try:
                resp.raise_for_status()
                return resp.json()
            except httpx.HTTPStatusError as exc:
                last_exc = exc
                status_code = exc.response.status_code
                if status_code not in _TRANSIENT_STATUS_CODES or attempt >= max_retries:
                    raise
                delay = backoff_seconds * (2**attempt)
                logger.warning(
                    "Transient HTTP %s from %s (attempt %d/%d); retrying in %.2fs.",
                    status_code,
                    url,
                    attempt + 1,
                    max_retries + 1,
                    delay,
                )
                time.sleep(delay)
    assert last_exc is not None
    raise last_exc
