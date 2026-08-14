# Dukascopy JForex partitioned acquisition runbook

> Historical runbook. Both 574-partition acquisitions, their validations and adjudications, the
> comparison, materialization, independent validation, regime review, and SEALED commitment are
> complete. Do not execute any phase or run JForex again. Preserve the procedure below for audit
> history and use the
> [final Foundation reconciliation](dukascopy-final-foundation-reconciliation-2026-08-11.md) for
> current status.

## Historical status before the full acquisitions

The acquisition software and validators are implemented and tested. On 2026-07-22, the checked-in
exporter compiled successfully in JForex demo and its first controlled one-week runtime batch passed
validation. A second independent one-week batch also passed, and the two compressed partitions were
byte-identical with zero revised rows. Two independent controlled two-partition boundary smokes also
passed: both partitions were byte-identical, all 963,951 keyed rows were unchanged, and each batch
had one clean adjacent boundary. On 2026-07-29 the range, holdout, private evidence, and 931.47 GB
`E:` capacity gates passed. At that time no multi-year batch had been authorized or downloaded; the
external-drive route and one-week route smoke were the remaining pre-run gates.

The hashes and aggregate boundary evidence are recorded in the
[two-partition smoke validation](dukascopy-jforex-two-partition-smoke-validation-2026-07-22.md).
The approved range, storage estimates, chronological roles, and remaining authorization gate are
recorded in the
[multi-year preflight](dukascopy-jforex-multiyear-preflight-2026-07-22.md).

The approved external-drive routing design is recorded in
[the storage-routing gate](dukascopy-jforex-storage-routing-2026-07-29.md). At issuance, a
multi-year date range could not start until its read-only preflight, junction probe, and routed
one-week smoke passed. The website CSV exporter and unofficial `.bi5` downloaders were never
authorized.

## What the new exporter does

`tools/dukascopy-jforex/KairosPartitionedTickExporter.java`:

- uses only the official `IHistory.readTicks` API;
- ignores live ticks, bars, messages, and account callbacks;
- never obtains an order engine or submits an order;
- exposes inclusive start, exclusive end, and partition days in the Local Run parameter dialog;
- validates midnight UTC alignment and exact partition divisibility before downloading;
- requests one partition at a time;
- writes immutable `ticks.csv.gz` files with paired bid, ask, and volumes;
- freezes plan, partition, tick, and final batch hashes; and
- stops itself after the final partition or after any failure.

