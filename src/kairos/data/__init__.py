"""Data integrity, storage, interchange, provenance, and quality APIs."""

from kairos.data.codec import (
    EventDecodeError,
    UnsupportedEventSchemaError,
    event_json,
    event_sha256,
    parse_event,
    parse_event_json,
)
from kairos.data.jsonl import JsonlReadError, iter_jsonl, write_jsonl
from kairos.data.manifest import (
    DatasetFileV1,
    DatasetManifestV1,
    build_manifest,
    sha256_file,
)
from kairos.data.parquet import ParquetIntegrityError, iter_parquet, write_parquet
from kairos.data.quality import (
    DataQualityGate,
    QualityCode,
    QualityFindingV1,
    QualityPolicyV1,
    QualityReportV1,
    QualitySeverity,
)
from kairos.data.raw_store import (
    AppendOnlyEventStore,
    DuplicateStoredEventError,
    RawRecordV1,
    RawStoreIntegrityError,
    RawStoreLockedError,
    StoreVerificationV1,
)

__all__ = [
    "AppendOnlyEventStore",
    "DataQualityGate",
    "DatasetFileV1",
    "DatasetManifestV1",
    "DuplicateStoredEventError",
    "EventDecodeError",
    "JsonlReadError",
    "ParquetIntegrityError",
    "QualityCode",
    "QualityFindingV1",
    "QualityPolicyV1",
    "QualityReportV1",
    "QualitySeverity",
    "RawRecordV1",
    "RawStoreIntegrityError",
    "RawStoreLockedError",
    "StoreVerificationV1",
    "UnsupportedEventSchemaError",
    "build_manifest",
    "event_json",
    "event_sha256",
    "iter_jsonl",
    "iter_parquet",
    "parse_event",
    "parse_event_json",
    "sha256_file",
    "write_jsonl",
    "write_parquet",
]
