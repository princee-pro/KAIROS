# Prompt for the next Codex session

Open the existing KAIROS repository. Read `AGENTS.md`, `README.md`, the roadmap, ADR-0009 through
ADR-0013, and the large-run validation, adjudication, lineage, and comparison records before changing
anything. Preserve the completed Foundation 0.4 contracts, replay, simulator, research gates,
frontend, private-data boundary, both raw acquisitions, and every frozen evidence file.

The two independent official-JForex acquisitions each contain 574 partitions, 304,218,623 callbacks,
and 573 adjacent boundaries. Strict raw validation correctly leaves both batches failed on the same
registered interval in `p00509_20241007_20241014`. Their separate ADR-0009 adjudications authorize
the same exact 5,536-row exclusion only in a derived dataset. The quarantine-aware comparator passed
on 2026-08-04: all 574 provider payloads are byte-identical, with zero revised partitions, sequence
mismatches, or findings.

ADR-0011 selects run `a050ef31-1133-4afe-b833-aecfc0cb6a1a` as the canonical source solely because
the frozen ADR-0010 lineage already references it. Run
`ea2f9510-7f20-4c6a-b3f7-c5c04c499685` remains immutable byte-identical corroborating evidence.
A create-once canonical-source decision was produced on Windows and passed read-only verification
on 2026-08-08 using repository commit `4ce673c8b76d4a4f2dd9bd588b3976f959ef7d1a`.
Its file SHA-256 is `69e4c814e54472a679f55f483fac4f59c72a517c679d42de192437b601613863`,
its serialization is `LEGACY_WINDOWS_CRLF_EQUIVALENT`, and its decision preserves
`574/574 BYTE_IDENTICAL` partitions. Preserve that private file and both raw acquisitions unchanged.
Materialization is authorized, but `performance_research_ready=false`.

All five production paths in
`docs/data-sources/dukascopy-canonical-materialization-preflight-2026-08-08.md` are approved. The
repository preserves the stdout-only materialization preflight and implements ADR-0013 guarded
production materialization. The next external action is to pin the exact reviewed repository
commit and run only `scripts/preflight_dukascopy_materialization.py` on the authorized host. The
preflight may inspect metadata and stat only the 522 lineage-authorized source partitions' tick and
manifest paths; it must not open any tick payload, create a dataset or validation report, or read
any of the 52 sealed-holdout payloads. Stop and preserve stdout if any check fails.

Do not run the production materializer in that session. A later separately reviewed action must use
the guarded production entry point, which reruns the full guard twice and rechecks critical state
immediately before staging in the same process. It may read only the 522 authorized partitions,
exclude exactly the registered 5,536 rows, and create manifested output. Both raw acquisitions and
all private validation evidence remain unchanged.

Performance research remains blocked until the derived dataset is materialized and independently
validated, regime coverage is reviewed, and the sealed-holdout commitment is frozen. Do not add
credentials, broker connectivity, executable orders, live services, or profitability claims.
Maintain strict typing, at least 95% branch coverage, lint, tests, package build, and frontend checks.
