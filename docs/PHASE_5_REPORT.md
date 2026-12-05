# PackSmart Phase 5 Report

**Date:** 2026-12-05
**Status:** Implemented and verified against a disposable PostgreSQL 17 database.

## Delivered

- Added a pure Python packing package in `backend/app/packing/` using frozen input/result dataclasses and `Decimal` geometry. The package has no FastAPI, SQLAlchemy, database, or application-settings imports.
- Implemented exact canonical millimeter inputs, six axis permutations with duplicate orientations removed, rotation restrictions, positive-volume overlap checks, boundary containment, and deterministic maximal-free-space splitting/pruning.
- Implemented four independently selectable deterministic strategies: First Fit Decreasing, Best Fit Decreasing, Largest Volume First, and Space-Aware. Priority ordering is consistent across them: lower numeric priority first, null last, then descending volume and stable run-local order.
- Enforced limits in the pure engine and API: at most 1,000 physical package instances and 50 physical container instances. Null container availability expands to exactly one.
- Added an independent result validator for package accounting, references/indices, orientations, geometry, collisions, bounds, and per-container weight summaries.
- Added owner-scoped synchronous `POST /api/v1/projects/{project_id}/packing-runs`. The service normalizes differing source units, snapshots source and canonical inputs, expands physical instances, invokes the engine, and persists the run, run containers, run items, placements, and unplaced reasons in one request transaction. A failure rolls the transaction back.
- Preserved existing deletion behavior and snapshots. Multi-container runs keep the run-level source-container reference/name null. Each physical container keeps its own source reference and snapshot.
- No migration was necessary; the existing Phase 2 schema supports the required run snapshot behavior and same-run placement constraints. Phase 5 does not write Phase 7 utilization metrics.

## Defined policies

- Dimensions are canonicalized to millimeters before geometric calculations. Source dimensions and units remain in snapshots. Mixed source units are supported and never compared directly.
- Package/container weights are kilograms. Unknown package weight is never treated as zero. A known weight that would exceed a container limit is rejected; unknown-weight items may be placed, but that container's weight status is `unknown`, known subtotal remains separate, and actual total is null.
- Existing placement dimensions/coordinates use `Numeric(12, 3)` millimeters. Exact source conversions requiring more than three fractional millimeter places are rejected before run creation; no rounding is applied.
- Unplaced reasons are `WEIGHT_LIMIT_EXCEEDED`, `CAPACITY_EXHAUSTED`, or `HEURISTIC_PLACEMENT_FAILED`. A heuristic failure does not claim geometric impossibility.
- `CAPACITY_EXHAUSTED` is conservative: the package must fit at least one available physical container in an allowed orientation, no geometric candidate may exist in the current arrangement, and every compatible physical container must be demonstrably full. The engine tracks occupied volume as `Decimal` from placed oriented dimensions and compares exact values with original internal container volume. Unused or partially occupied compatible containers lead to `HEURISTIC_PLACEMENT_FAILED` unless the weight rule applies. Containers incompatible with the package do not prevent a capacity classification.
- The independent validator recomputes occupied volume from submitted placements instead of trusting engine counters or result summaries. Exact full volume is a sufficient proof, not a complete geometric solver: unused but unusable fragmented regions may still exist, so such heuristic failures do not claim geometric impossibility.
- FFD uses the first feasible candidate in stable container/free-space/orientation order. BFD minimizes local free-box residual and then axis slack. LVF chooses the largest-volume container with a feasible candidate. Space-Aware minimizes unusable fragmented regions, then keeps the largest usable region, with stable tie-breaks. None promises global optimality.

## API shape

Request:

```json
{
  "container_definition_ids": ["<container-uuid>"],
  "package_definition_ids": ["<package-uuid>"],
  "strategy": "first_fit_decreasing",
  "configuration": {}
}
```

The `201` response contains a completed run, per-container placed counts and weight status, placed package indices and coordinates/dimensions in millimeters, unplaced package indices/reasons, and `validation: "passed"`. No run-history GET, placement pagination, utilization metric, strategy comparison, visualization, or AI API is implemented in this phase.

## Verification evidence

All database operations below used the disposable container `packsmart-phase5-verification` (`postgres:17`) on localhost port 55436 and database `packsmart_phase5_test`. The persistent `packsmart-postgres` container was only inspected read-only before testing; it reported container ID `1b36652dac89406758dfe59dcf630056b8a056f960fe5570621c436cb615ab2b`, state `running`, health `healthy`. No test, migration, or query was directed to that persistent database.

Commands executed from `backend`:

```powershell
python -m compileall -q app tests
python -m unittest discover -s tests -p test_packing_engine.py -v
python -m alembic upgrade head
python -m alembic check
python -m unittest discover -s tests -v
```

Results:

- Python compilation completed successfully.
- Pure engine suite: **43 tests passed**, including the capacity, free-space, strategy, weight, and invalid-result regressions.
- PostgreSQL 17 Alembic upgrade on the fresh disposable database applied migrations `20261205_01`, `20261205_02`, and `20261205_03` successfully.
- `alembic check`: **No new upgrade operations detected**.
- Full backend suite: **101 tests passed** (authentication/project, container/package, Phase 2 database constraints, Phase 5 API/integration, pure engine, and unit conversion).
- Phase 5 PostgreSQL API tests: **12 passed**, including project-definition scoping, mixed-unit snapshots, precision and instance-limit rejection, multi-container placement persistence, unplaced reason snapshots, unknown weights, source deletion preservation, and rollback after both engine and persistence failures.
- The API registered `POST /api/v1/projects/{project_id}/packing-runs`.

The complete suite used a cryptographically random process-only JWT test secret. The temporary secret was not written to project files.

Capacity regression coverage includes exact-full containers, partially occupied containers, unused compatible containers, multiple compatible and incompatible physical containers, fragmented free-space heuristic failures, the previous two 6×6×6 packages in one 10×10×10 container case, and independent validator rejection/acceptance of false and proven capacity claims.

The new free-space tests confirmed partial subtraction, boundary touching, overlapping maximal regions, deterministic duplicate/contained pruning, zero-volume rejection, repeated updates, and preservation of a usable future region. No defect requiring replacement of the six-way maximal-free-space algorithm was found.

Independent-validator tests now reject overlaps, invalid orientation mappings, forbidden rotation, wrong known/actual weight totals, false passed status for unknown weights, duplicate package accounting, unknown container references, out-of-bounds placement, known overweight placement, and unsupported capacity-exhaustion reasons.

## Boundaries and remaining work

The current implementation is synchronous and heuristic. `HEURISTIC_PLACEMENT_FAILED` means the selected heuristic did not find a placement; it is not a proof that no arrangement exists. Strategy configuration must be empty until supported options have documented semantics. No frontend changes, migration, commit, push, visualization, utilization metrics, strategy comparison, or AI integration were performed.
