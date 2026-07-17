"""Versioned market-data contracts."""

from decimal import Decimal
from typing import Literal

from pydantic import computed_field, model_validator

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
