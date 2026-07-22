"""Canonical event encoding and strict schema dispatch."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from typing import Any

from pydantic import ValidationError

from kairos.contracts import (
    EconomicReleaseV1,
    HistoricalMarketQuoteV1,
    MarketQuoteV1,
    ReplayEventV1,
)
from kairos.replay import canonical_event_bytes


class UnsupportedEventSchemaError(ValueError):
    """Raised when KAIROS has no parser for a stored event version."""


class EventDecodeError(ValueError):
    """Raised when a known event schema fails validation."""


def parse_event(document: Mapping[str, Any]) -> ReplayEventV1:
    """Dispatch a document to the exact immutable contract version it declares."""
    schema_version = document.get("schema_version")
    try:
        if schema_version == "historical_market_quote.v1":
            return HistoricalMarketQuoteV1.model_validate(document)
        if schema_version == "market_quote.v1":
            return MarketQuoteV1.model_validate(document)
        if schema_version == "economic_release.v1":
            return EconomicReleaseV1.model_validate(document)
    except ValidationError as exc:
        raise EventDecodeError(f"invalid {schema_version} event: {exc}") from exc
    raise UnsupportedEventSchemaError(f"unsupported event schema: {schema_version!r}")


def event_json(event: ReplayEventV1) -> str:
    return canonical_event_bytes(event).decode("utf-8")


def event_sha256(event: ReplayEventV1) -> str:
    return hashlib.sha256(canonical_event_bytes(event)).hexdigest()


def parse_event_json(value: str) -> ReplayEventV1:
    try:
        document = json.loads(value)
    except json.JSONDecodeError as exc:
        raise EventDecodeError(f"invalid event JSON: {exc}") from exc
    if not isinstance(document, dict):
        raise EventDecodeError("event JSON must contain an object")
    return parse_event(document)
