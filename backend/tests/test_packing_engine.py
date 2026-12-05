from __future__ import annotations

import unittest
from dataclasses import replace
from decimal import Decimal as D

from app.packing.engine import pack
from app.packing.free_space import FreeSpace, prune_free_spaces, split_free_space, update_free_spaces
from app.packing.geometry import AABB, contains, overlaps, volume
from app.packing.models import (
    ContainerSpec,
    Dimensions3D,
    PackageSpec,
    PackingRequest,
    Placement,
    UnplacedPackage,
    UnplacedReason,
    Orientation,
)
from app.packing.orientation import allowed_orientations
from app.packing.strategies.base import Candidate
from app.packing.strategies.space_aware import choose as choose_space_aware
from app.packing.validation import InputValidationError, expand_instances, validate_result


def dims(length: str, width: str, height: str) -> Dimensions3D:
    return Dimensions3D(D(length), D(width), D(height))


def container(
    identifier: str,
    length: str,
    width: str,
    height: str,
    *,
    quantity: int | None = 1,
    max_weight: str | None = None,
) -> ContainerSpec:
    return ContainerSpec(
        source_id=identifier,
        name=identifier,
        dimensions_mm=dims(length, width, height),
        max_weight_kg=None if max_weight is None else D(max_weight),
        quantity_available=quantity,
    )


def package(
    identifier: str,
    length: str,
    width: str,
    height: str,
    *,
    quantity: int = 1,
    weight: str | None = None,
    priority: int | None = None,
    rotation: bool = True,
) -> PackageSpec:
    return PackageSpec(
        source_id=identifier,
        name=identifier,
        dimensions_mm=dims(length, width, height),
        quantity=quantity,
        weight_kg=None if weight is None else D(weight),
        priority=priority,
        rotation_allowed=rotation,
    )


def request(
    containers: tuple[ContainerSpec, ...],
    packages: tuple[PackageSpec, ...],
    strategy: str = "first_fit_decreasing",
) -> PackingRequest:
    physical_containers, physical_packages = expand_instances(containers, packages)
    return PackingRequest(
        containers=physical_containers,
        packages=physical_packages,
        strategy_id=strategy,
    )


class GeometryTests(unittest.TestCase):
    def test_box_volume_and_boundary_containment(self) -> None:
        box = AABB(D(0), D(0), D(0), D(10), D(8), D(6))
        self.assertEqual(volume(box), D(480))
        self.assertTrue(contains(box, AABB(D(10), D(8), D(6), D(0), D(0), D(0))))
        self.assertFalse(contains(box, AABB(D(10), D(8), D(6), D("0.001"), D(0), D(0))))

    def test_touching_faces_edges_and_corners_are_not_overlaps(self) -> None:
        origin = AABB(D(0), D(0), D(0), D(2), D(2), D(2))
        touching = (
            AABB(D(2), D(0), D(0), D(1), D(2), D(2)),
            AABB(D(2), D(2), D(0), D(1), D(1), D(2)),
            AABB(D(2), D(2), D(2), D(1), D(1), D(1)),
        )
        for other in touching:
            with self.subTest(other=other):
                self.assertFalse(overlaps(origin, other))
        self.assertTrue(overlaps(origin, AABB(D("1.999"), D(0), D(0), D(1), D(1), D(1))))


class OrientationTests(unittest.TestCase):
    def test_all_six_distinct_axis_permutations_are_available(self) -> None:
        found = allowed_orientations(dims("2", "3", "5"), rotation_allowed=True)
        self.assertEqual([item.identifier for item in found], ["XYZ", "XZY", "YXZ", "YZX", "ZXY", "ZYX"])
        self.assertEqual(len({item.dimensions for item in found}), 6)

    def test_equal_dimensions_remove_duplicate_orientations(self) -> None:
        found = allowed_orientations(dims("2", "2", "5"), rotation_allowed=True)
        self.assertEqual([item.identifier for item in found], ["XYZ", "XZY", "ZXY"])

    def test_rotation_disabled_keeps_original_orientation_only(self) -> None:
        found = allowed_orientations(dims("2", "3", "5"), rotation_allowed=False)
        self.assertEqual([(item.identifier, item.dimensions) for item in found], [("XYZ", dims("2", "3", "5"))])


