# Prompt for the next Codex session

Open the existing KAIROS repository. Read `AGENTS.md`, `README.md`, the roadmap, ADR-0009
through ADR-0011, and the large-run validation, adjudication, lineage, and comparison records before
changing anything. Preserve the completed Foundation 0.4 contracts, replay, simulator, research
gates, frontend, private-data boundary, both raw acquisitions, and every frozen evidence file.

The two independent official-JForex acquisitions each contain 574 partitions, 304,218,623 callbacks,
and 573 adjacent boundaries. Strict raw validation correctly leaves both batches failed on the same
registered interval in `p00509_20241007_20241014`. Their separate ADR-0009 adjudications authorize
the same exact 5,536-row exclusion only in a derived dataset. The quarantine-aware comparator passed
on 2026-08-04: all 574 provider payloads are byte-identical, with zero revised partitions, sequence
mismatches, or findings.

ADR-0011 selects run `a050ef31-1133-4afe-b833-aecfc0cb6a1a` as the canonical source solely because
the frozen ADR-0010 lineage already references it. Run
`ea2f9510-7f20-4c6a-b3f7-c5c04c499685` remains immutable byte-identical corroborating evidence.
A create-once canonical-source decision was already produced on Windows. Its semantic contract
passed, but its file used CRLF because the pre-fix writer relied on platform text-mode newline
translation. Preserve that file unchanged and verify it with
`scripts/verify_dukascopy_canonical_source_decision.py`; verification must rebuild the expected
decision from the frozen comparison and lineage inputs and accept only exact canonical LF bytes or
their exact legacy Windows CRLF equivalent. Do not overwrite the existing decision or select a
source by convenience, quality preference, or timestamp.

After that decision passes, the next repository-side work is a fail-closed derived materializer. It
may read only the 522 lineage-authorized pre-holdout partitions from the canonical acquisition,
exclude exactly the registered 5,536 rows, and produce new manifested output. It must never read or
materialize any of the 52 sealed-holdout partitions. Both raw acquisitions and all validation
evidence remain unchanged and private.

Performance research remains blocked until derived materialization is implemented and independently
validated, regime coverage is reviewed, and the sealed-holdout commitment is frozen. Do not add
credentials, broker connectivity, executable orders, live services, or profitability claims.
Maintain strict typing, at least 95% branch coverage, lint, tests, package build, and frontend checks.
