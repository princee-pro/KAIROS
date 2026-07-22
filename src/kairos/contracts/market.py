"""Versioned market-data contracts."""

from datetime import timedelta
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import Field, computed_field, model_validator

from kairos.contracts.base import TimedEventV1
from kairos.contracts.enums import EventKind, SourceStatus
from kairos.contracts.types import Instrument, PositiveDecimal


class MarketQuoteV1(TimedEventV1):
    """Executable top-of-book quote, never a synthetic mid-price fill."""

    schema_version: Literal["market_quote.v1"] = "market_quote.v1"
    kind: Literal[EventKind.MARKET_QUOTE] = EventKind.MARKET_QUOTE
    instrument: Instrument
    bid: PositiveDecimal
    ask: PositiveDecimal
    tradeable: bool
    source_status: SourceStatus

    @model_validator(mode="after")
    def validate_book(self) -> "MarketQuoteV1":
        if self.bid > self.ask:
            raise ValueError("crossed quote: bid cannot exceed ask")
        return self

    @computed_field  # type: ignore[prop-decorator]
    @property
    def mid(self) -> Decimal:
        return (self.bid + self.ask) / Decimal(2)

    @computed_field  # type: ignore[prop-decorator]
    @property
    def spread_bps(self) -> Decimal:
        return ((self.ask - self.bid) / self.mid) * Decimal(10_000)


class HistoricalMarketQuoteV1(MarketQuoteV1):
    """Historical quote with explicit modeled timing and immutable source lineage."""

    schema_version: Literal["historical_market_quote.v1"] = "historical_market_quote.v1"  # type: ignore[assignment]
    time_basis: Literal["MODELED_FROM_PROVIDER_EVENT_TIME"] = "MODELED_FROM_PROVIDER_EVENT_TIME"
    acquisition_run_id: UUID
    source_file_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    timing_policy_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    modeled_receipt_delay_ms: int = Field(gt=0)
    modeled_processing_delay_ms: int = Field(ge=0)
    bid_volume: PositiveDecimal
    ask_volume: PositiveDecimal

    @model_validator(mode="after")
    def validate_modeled_timing(self) -> "HistoricalMarketQuoteV1":
        expected_received = self.event_time + timedelta(milliseconds=self.modeled_receipt_delay_ms)
        if self.received_time != expected_received:
            raise ValueError("received_time does not match the declared modeled receipt delay")
        expected_available = expected_received + timedelta(
            milliseconds=self.modeled_processing_delay_ms
        )
        if self.available_time != expected_available:
            raise ValueError("available_time does not match the declared modeled processing delay")
        return self