class FreeSpaceTests(unittest.TestCase):
    @staticmethod
    def assert_space_invariants(test: unittest.TestCase, container_box: AABB, spaces, occupied) -> None:
        for space in spaces:
            box = space.bounds
            test.assertGreater(box.length, 0)
            test.assertGreater(box.width, 0)
            test.assertGreater(box.height, 0)
            test.assertTrue(contains(container_box, box), box)
            test.assertFalse(any(overlaps(box, item) for item in occupied), box)

    def test_initial_space_matches_container(self) -> None:
        spaces = FreeSpace.initial(dims("10", "8", "6"))
        self.assertEqual(len(spaces), 1)
        self.assertEqual(spaces[0].bounds, AABB(D(0), D(0), D(0), D(10), D(8), D(6)))

    def test_placement_splits_regions_and_removes_invalid_or_contained_spaces(self) -> None:
        space = FreeSpace(AABB(D(0), D(0), D(0), D(10), D(8), D(6)))
        item = AABB(D(0), D(0), D(0), D(4), D(3), D(2))
        children = split_free_space(space, item)
        self.assertTrue(children)
        self.assertTrue(all(child.bounds.length > 0 and child.bounds.width > 0 and child.bounds.height > 0 for child in children))
        first = children[0].bounds
        contained = FreeSpace(AABB(first.x, first.y, first.z, D(1), D(1), D(1)))
        pruned = prune_free_spaces((*children, children[0], contained))
        self.assertEqual(len(pruned), len(children))

    def test_partial_intersection_subtracts_only_the_intersecting_volume(self) -> None:
        container_box = AABB(D(0), D(0), D(0), D(10), D(10), D(10))
        free = FreeSpace(AABB(D(2), D(2), D(2), D(5), D(5), D(5)))
        occupied = AABB(D(0), D(0), D(0), D(4), D(4), D(4))
        children = split_free_space(free, occupied)
        self.assertTrue(children)
        self.assert_space_invariants(self, container_box, children, (occupied,))
        self.assertTrue(any(child.bounds.x == D(4) for child in children))

    def test_touching_free_space_boundary_preserves_the_region(self) -> None:
        free = FreeSpace(AABB(D(2), D(0), D(0), D(4), D(4), D(4)))
        touching = AABB(D(0), D(0), D(0), D(2), D(4), D(4))
        self.assertEqual(split_free_space(free, touching), (free,))

    def test_overlapping_maximal_regions_are_retained_but_duplicates_removed(self) -> None:
        container_box = AABB(D(0), D(0), D(0), D(10), D(8), D(6))
        occupied = AABB(D(0), D(0), D(0), D(4), D(3), D(2))
        regions = split_free_space(FreeSpace(container_box), occupied)
        self.assertGreaterEqual(len(regions), 3)
        self.assertTrue(any(overlaps(regions[i].bounds, regions[j].bounds)
                            for i in range(len(regions)) for j in range(i + 1, len(regions))))
        pruned = prune_free_spaces((*regions, regions[0]))
        self.assertEqual(pruned, prune_free_spaces(pruned))
        self.assertEqual(len(pruned), len(regions))
        self.assert_space_invariants(self, container_box, pruned, (occupied,))

    def test_zero_volume_regions_are_rejected_during_pruning(self) -> None:
        valid = FreeSpace(AABB(D(0), D(0), D(0), D(2), D(2), D(2)))
        zero = FreeSpace(AABB(D(2), D(0), D(0), D(0), D(2), D(2)))
        negative = FreeSpace(AABB(D(0), D(0), D(0), D(-1), D(1), D(1)))
        self.assertEqual(prune_free_spaces((valid, zero, negative)), (valid,))
        self.assertEqual(prune_free_spaces((zero,)), ())

    def test_repeated_placements_keep_all_free_regions_valid(self) -> None:
        container_box = AABB(D(0), D(0), D(0), D(10), D(10), D(10))
        occupied = (
            AABB(D(0), D(0), D(0), D(4), D(4), D(4)),
            AABB(D(4), D(0), D(0), D(3), D(3), D(3)),
            AABB(D(0), D(4), D(0), D(2), D(2), D(5)),
        )
        spaces = FreeSpace.initial(dims("10", "10", "10"))
        for placed in occupied:
            spaces = update_free_spaces(spaces, placed)
            self.assert_space_invariants(self, container_box, spaces, occupied[: occupied.index(placed) + 1])

    def test_pruning_preserves_a_region_needed_by_a_valid_future_package(self) -> None:
        container_box = AABB(D(0), D(0), D(0), D(10), D(10), D(10))
        first = AABB(D(0), D(0), D(0), D(6), D(6), D(6))
        spaces = update_free_spaces(FreeSpace.initial(dims("10", "10", "10")), first)
        package_box = AABB(D(6), D(0), D(0), D(4), D(4), D(4))
        self.assertTrue(any(contains(space.bounds, package_box) for space in spaces))
        self.assert_space_invariants(self, container_box, spaces, (first,))


