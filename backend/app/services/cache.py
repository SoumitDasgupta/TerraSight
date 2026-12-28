"""Thread-safe bounded TTL cache for analysis results and export descriptors."""

import hashlib
import json
import time
from collections import OrderedDict
from threading import Lock
from typing import Any

from app import config


class TTLCache:
    def __init__(self, max_items: int, ttl_seconds: int) -> None:
        self._max_items = max(1, max_items)
        self._ttl_seconds = max(1, ttl_seconds)
        self._items: OrderedDict[str, tuple[float, Any]] = OrderedDict()
        self._lock = Lock()

    def get(self, key: str) -> Any | None:
        now = time.monotonic()
        with self._lock:
            entry = self._items.get(key)
            if entry is None:
                return None
            expires_at, value = entry
            if now >= expires_at:
                del self._items[key]
                return None
            self._items.move_to_end(key)
            return value

    def set(self, key: str, value: Any, ttl_seconds: int | None = None) -> None:
        ttl = self._ttl_seconds if ttl_seconds is None else max(1, ttl_seconds)
        expires_at = time.monotonic() + ttl
        with self._lock:
            if key in self._items:
                self._items.move_to_end(key)
            self._items[key] = (expires_at, value)
            while len(self._items) > self._max_items:
                self._items.popitem(last=False)

    def clear(self) -> None:
        with self._lock:
            self._items.clear()


def canonical_cache_key(prefix: str, payload: dict[str, Any]) -> str:
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    digest = hashlib.sha256(encoded.encode("utf-8")).hexdigest()[:24]
    return f"{prefix}:{digest}"


ANALYSIS_CACHE = TTLCache(
    max_items=config.ANALYSIS_CACHE_MAX_ITEMS,
    ttl_seconds=config.ANALYSIS_CACHE_TTL_SECONDS,
)

# Stores lightweight parameter dicts keyed by analysis_id so on-demand exports
# (GeoTIFF, GeoJSON, Shapefile, CSV) don't block the main analysis request.
EXPORT_SPEC_CACHE = TTLCache(
    max_items=128,
    ttl_seconds=max(config.EXPORT_TTL_SECONDS, 3600),
)
