# PackSmart Packing Engine Design

## Scope

The packing engine is a pure Python domain module. It will eventually calculate positions/orientations and return the same result for the same canonical input, strategy version, and configuration. It does not guarantee globally optimal packing. Phase 2 documents its boundary only; it implements no strategy or geometry routine.

## Dependency boundary

The engine may import Python standard-library types and PackSmart engine contract modules. It must not import FastAPI, SQLAlchemy, database sessions, settings, or provider SDKs. Services convert database definitions to immutable engine inputs and persist validated output in one SQLAlchemy transaction.

## Input contract

Future immutable types:

```python
@dataclass(frozen=True)
class Dimension3D:
    length: Decimal
    width: Decimal
    height: Decimal
    unit: str

@dataclass(frozen=True)
class PackageTypeInput:
    source_id: UUID
    name: str
    dimensions: Dimension3D
    quantity: int
    allow_rotation: bool
    weight: Decimal | None = None
    priority: int | None = None

@dataclass(frozen=True)
class PackingInput:
    container: Dimension3D
    package_types: tuple[PackageTypeInput, ...]
    strategy_name: str
    strategy_version: str
    configuration: Mapping[str, object]
    container_count_limit: int | None = None
```

Validate positive finite dimensions and quantity, supported unit, optional positive weight, nonnegative priority, and strategy configuration before calculation. Inputs may specify different supported units: never assume package and container units match. Convert every package and container dimension to one documented canonical unit before any geometric calculation. Preserve each declared input unit in snapshots and identify the canonical unit used in results.

The Phase 4 source API uses `app.core.units` for exact `Decimal` conversion to millimeters: `mm` × 1, `cm` × 10, `m` × 1000, and `in` × 25.4. It preserves source dimensions and units in PostgreSQL and exposes derived millimeter dimensions in API responses. The engine must consume canonical millimeters and must never compare source dimensions from different units directly. Source values are limited to the existing `Numeric(12, 3)` range: positive, finite, at most three meaningful fractional places, and no greater than `999999999.999`. No rounding is used to make invalid source values acceptable.

## Coordinate and orientation convention

- X is container length.
- Y is container width.
- Z is container height.
- Package origin coordinates identify its minimum corner.
- The placement stores oriented length/width/height and rotation permutation.
- Allowed rotation permutations are `XYZ`, `XZY`, `YXZ`, `YZX`, `ZXY`, and `ZYX`; when rotation is disallowed, only `XYZ` is valid.
- Future package handling may add a set of permitted orientations; never assume all six rotations when the input forbids rotation.

## Output contract

```python
@dataclass(frozen=True)
class PlacementResult:
    item_index: int
    container_index: int
    position_x: Decimal
    position_y: Decimal
    position_z: Decimal
    placed_length: Decimal
    placed_width: Decimal
    placed_height: Decimal
    rotation_type: str

@dataclass(frozen=True)
class UnplacedResult:
    item_index: int
    reason: str

@dataclass(frozen=True)
class PackingResult:
    placements: tuple[PlacementResult, ...]
    unplaced: tuple[UnplacedResult, ...]
    containers_used: int
    metrics: Mapping[str, Decimal | int]
    strategy_name: str
    strategy_version: str
```

Results identify each expanded physical package instance by stable run-local index. The persistence layer creates one `RunItem` per instance and creates a `Placement` only for a successful instance. Every unplaced instance has a nonempty reason and no placement row.

## Strategy interface

Future interface:

```python
class PackingStrategy(Protocol):
    name: str
    version: str

    def pack(self, request: PackingInput) -> PackingResult: ...
```

Strategy registry resolves a validated strategy name/version. Initial candidates are First Fit Decreasing, Best Fit Decreasing, Bottom-Left, and layer-based placement. Each has deterministic ordering/tie-break rules; comparison runs receive the same immutable input snapshot.

## Geometry validation

Before persistence, a shared engine validator must check:

1. Coordinates are nonnegative.
2. Every oriented dimension is positive.
3. `x + length <= container.length`, `y + width <= container.width`, and `z + height <= container.height` with a documented decimal tolerance policy (prefer exact canonical decimal values).
4. No two cuboids in one physical container intersect with positive volume; face/edge contact is allowed.
5. Orientation is in the permitted set and matches the oriented dimensions.
6. Each input instance appears exactly once among placed and unplaced results.
7. Optional weight usage stays within the container limit when weight data is enabled.

Volume alone never establishes physical fit. Invalid strategy output is rejected before database persistence and the transaction is rolled back.

## Metrics

- Container volume: `length * width * height` for each actual run container.
- Occupied volume: sum of each successfully placed package's oriented volume (same as source volume under axis rotation).
- Unused volume: `container_volume - occupied_volume`.
- Utilization: `occupied_volume / container_volume * 100`, bounded to 0–100 after geometric validation.
- Placed/unplaced counts: count of physical instances, not package types.
- Containers used: count of run-container snapshots with at least one placement (unless the chosen strategy reports explicitly opened empty containers, which should not be persisted as used).

The engine calculates metrics from its validated placements. The advisor can read these metrics but cannot revise them.

## Persistence contract

Within one transaction, the run service persists the `PackingRun` input/config snapshot, each `RunContainer`, each physical `RunItem`, one `Placement` per successful item, explicit unplaced reasons for the remaining items, and summary/per-container metrics. Source definition references use `SET NULL` on source deletion; copied names/dimensions/quantities and run results remain intact. Any validation or insert failure rolls back the entire run.

## Deferred implementation

Phase 5 will add tests for boundary checks, pairwise collision detection, all permitted rotations, reproducibility, weight constraints, physical fit, unplaced reasons, and metric calculations before shipping a heuristic.