The official [`Configurable` annotation](https://www.dukascopy.com/client/javadoc3/com/dukascopy/api/Configurable.html)
causes the three public parameters to appear before strategy start. The official
[`IHistory.readTicks` documentation](https://www.dukascopy.com/client/javadoc3/com/dukascopy/api/IHistory.html#readTicks-com.dukascopy.api.Instrument-long-long-com.dukascopy.api.LoadingDataListener-com.dukascopy.api.LoadingProgressListener-)
documents asynchronous streaming and the completion callback used by the exporter.

## Phase A — compile-only confirmation

Status: passed in the user's JForex demo environment on 2026-07-22. The compile evidence is hashed
in the [partitioned pilot validation](dukascopy-jforex-partitioned-pilot-validation-2026-07-22.md).

1. Open JForex Desktop and use the **demo** environment.
2. Create a strategy named `KairosPartitionedTickExporter`.
3. Replace the generated source with the complete checked-in Java file.
4. Compile it.
5. Stop if compilation reports any error. Do not change code merely to suppress an error; preserve
   the exact message and report it to KAIROS.
6. Do not start the multi-year export yet.

The default parameters remain:

```text
From UTC (inclusive): 2024-01-08T00:00:00.000Z
To UTC (exclusive):   2024-01-15T00:00:00.000Z
Partition days:       7
```

## Phase B — preflight an approved date range

After the range is approved, run the Python preflight first:

```bash
uv run python scripts/plan_dukascopy_batch.py \
  <FROM_UTC> \
  <TO_EXCLUSIVE_UTC> \
  --partition-days 7
```

This command downloads nothing. Confirm the boundaries, partition count, IDs, and contract hash.
The overall duration must divide exactly into seven-day partitions. Use the exact same values in
the JForex Local Run dialog.

## Phase C — acquire twice in JForex

Status: both one-week batches passed independently and their comparison reports `BYTE_IDENTICAL`.
Both independent two-partition boundary batches also passed and compare as `BYTE_IDENTICAL`.
Range, holdout, evidence, and capacity are approved. Do not start a multi-year range until the
external-drive route smoke passes and the first-run card is issued.

For each of two independent runs:

1. Select **Local Run**, never Remote Run.
2. Enter the reviewed start and exclusive end exactly as `.000Z` UTC timestamps.
3. Enter `7` partition days.
4. Start the strategy and leave JForex open.
5. Do not move or edit files while it is running.
6. Success requires the final console line to report `allPartitionsLoaded=true` and the expected
   partition count.
7. Preserve failed or partial batch directories unchanged. They are diagnostic evidence and are
   never accepted by the validator.
8. Launch the second run separately. Its UUID must differ from the first run.

Each run appears privately under:

```text
<JForex files>/KAIROS/jforex-partitioned/<plan key>/<batch UUID>/
```

Do not upload the directory to GitHub. Move or copy it only to ignored private storage such as:

```text
data/raw/eur_usd/dukascopy/jforex-batches/<plan key>/<batch UUID>/
```

## Phase D — validate and compare

Validate each batch independently:

```bash
uv run python scripts/validate_dukascopy_batch.py <FIRST_BATCH_DIRECTORY>
uv run python scripts/validate_dukascopy_batch.py <SECOND_BATCH_DIRECTORY>
```

Then compare them:

```bash
uv run python scripts/compare_dukascopy_batches.py \
  <FIRST_BATCH_DIRECTORY> \
  <SECOND_BATCH_DIRECTORY>
```

Exit code `0` from the comparison means both individual batches passed and no historical revision
was detected. `SEMANTICALLY_IDENTICAL` is acceptable only when keyed numeric values are identical;
the serialization warning remains recorded. Any missing, extra, or revised keyed row blocks the
revision gate.

## Phase E — freeze private source evidence

Place these three existing files together in one ignored private directory:

- the complete Dukascopy permission-response PDF;
- the applicable Terms of Use PDF; and
- the historical-export documentation PDF.

Use simple filenames such as `permission.pdf`, `terms.pdf`, and `export-documentation.pdf`. Then run:

```bash
uv run python scripts/freeze_dukascopy_evidence.py \
  --permission <PRIVATE_DIRECTORY>/permission.pdf \
  --terms <PRIVATE_DIRECTORY>/terms.pdf \
  --documentation <PRIVATE_DIRECTORY>/export-documentation.pdf \
  --output <PRIVATE_DIRECTORY>/source-evidence-manifest.json

uv run python scripts/validate_dukascopy_evidence.py \
  <PRIVATE_DIRECTORY>/source-evidence-manifest.json
```

The manifest records exact hashes but does not copy, publish, or legally interpret any document.
All four files remain private.

## Fail-closed acceptance rules

A batch is rejected if any of the following occurs:

- plan, partition, tick, or manifest hashes disagree;
- JForex reports an incomplete partition or batch;
- a requested/progress interval differs;
- a callback is malformed, out of range, out of order, non-EUR/USD, non-positive, or crossed;
- partition row counts or event ranges disagree with manifests;
- an adjacent partition begins at or before the prior partition's last event;
- an unexpected or missing partition directory exists; or
- the acquisition happened before the historical interval ended.

At issuance, even two clean repeated batches remained blocked from performance research until the
range/regime review, private source-evidence verification, derived availability manifests under
ADR-0007, and all leakage/holdout gates passed. The banner above records the subsequent status
without rewriting that historical acceptance rule.