class ExpansionAndValidationTests(unittest.TestCase):
    def test_quantities_expand_into_stable_unique_physical_instances(self) -> None:
        containers, packages = expand_instances(
            (container("c1", "10", "10", "10", quantity=2),),
            (package("p1", "1", "1", "1", quantity=3),),
        )
        self.assertEqual(len(containers), 2)
        self.assertEqual(len(packages), 3)
        self.assertEqual(len({item.instance_id for item in packages}), 3)
        again = expand_instances(
            (container("c1", "10", "10", "10", quantity=2),),
            (package("p1", "1", "1", "1", quantity=3),),
        )
        self.assertEqual([item.instance_id for item in packages], [item.instance_id for item in again[1]])

    def test_null_container_availability_means_one(self) -> None:
        containers, _ = expand_instances(
            (container("c1", "10", "10", "10", quantity=None),),
            (package("p1", "1", "1", "1"),),
        )
        self.assertEqual(len(containers), 1)

    def test_package_and_container_instance_limits_are_enforced(self) -> None:
        with self.assertRaises(InputValidationError):
            expand_instances((container("c1", "1", "1", "1"),), (package("p1", "1", "1", "1", quantity=1001),))
        with self.assertRaises(InputValidationError):
            expand_instances((container("c1", "1", "1", "1", quantity=51),), (package("p1", "1", "1", "1"),))

    def test_engine_rejects_invalid_nonfinite_or_nonmillimeter_input(self) -> None:
        with self.assertRaises(InputValidationError):
            invalid = ContainerSpec("c", "c", dims("NaN", "1", "1"), None, 1)
            pack(PackingRequest((invalid,), (), "first_fit_decreasing"))

    def test_engine_rejects_canonical_dimensions_beyond_persisted_scale(self) -> None:
        with self.assertRaisesRegex(InputValidationError, "three fractional"):
            expand_instances(
                (container("c", "1", "1", "1"),),
                (package("p", "0.0254", "1", "1"),),
            )


