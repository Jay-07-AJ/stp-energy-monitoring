"""Single parameter catalogue shared with the React app."""

from __future__ import annotations

import json
from functools import lru_cache

from app.config import SHARED


@lru_cache
def catalogue() -> dict:
    return json.loads(SHARED.read_text(encoding="utf-8"))


def parameters() -> list[dict]:
    return catalogue()["parameters"]


def by_key() -> dict[str, dict]:
    return {item["key"]: item for item in parameters()}


def keys() -> list[str]:
    return [item["key"] for item in parameters()]


def measured_keys() -> list[str]:
    return [item["key"] for item in parameters() if not item["calculated"]]


def categories() -> list[dict]:
    return catalogue()["categories"]
