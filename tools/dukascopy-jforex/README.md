# KAIROS JForex historical exporter

`KairosHistoricalTickExporter.java` is a historical-only JForex strategy for the fixed Foundation
0.4 EUR/USD pilot. It never obtains an order engine, reads account fields, or submits an order. It
uses the official `IHistory.readTicks` callback supplied by Dukascopy Support.

## Run locally in JForex Desktop

1. Install and open the official JForex Desktop application.
2. Sign in to a **demo** environment locally. Never put credentials in this source file, GitHub, a
   KAIROS folder, ChatGPT, or Codex.
3. In JForex, create a new strategy named `KairosHistoricalTickExporter`.
4. Replace the generated source with the complete contents of
   `KairosHistoricalTickExporter.java`.
5. Compile it in the JForex editor. Do not run it unless compilation reports success.
6. Select **Local run**. The strategy requests only
   `[2024-01-08T00:00:00.000Z, 2024-01-14T23:59:59.999Z]` and stops itself when loading finishes.
7. Read the exact private output path printed in JForex's Messages tab.

Each run creates a UUID-named directory under JForex's approved files directory:

```text
KAIROS/jforex-pilot-2024-01-08/<run UUID>/
  ticks.csv
  acquisition-manifest.json
  exporter.log
```

The unique directory prevents accidental overwrites. Keep it private and do not commit it to
GitHub. Run the exporter a second time into its automatically generated second UUID directory so
KAIROS can compare the two acquisitions for revisions. Attach the two directories as private ZIP
files in ChatGPT Work, or copy them into the ignored `data/raw/` tree if working in a local clone.

## Verification performed in the repository

The source is compiled during development against Dukascopy's official
[`JForex-API` 2.13.99 artifact](https://www.dukascopy.com/client/jforexlib/publicrepo/com/dukascopy/api/JForex-API/2.13.99/JForex-API-2.13.99.jar),
whose SHA-256 was
`bad5923eb37b07aaf3f8f257eec1cfec57d645c1f61ea68ec2b7e179d3736ac2` when verified on
2026-07-22. Bytecode inspection confirms that the exporter references `IHistory.readTicks` and the
approved JForex files directory, with no `IEngine`, `getEngine`, `getAccount`, or order-submission
reference. The Python handoff validator is covered by the repository test suite.

Successful Java compilation proves API compatibility only; JForex must still report
`allDataLoaded=true`, and the generated files must pass `scripts/validate_dukascopy_pilot.py` before
any data can be considered technically accepted.

The validator will continue to report `research_ready=false` until two acquisitions are compared
and KAIROS approves an explicit point-in-time availability policy.
