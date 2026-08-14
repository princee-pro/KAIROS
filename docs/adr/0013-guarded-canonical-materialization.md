# ADR 0013: Guarded canonical materialization

Date: 2026-08-10
Status: Accepted

## Context

The standalone canonical materialization preflight is deliberately read-only. Its JSON report is
useful for independent inspection, but accepting an earlier report as write authority would leave a
time-of-check/time-of-use gap before materializer staging. During that gap, the repository, frozen
evidence, source metadata, physical paths, or create-once destinations could change.

At the time of this decision, the production paths for the canonical batch, lineage plan, canonical
decision, derived dataset, and independent validation report were explicitly approved. Production
materialization remained a separate action and had not run.

## Decision

KAIROS preserves the standalone read-only preflight and makes the production materializer a
separate guarded entry point with no unguarded public write path.

The guarded materializer:

1. requires the repository root, an explicitly supplied exact 40-character commit, the raw root,
   all three evidence/source paths, and both create-once destinations, then binds all six private
   paths to frozen approved absolute-path pins;
2. binds the running materializer module to the repository whose HEAD and clean state are checked;
3. runs the complete read-only preparation twice in the same process, without accepting a prior
   serialized preflight report as authority;
4. compares the two private prepared states, including resolved physical paths and filesystem
   identities for every one of the 522 authorized tick and manifest targets;
5. immediately before staging, rechecks repository HEAD, cleanliness and index flags; the decision
   bytes, serialization and SHA-256; lineage, acquisition-plan and batch-manifest hashes; physical
   path identities; and both destination absences;
6. restricts the frozen public writer to Windows, requires it to be run on the separately
   authorized host, locks the verified output parent against namespace replacement, transitions
   directly from the final check to exclusive staging without returning to the shell, and keeps
   that parent capability through publication;
7. iterates only the 522 lineage entries, opens each tick relative to a native handle for its
   identity-bound, non-reparse partition directory, and never enumerates or opens the 52 holdout
   payloads;
8. rejects a partition-directory junction or a tick-file reparse point before opening its target,
   and validates the opened tick handle's exact identity and state before reading any bytes;
9. hashes and parses each pinned JSON input from the same in-memory bytes;
10. copies and hashes the exact tick stream consumed. Pass-through output is that verified copy; the
   quarantined partition is transformed only from a verified staging snapshot;
11. rechecks staging and parent identities, publishes by an atomic operating-system no-replace
    rename anchored to the locked parent, and removes only a staging directory whose filesystem
    identity still matches the directory created by this process.

The standalone preflight remains non-writing and reports `production_materialization_executed=false`.
Its result never substitutes for the guarded materializer's live checks.

## Consequences

A change before staging aborts without creating output. A payload or manifest change detected after
staging removes owned staging and leaves no derived dataset. A concurrently created final target is
never replaced. Unsupported operating systems without an atomic no-replace directory publication
primitive fail closed.

The public writer always uses the frozen production pins and fails closed away from Windows.
Synthetic tests use a private helper with fixture-specific pins, including POSIX coverage of the
portable core, so production callers cannot redirect the exported writer by overriding its hashes,
UUIDs, quarantine, or paths. Operational policy separately authorizes the production host. The
approved physical paths extend the existing evidence-only `DukascopyMaterializationPinsV1` through
the explicit `DukascopyMaterializationPinsV2` contract; V1 serialization remains unchanged. A stale
staging sibling from a hard process or host failure causes later guards to fail for reviewed
recovery; normal exceptions and interrupts clean owned staging before returning control. Releasing
the parent lock is best-effort after the irreversible atomic publication boundary so a release
error cannot falsely report that a committed dataset was not created.

The safety model retains the existing immutable-raw-store and host-ACL boundary. An actor able to
violate that boundary and substitute a same-volume hard link can cause a wrong file handle to be
opened, although its file identity is rejected before any bytes are read. Symlink, junction, and
reparse-point substitutions are rejected before their tick target is opened.

The output directory's immediate parent must already exist so a failed materialization does not
leave newly created parent directories. The independent validation report is not written by the
materializer; it remains the create-once output of the later independent validator.

The implementation work package for this decision changed only repository code and synthetic
tests. It did not access private storage, run the production preflight, create the production
dataset, or authorize performance research.

## Post-adoption evidence received 2026-08-11

The reviewed post-materialization handoff records that the guarded production path later passed at
exact repository commit `fa4f7b3e79ea9833bd2429cfa08acb9f3f364ed5`. It produced 522
pre-holdout partitions and 280,870,803 callbacks after the exact authorized 5,536-row exclusion;
all 52 final-holdout partitions remained `DO_NOT_READ_OR_MATERIALIZE`.

The separate independent validator also passed for 522 partitions and 280,870,803 callbacks, with
exactly 5,536 quarantined rows, `findings=[]`, `raw_evidence_read=false`, and
`holdout_payload_read=false`. This operational evidence confirms adoption of the decision; it does
not alter the decision itself or authorize performance research. See the
[post-materialization validation handoff](../data-sources/dukascopy-canonical-materialization-validation-handoff-2026-08-11.md).