class StrategyTests(unittest.TestCase):
    STRATEGIES = ("first_fit_decreasing", "best_fit_decreasing", "largest_volume_first", "space_aware")

    def test_all_strategies_account_for_every_package_and_validate(self) -> None:
        containers = (container("c1", "10", "10", "10"), container("c2", "10", "10", "10"))
        packages = (
            package("p1", "6", "5", "5", quantity=2, priority=0),
            package("p2", "4", "5", "5", priority=1),
        )
        for strategy in self.STRATEGIES:
            with self.subTest(strategy=strategy):
                result = pack(request(containers, packages, strategy))
                self.assertTrue(result.validation.valid, result.validation.errors)
                self.assertEqual(len(result.placements) + len(result.unplaced), 3)
                for index, first in enumerate(result.placements):
                    first_box = AABB(first.x, first.y, first.z, first.oriented_dimensions.length,
                                     first.oriented_dimensions.width, first.oriented_dimensions.height)
                    for second in result.placements[index + 1:]:
                        if first.container_instance_id != second.container_instance_id:
                            continue
                        second_box = AABB(second.x, second.y, second.z, second.oriented_dimensions.length,
                                          second.oriented_dimensions.width, second.oriented_dimensions.height)
                        self.assertFalse(overlaps(first_box, second_box))
                self.assertEqual(validate_result(request(containers, packages, strategy), result).valid, True)

    def test_every_strategy_is_deterministic(self) -> None:
        inputs = request(
            (container("c1", "10", "10", "10"), container("c2", "8", "8", "8")),
            (package("p1", "4", "3", "2", quantity=2), package("p2", "3", "3", "3")),
        )
        for strategy in self.STRATEGIES:
            with self.subTest(strategy=strategy):
                prepared = PackingRequest(inputs.containers, inputs.packages, strategy)
                self.assertEqual(pack(prepared), pack(prepared))

    def test_largest_volume_first_prefers_largest_feasible_container(self) -> None:
        containers = (container("z-large", "20", "20", "20"), container("a-small", "5", "5", "5"))
        packages = (package("box", "4", "4", "4"),)
        ffd = pack(request(containers, packages, "first_fit_decreasing"))
        lvf = pack(request(containers, packages, "largest_volume_first"))
        self.assertNotEqual(ffd.placements[0].container_instance_id, lvf.placements[0].container_instance_id)
        self.assertTrue(lvf.placements[0].container_instance_id.startswith("z-large:"))

    def test_first_fit_decreasing_uses_first_feasible_container(self) -> None:
        result = pack(request(
            (container("a-first", "10", "10", "10"), container("z-second", "10", "10", "10")),
            (package("p", "2", "2", "2"),), "first_fit_decreasing"
        ))
        self.assertEqual(result.placements[0].container_instance_id, "a-first:0")

    def test_best_fit_decreasing_minimizes_local_residual_space(self) -> None:
        result = pack(request(
            (container("a-large", "10", "10", "10"), container("z-small", "8", "8", "8")),
            (package("p", "4", "4", "4"),), "best_fit_decreasing"
        ))
        self.assertEqual(result.placements[0].container_instance_id, "z-small:0")

    def test_space_aware_prefers_the_candidate_preserving_a_usable_future_region(self) -> None:
        inputs = request((container("c", "10", "10", "10"),),
                         (package("current", "2", "2", "2"), package("remaining", "7", "7", "7")))
        physical_container = inputs.containers[0]
        free = FreeSpace.initial(physical_container.dimensions_mm)[0]
        orientation = Orientation("XYZ", dims("2", "2", "2"))
        candidates = [
            Candidate(physical_container, free, orientation, D(0), D(0), D(0)),
            Candidate(physical_container, free, orientation, D(4), D(4), D(4)),
        ]
        chosen = choose_space_aware(
            candidates,
            (next(item for item in inputs.packages if item.source_id == "remaining"),),
            {physical_container.instance_id: (free,)},
        )
        self.assertEqual((chosen.x, chosen.y, chosen.z), (D(0), D(0), D(0)))

    def test_priority_precedes_volume_and_null_priority_is_last(self) -> None:
        for strategy in self.STRATEGIES:
            with self.subTest(strategy=strategy):
                result = pack(
                    request(
                        (container("c", "5", "5", "5"),),
                        (package("lower-priority", "5", "5", "5", priority=2), package("higher-priority", "5", "5", "5", priority=0), package("null-priority", "5", "5", "5")),
                        strategy,
                    )
                )
                self.assertEqual([item.item_instance_id for item in result.placements], ["higher-priority:0"])
                self.assertEqual({item.item_instance_id for item in result.unplaced}, {"lower-priority:0", "null-priority:0"})

    def test_validator_rejects_capacity_reason_for_item_that_fits_no_empty_container(self) -> None:
        inputs = request((container("c", "10", "10", "10"),),
                         (package("small", "2", "2", "2"), package("oversized", "11", "11", "11")))
        result = pack(inputs)
        falsely_capacity = replace(result.unplaced[0], reason=UnplacedReason.CAPACITY_EXHAUSTED)
        invalid = replace(result, unplaced=(falsely_capacity,))
        self.assertFalse(validate_result(inputs, invalid).valid)

    def test_capacity_exhaustion_requires_another_fitting_physical_container(self) -> None:
        for strategy in self.STRATEGIES:
            with self.subTest(strategy=strategy):
                result = pack(
                    request(
                        (container("only", "10", "10", "10"),),
                        (package("small", "2", "2", "2", priority=0),
                         package("oversized", "11", "11", "11", priority=1)),
                        strategy,
                    )
                )
                self.assertEqual([item.item_instance_id for item in result.placements], ["small:0"])
                self.assertEqual(result.unplaced[0].item_instance_id, "oversized:0")
                self.assertEqual(result.unplaced[0].reason, UnplacedReason.HEURISTIC_PLACEMENT_FAILED)

    def test_genuine_capacity_exhaustion_is_consistent_across_strategies(self) -> None:
        for strategy in self.STRATEGIES:
            with self.subTest(strategy=strategy):
                result = pack(
                    request(
                        (container("only", "10", "10", "10"),),
                        (package("full", "10", "10", "10", priority=0),
                         package("small", "2", "2", "2", priority=1)),
                        strategy,
                    )
                )
                self.assertEqual(len(result.placements), 1)
                self.assertEqual(len(result.unplaced), 1)
                self.assertEqual(result.unplaced[0].reason, UnplacedReason.CAPACITY_EXHAUSTED)

    def test_two_six_cubes_in_ten_cube_container_do_not_prove_capacity_exhaustion(self) -> None:
        result = pack(request(
            (container("only", "10", "10", "10"),),
            (package("cube", "6", "6", "6", quantity=2),),
        ))
        self.assertEqual(len(result.placements), 1)
        self.assertEqual(result.unplaced[0].reason, UnplacedReason.HEURISTIC_PLACEMENT_FAILED)

    def test_partially_occupied_compatible_container_is_not_capacity_exhausted(self) -> None:
        result = pack(request(
            (container("only", "10", "10", "10"),),
            (package("first", "6", "6", "6", priority=0),
             package("second", "6", "6", "6", priority=1)),
        ))
        self.assertEqual(result.unplaced[0].reason, UnplacedReason.HEURISTIC_PLACEMENT_FAILED)

    def test_unused_compatible_container_prevents_capacity_exhaustion(self) -> None:
        result = pack(request(
            (container("a", "10", "10", "10"), container("b", "10", "10", "10")),
            (package("full", "10", "10", "10", priority=0),
             package("small", "2", "2", "2", priority=1)),
        ))
        self.assertEqual(len(result.placements), 2)
        self.assertFalse(result.unplaced)

    def test_all_compatible_containers_full_ignores_incompatible_container(self) -> None:
        result = pack(request(
            (container("compatible", "10", "10", "10"),
             container("incompatible", "1", "1", "1")),
            (package("full", "10", "10", "10", priority=0),
             package("small", "2", "2", "2", priority=1)),
        ))
        self.assertEqual(result.unplaced[0].reason, UnplacedReason.CAPACITY_EXHAUSTED)

    def test_fragmented_free_space_failure_stays_heuristic(self) -> None:
        # The first item leaves free volume, but the current candidate anchors do not
        # establish either a placement or a proof that another arrangement is impossible.
        result = pack(request(
            (container("only", "10", "10", "10"),),
            (package("first", "6", "6", "6", priority=0),
             package("second", "6", "6", "6", priority=1)),
        ))
        self.assertLess(D(6) ** 3, D(10) ** 3)
        self.assertEqual(result.unplaced[0].reason, UnplacedReason.HEURISTIC_PLACEMENT_FAILED)

    def test_validator_rejects_false_capacity_claim_with_partially_occupied_container(self) -> None:
        inputs = request(
            (container("only", "10", "10", "10"),),
            (package("first", "6", "6", "6", priority=0),
             package("second", "6", "6", "6", priority=1)),
        )
        result = pack(inputs)
        false_claim = replace(result.unplaced[0], reason=UnplacedReason.CAPACITY_EXHAUSTED)
        report = validate_result(inputs, replace(result, unplaced=(false_claim,)))
        self.assertFalse(report.valid)
        self.assertTrue(any("full-volume proof" in error for error in report.errors))

    def test_validator_accepts_capacity_claim_when_compatible_container_is_full(self) -> None:
        inputs = request(
            (container("only", "10", "10", "10"),),
            (package("full", "10", "10", "10", priority=0),
             package("small", "2", "2", "2", priority=1)),
        )
        result = pack(inputs)
        self.assertEqual(result.unplaced[0].reason, UnplacedReason.CAPACITY_EXHAUSTED)
        self.assertTrue(validate_result(inputs, result).valid)

    def test_weight_limit_rejection_and_unknown_weight_reporting(self) -> None:
        result = pack(
            request(
                (container("c", "10", "10", "10", max_weight="10"),),
                (package("known", "2", "2", "2", weight="7"), package("too-heavy", "2", "2", "2", weight="5"), package("unknown", "2", "2", "2")),
            )
        )
        placed_ids = {item.item_instance_id for item in result.placements}
        self.assertIn("unknown:0", placed_ids)
        summary = result.containers[0]
        self.assertEqual(summary.weight_validation_status, "unknown")
        self.assertEqual(summary.known_weight_total_kg, D("7"))
        self.assertIsNone(summary.actual_weight_total_kg)
        self.assertIn("too-heavy:0", {item.item_instance_id for item in result.unplaced})
        self.assertEqual(summary.weight_validation_status, "unknown")

    def test_all_known_weights_within_limit_have_passed_actual_and_known_totals(self) -> None:
        result = pack(request(
            (container("c", "10", "10", "10", max_weight="10"),),
            (package("a", "2", "2", "2", weight="3"), package("b", "2", "2", "2", weight="4")),
        ))
        summary = result.containers[0]
        self.assertEqual(summary.weight_validation_status, "passed")
        self.assertEqual(summary.known_weight_total_kg, D("7"))
        self.assertEqual(summary.actual_weight_total_kg, D("7"))

    def test_cumulative_known_payload_rejects_only_the_excess_package(self) -> None:
        result = pack(request(
            (container("c", "10", "10", "10", max_weight="10"),),
            tuple(package(f"p{i}", "2", "2", "2", weight="4") for i in range(3)),
        ))
        self.assertEqual(len(result.placements), 2)
        self.assertEqual(result.containers[0].known_weight_total_kg, D("8"))
        self.assertEqual(result.containers[0].actual_weight_total_kg, D("8"))
        self.assertEqual(result.containers[0].weight_validation_status, "passed")
        self.assertEqual(result.unplaced[0].reason, UnplacedReason.WEIGHT_LIMIT_EXCEEDED)

    def test_all_unknown_weights_report_unknown_and_null_actual_total(self) -> None:
        result = pack(request(
            (container("c", "10", "10", "10", max_weight="10"),),
            (package("a", "2", "2", "2"), package("b", "2", "2", "2")),
        ))
        summary = result.containers[0]
        self.assertEqual(summary.known_weight_total_kg, D(0))
        self.assertIsNone(summary.actual_weight_total_kg)
        self.assertEqual(summary.weight_validation_status, "unknown")

    def test_missing_weights_do_not_prevent_placement_without_a_limit(self) -> None:
        result = pack(
            request((container("c", "2", "2", "2"),), (package("p", "2", "2", "2"),))
        )
        self.assertEqual(len(result.placements), 1)
        self.assertEqual(result.containers[0].weight_validation_status, "unknown")

    def test_engine_uses_truthful_unplaced_reasons(self) -> None:
        result = pack(
            request(
                (container("c", "5", "5", "5", max_weight="1"),),
                (package("heavy", "2", "2", "2", weight="2"), package("oversized", "6", "1", "1")),
            )
        )
        reasons = {item.item_instance_id: item.reason for item in result.unplaced}
        self.assertEqual(reasons["heavy:0"], "WEIGHT_LIMIT_EXCEEDED")
        self.assertEqual(reasons["oversized:0"], "HEURISTIC_PLACEMENT_FAILED")

    def test_validator_rejects_out_of_bounds_and_duplicate_or_missing_items(self) -> None:
        inputs = request((container("c", "5", "5", "5"),), (package("p", "2", "2", "2"),))
        result = pack(inputs)
        invalid = replace(result, placements=(replace(result.placements[0], x=D("4")),))
        report = validate_result(inputs, invalid)
        self.assertFalse(report.valid)
        self.assertTrue(any("bounds" in error for error in report.errors))
        missing = replace(result, placements=(), unplaced=())
        self.assertFalse(validate_result(inputs, missing).valid)

    def test_validator_rejects_overlapping_placements(self) -> None:
        inputs = request((container("c", "10", "10", "10"),),
                         (package("a", "2", "2", "2"), package("b", "2", "2", "2")))
        result = pack(inputs)
        overlapping = replace(result.placements[1], x=result.placements[0].x,
                               y=result.placements[0].y, z=result.placements[0].z)
        invalid = replace(result, placements=(result.placements[0], overlapping))
        report = validate_result(inputs, invalid)
        self.assertFalse(report.valid)
        self.assertTrue(any("overlap" in error for error in report.errors))

    def test_validator_rejects_orientation_identifier_mismatch(self) -> None:
        inputs = request((container("c", "10", "10", "10"),), (package("p", "2", "3", "4"),))
        result = pack(inputs)
        invalid = replace(result, placements=(replace(result.placements[0], orientation_id="XZY"),))
        self.assertFalse(validate_result(inputs, invalid).valid)

    def test_validator_rejects_rotation_for_package_that_forbids_it(self) -> None:
        inputs = request((container("c", "10", "10", "10"),),
                         (package("p", "2", "3", "4", rotation=False),))
        result = pack(inputs)
        placement = replace(result.placements[0], orientation_id="XZY", oriented_dimensions=dims("3", "2", "4"))
        self.assertFalse(validate_result(inputs, replace(result, placements=(placement,))).valid)

    def test_validator_rejects_inconsistent_known_and_actual_weight_summaries(self) -> None:
        inputs = request((container("c", "10", "10", "10", max_weight="10"),),
                         (package("p", "2", "2", "2", weight="2"),))
        result = pack(inputs)
        wrong_known = replace(result.containers[0], known_weight_total_kg=D(99))
        self.assertFalse(validate_result(inputs, replace(result, containers=(wrong_known,))).valid)
        wrong_actual = replace(result.containers[0], actual_weight_total_kg=D(99))
        self.assertFalse(validate_result(inputs, replace(result, containers=(wrong_actual,))).valid)

    def test_validator_rejects_passed_status_when_any_placed_weight_is_unknown(self) -> None:
        inputs = request((container("c", "10", "10", "10", max_weight="10"),), (package("p", "2", "2", "2"),))
        result = pack(inputs)
        invalid_summary = replace(result.containers[0], weight_validation_status="passed")
        self.assertFalse(validate_result(inputs, replace(result, containers=(invalid_summary,))).valid)

    def test_validator_rejects_duplicate_placed_and_unplaced_accounting(self) -> None:
        inputs = request((container("c", "10", "10", "10"),), (package("p", "2", "2", "2"),))
        result = pack(inputs)
        duplicate = UnplacedPackage("p:0", 0, UnplacedReason.HEURISTIC_PLACEMENT_FAILED)
        invalid = replace(result, unplaced=(duplicate,))
        report = validate_result(inputs, invalid)
        self.assertFalse(report.valid)
        self.assertTrue(any("exactly once" in error for error in report.errors))

    def test_validator_rejects_unknown_container_reference(self) -> None:
        inputs = request((container("c", "10", "10", "10"),), (package("p", "2", "2", "2"),))
        result = pack(inputs)
        invalid = replace(result, placements=(replace(result.placements[0], container_instance_id="unknown:0"),))
        self.assertFalse(validate_result(inputs, invalid).valid)

    def test_validator_rejects_known_overweight_candidate_even_with_failed_summary(self) -> None:
        inputs = request((container("c", "10", "10", "10", max_weight="5"),),
                         (package("a", "2", "2", "2", weight="3"), package("b", "2", "2", "2", weight="3")))
        result = pack(inputs)
        missing = next(item for item in inputs.packages if item.instance_id == result.unplaced[0].item_instance_id)
        added = Placement(missing.instance_id, missing.item_index, inputs.containers[0].instance_id,
                          inputs.containers[0].container_index, D(2), D(0), D(0),
                          missing.dimensions_mm, "XYZ")
        summary = replace(result.containers[0], placed_count=2, known_weight_total_kg=D(6),
                          actual_weight_total_kg=D(6), weight_validation_status="failed")
        invalid = replace(result, placements=(*result.placements, added), unplaced=(), containers=(summary,))
        report = validate_result(inputs, invalid)
        self.assertFalse(report.valid)
        self.assertTrue(any("exceeds limit" in error for error in report.errors))


if __name__ == "__main__":
    unittest.main()
