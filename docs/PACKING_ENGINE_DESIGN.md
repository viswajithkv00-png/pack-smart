# PackSmart Packing Engine Design

## Scope and boundaries

Phase 5 implements a deterministic heuristic engine in `backend/app/packing`. The engine uses immutable dataclasses and `Decimal` values, and imports no FastAPI, SQLAlchemy, database, or application configuration modules. The service converts normalized source definitions into engine values, validates the result independently, and persists the run and all snapshots/results in the request transaction.

The heuristics are deterministic for identical inputs and strategy version. They do not prove geometric impossibility, global optimality, or maximum utilization. Phase 5 does not implement visualization, utilization metrics, strategy comparisons, or AI recommendations.

## Inputs, limits, and normalization

- The API converts every source dimension to canonical millimeters with `app.core.units.to_millimeters` before creating engine inputs. Container and package source units may differ; the engine receives millimeters only.
- Source dimensions and units remain unchanged in `RunContainer`, `RunItem`, and the run's immutable JSON input snapshot. Snapshot entries also record their canonical millimeter values.
- Package and container weights are kilograms. A missing package weight is unknown, never zero.
- Lower numeric priority is higher priority; null priority sorts last. All strategies order by `(priority nullness, ascending priority, descending volume, stable item index, stable instance ID)`.
- `quantity_available = null` expands to exactly one container instance.
- A request accepts at most 1,000 physical package instances and 50 physical container instances. The API and pure engine both enforce the bounds.
- Each physical item gets a stable source-ID/index instance identifier and a zero-based run-local index.
- Strategy configuration is currently an empty object. Unsupported keys are rejected rather than ignored.
- Existing placement columns use `Numeric(12, 3)` millimeters. An exact source-unit conversion that produces more than three fractional millimeter places is rejected before the run is created; values are never rounded to fit the current schema.

## Geometry and orientations

Coordinates are millimeters with X along container length, Y along width, and Z along height. The origin is the minimum corner of the container (bottom-front-left). A placement stores its physical item/container index, XYZ coordinates, oriented dimensions, and axis permutation.

The six supported permutations are `XYZ`, `XZY`, `YXZ`, `YZX`, `ZXY`, and `ZYX`. Equal resulting dimension triples are deduplicated in that order. Rotation-disabled packages use only `XYZ`. Face, edge, and corner contact are allowed; only positive-volume overlap is a collision. All comparisons use exact Decimal arithmetic without a collision tolerance.

## Free-space representation

Each container starts with one free-space box. After a candidate placement, intersected maximal free-space boxes are split into up to six axis-aligned regions around the item. The resulting boxes can overlap one another, as maximal empty rectangles do. Invalid boxes, exact duplicates, and boxes fully contained in another are removed in a stable order. Candidate anchors are the lower corner of each free-space box. Every candidate is also checked against all actual placed boxes, so overlapping free-space records cannot authorize a duplicate or colliding placement. The final independent validator is authoritative.

## Strategies and tie-breaking

All strategies first use the shared priority/volume/stable-instance package order. Feasible candidates are generated in container-index, free-space coordinate, and orientation order.

| Strategy | Candidate selection |
| --- | --- |
| `first_fit_decreasing` | First candidate in the stable generation order. |
| `best_fit_decreasing` | Minimize candidate free-box volume minus item volume, then sorted per-axis slack, container index, free-space coordinates, and orientation. This is a local heuristic because maximal free boxes may overlap. |
| `largest_volume_first` | Choose the largest-volume physical container that has any feasible candidate; then prefer its earliest free-space/orientation candidate. This differs from FFD's first-container choice. |
| `space_aware` | Minimize the number of resulting regions that cannot fit any remaining package orientation; then maximize the largest usable remaining region; then minimize region count and use stable container/coordinate/orientation ties. |

These scores are heuristics only and make no optimality guarantee.

## Weight and unplaced policies

Known package weights accumulate against each container's optional maximum payload. A known package is rejected when adding it would exceed that limit. Unknown-weight packages may still be placed, including in capped containers, but make that container's status `unknown`; actual total payload is then null, while known subtotal remains available. A complete known set within the limit has status `passed`. The engine does not claim unknown weight as zero. `failed` is reserved for a detected violation and is rejected by result validation.

Each physical package is either placed once or returned with one reason:

- `WEIGHT_LIMIT_EXCEEDED`: geometric candidates exist, and every candidate is blocked because its known cumulative payload would exceed that container's limit.
- `CAPACITY_EXHAUSTED`: no geometric candidate remains in the current arrangement; the package fits at least one physical container in an allowed orientation; and every compatible physical container is proven full. The engine tracks occupied volume from placed oriented dimensions using `Decimal` and compares it exactly with each compatible container's internal volume. Containers that cannot fit the package are excluded. A used or partially occupied container is not evidence of exhaustion.
- `HEURISTIC_PLACEMENT_FAILED`: the selected heuristic did not find a feasible placement and the full-volume proof is not satisfied. This includes unused or partially occupied compatible containers and does not prove that no valid arrangement exists.

The full-volume condition is a conservative sufficient proof. It does not discover every geometrically impossible case: a compatible container can have unused volume that is fragmented or shaped so the package cannot fit. In such cases, the result remains `HEURISTIC_PLACEMENT_FAILED` because the heuristic does not prove impossibility. The independent result validator recomputes each container's occupied volume from submitted placement dimensions; it does not trust engine counters or summaries when accepting `CAPACITY_EXHAUSTED`.

Unplaced items are persisted as `RunItem` records with `unplaced_reason`; they have no placement row.

## Independent result validation

Before persistence, validation rechecks strategy/run identity, unique input IDs, exact one-time package accounting, valid container/item references and indices, allowed orientation-to-dimension mappings, positive finite dimensions, nonnegative finite coordinates, bounds, pairwise collision freedom, weight limits, capacity-exhaustion full-volume evidence, and per-container counts and weight summaries. A validation error aborts the whole persistence transaction.

The validator proves the listed geometric and accounting invariants for the returned layout. It does not prove that a heuristic found the best layout or that an unplaced item is impossible to place.

## API and persistence

`POST /api/v1/projects/{project_id}/packing-runs` requires a bearer token and owner-scoped project. Selected source definitions must belong to that project. A synchronous request creates one `PackingRun`, one `RunContainer` per expanded physical container, one `RunItem` per expanded physical package, and one `PackingPlacement` per placed item in the request's single transaction. Multi-source-container runs leave the singular run-level source-container reference/name snapshot null; each run container keeps its own source reference and snapshot. Source FKs retain their existing `SET NULL` behavior while snapshots remain intact.

Coordinates and placed dimensions are canonical millimeters. Existing run snapshot dimension columns retain each source unit/value; the JSON input snapshot records both source and canonical values. No Phase 7 metric tables are populated and no schema migration was required.

## Tests and current verification

Pure engine tests cover geometry, boundary contact, rotations, free-space pruning, input expansion/limits, deterministic strategies, priority, weights, unplaced reasons, and invalid result accounting. PostgreSQL API tests cover snapshots, multi-container persistence, unknown/over-limit weights, owner isolation, source deletion, and rollback. Run commands and actual results are recorded in `PHASE_5_REPORT.md` after final verification.
