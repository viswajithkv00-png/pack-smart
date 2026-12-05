from __future__ import annotations

import unittest
from decimal import Decimal
from uuid import uuid4

from sqlalchemy import insert, inspect, select
from sqlalchemy.exc import DataError, IntegrityError
from sqlalchemy.orm import Session

from app.database.session import engine
from app.models import (
    ContainerDefinition,
    PackingPlacement,
    PackingRun,
    PackageDefinition,
    Project,
    RunContainer,
    RunItem,
    User,
)
from app.models import PackingMetrics


class DatabaseIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        with engine.connect() as connection:
            connection.exec_driver_sql("SELECT 1")

    def test_migration_created_phase_two_tables(self) -> None:
        expected = {
            "users",
            "projects",
            "container_definitions",
            "package_definitions",
            "packing_runs",
            "run_containers",
            "run_items",
            "placements",
            "packing_metrics",
            "container_metrics",
            "advisor_reports",
            "alembic_version",
        }
        self.assertTrue(expected.issubset(set(inspect(engine).get_table_names())))

    def test_source_deletion_preserves_run_snapshots_and_placements(self) -> None:
        with Session(engine) as session:
            transaction = session.begin()
            try:
                user = User(name="Snapshot Test", email=f"snapshot-{uuid4()}@example.test", password_hash="not-a-real-password-hash")
                project = Project(user=user, project_name="Snapshot project")
                container = ContainerDefinition(
                    project=project,
                    container_name="Source container",
                    length=Decimal("100.000"),
                    width=Decimal("80.000"),
                    height=Decimal("60.000"),
                    unit="cm",
                )
                package = PackageDefinition(
                    project=project,
                    package_name="Source package",
                    length=Decimal("10.000"),
                    width=Decimal("8.000"),
                    height=Decimal("6.000"),
                    unit="cm",
                    quantity=2,
                    rotation_allowed=True,
                )
                run = PackingRun(
                    owner=user,
                    project=project,
                    source_container_definition=container,
                    project_name_snapshot=project.project_name,
                    algorithm_name="first_fit_decreasing",
                    algorithm_version="0.1.0",
                    algorithm_configuration={"ordering": "largest_first"},
                    input_snapshot={"container": {"length": "100.000"}, "package_quantity": 2},
                    status="completed",
                )
                run_container = RunContainer(
                    run=run,
                    source_container_definition=container,
                    container_index=0,
                    container_name_snapshot=container.container_name,
                    length=container.length,
                    width=container.width,
                    height=container.height,
                    unit=container.unit,
                )
                placed_item = RunItem(
                    run=run,
                    source_package_definition=package,
                    item_index=0,
                    package_name_snapshot=package.package_name,
                    length=package.length,
                    width=package.width,
                    height=package.height,
                    unit=package.unit,
                    source_quantity_snapshot=package.quantity,
                    rotation_allowed=True,
                )
                unplaced_item = RunItem(
                    run=run,
                    source_package_definition=package,
                    item_index=1,
                    package_name_snapshot=package.package_name,
                    length=package.length,
                    width=package.width,
                    height=package.height,
                    unit=package.unit,
                    source_quantity_snapshot=package.quantity,
                    rotation_allowed=True,
                    unplaced_reason="No valid position found",
                )
                placement = PackingPlacement(
                    run_item=placed_item,
                    run_container=run_container,
                    position_x=Decimal("0.000"),
                    position_y=Decimal("0.000"),
                    position_z=Decimal("0.000"),
                    placed_length=Decimal("10.000"),
                    placed_width=Decimal("8.000"),
                    placed_height=Decimal("6.000"),
                    rotation_type="XYZ",
                )
                session.add_all([user, project, container, package, run, run_container, placed_item, unplaced_item, placement])
                session.flush()
                run_id = run.id
                placed_item_id = placed_item.id
                unplaced_item_id = unplaced_item.id
                session.delete(project)
                session.flush()
                session.expire_all()

                preserved_run = session.get(PackingRun, run_id)
                self.assertIsNotNone(preserved_run)
                assert preserved_run is not None
                self.assertIsNone(preserved_run.project_id)
                self.assertEqual(preserved_run.project_name_snapshot, "Snapshot project")
                self.assertEqual(preserved_run.input_snapshot["package_quantity"], 2)
                self.assertIsNone(preserved_run.source_container_definition_id)

                saved_placed_item = session.get(RunItem, placed_item_id)
                saved_unplaced_item = session.get(RunItem, unplaced_item_id)
                self.assertIsNotNone(saved_placed_item)
                self.assertIsNotNone(saved_unplaced_item)
                assert saved_placed_item is not None and saved_unplaced_item is not None
                self.assertIsNone(saved_placed_item.source_package_definition_id)
                self.assertIsNone(saved_unplaced_item.source_package_definition_id)
                self.assertEqual(saved_unplaced_item.unplaced_reason, "No valid position found")
                self.assertIsNotNone(session.scalar(select(PackingPlacement).where(PackingPlacement.run_item_id == placed_item_id)))
                self.assertIsNone(session.scalar(select(PackingPlacement).where(PackingPlacement.run_item_id == unplaced_item_id)))
            finally:
                transaction.rollback()

    def test_placement_accepts_item_and_container_from_same_run(self) -> None:
        with Session(engine) as session:
            transaction = session.begin()
            try:
                user = User(name="Same Run Test", email=f"same-run-{uuid4()}@example.test", password_hash="not-a-real-password-hash")
                run = PackingRun(
                    owner=user,
                    project_name_snapshot="Same run project",
                    algorithm_name="first_fit_decreasing",
                    algorithm_version="0.1.0",
                    input_snapshot={"packages": 1},
                )
                container = RunContainer(
                    run=run,
                    container_index=0,
                    container_name_snapshot="Same run container",
                    length=Decimal("20.000"),
                    width=Decimal("20.000"),
                    height=Decimal("20.000"),
                    unit="cm",
                )
                item = RunItem(
                    run=run,
                    item_index=0,
                    package_name_snapshot="Same run item",
                    source_quantity_snapshot=1,
                    length=Decimal("5.000"),
                    width=Decimal("5.000"),
                    height=Decimal("5.000"),
                    unit="cm",
                    rotation_allowed=True,
                )
                session.add_all([user, run, container, item])
                session.flush()
                placement = PackingPlacement(
                    run_item=item,
                    run_container=container,
                    position_x=Decimal("0.000"),
                    position_y=Decimal("0.000"),
                    position_z=Decimal("0.000"),
                    placed_length=Decimal("5.000"),
                    placed_width=Decimal("5.000"),
                    placed_height=Decimal("5.000"),
                    rotation_type="XYZ",
                )
                session.add(placement)
                session.flush()
                self.assertEqual(placement.run_id, run.id)
                self.assertEqual(placement.run_item_id, item.id)
                self.assertEqual(placement.run_container_id, container.id)
            finally:
                transaction.rollback()

    def test_placement_rejects_container_from_another_run(self) -> None:
        with Session(engine) as session:
            transaction = session.begin()
            try:
                user = User(name="Cross Run Test", email=f"cross-run-{uuid4()}@example.test", password_hash="not-a-real-password-hash")
                first_run = PackingRun(
                    owner=user,
                    project_name_snapshot="First run",
                    algorithm_name="first_fit_decreasing",
                    algorithm_version="0.1.0",
                    input_snapshot={"packages": 1},
                )
                second_run = PackingRun(
                    owner=user,
                    project_name_snapshot="Second run",
                    algorithm_name="first_fit_decreasing",
                    algorithm_version="0.1.0",
                    input_snapshot={"packages": 1},
                )
                first_container = RunContainer(
                    run=first_run,
                    container_index=0,
                    container_name_snapshot="First run container",
                    length=Decimal("20.000"),
                    width=Decimal("20.000"),
                    height=Decimal("20.000"),
                    unit="cm",
                )
                second_container = RunContainer(
                    run=second_run,
                    container_index=0,
                    container_name_snapshot="Second run container",
                    length=Decimal("20.000"),
                    width=Decimal("20.000"),
                    height=Decimal("20.000"),
                    unit="cm",
                )
                item = RunItem(
                    run=first_run,
                    item_index=0,
                    package_name_snapshot="First run item",
                    source_quantity_snapshot=1,
                    length=Decimal("5.000"),
                    width=Decimal("5.000"),
                    height=Decimal("5.000"),
                    unit="cm",
                    rotation_allowed=True,
                )
                session.add_all([user, first_run, second_run, first_container, second_container, item])
                session.flush()

                statement = insert(PackingPlacement).values(
                    id=uuid4(),
                    run_id=first_run.id,
                    run_item_id=item.id,
                    run_container_id=second_container.id,
                    position_x=Decimal("0.000"),
                    position_y=Decimal("0.000"),
                    position_z=Decimal("0.000"),
                    placed_length=Decimal("5.000"),
                    placed_width=Decimal("5.000"),
                    placed_height=Decimal("5.000"),
                    rotation_type="XYZ",
                )
                with self.assertRaises(IntegrityError):
                    session.execute(statement)
            finally:
                transaction.rollback()

    def test_database_rejects_non_positive_dimensions(self) -> None:
        with Session(engine) as session:
            transaction = session.begin()
            try:
                user = User(name="Constraint Test", email=f"constraint-{uuid4()}@example.test", password_hash="not-a-real-password-hash")
                project = Project(user=user, project_name="Constraint project")
                invalid_container = ContainerDefinition(
                    project=project,
                    container_name="Invalid dimensions",
                    length=Decimal("0.000"),
                    width=Decimal("10.000"),
                    height=Decimal("10.000"),
                    unit="cm",
                )
                session.add(invalid_container)
                with self.assertRaises(IntegrityError):
                    session.flush()
            finally:
                transaction.rollback()

    def test_database_rejects_nonfinite_source_dimensions_and_weights(self) -> None:
        with Session(engine) as session:
            transaction = session.begin()
            try:
                user = User(
                    name="Finite Constraint Test",
                    email=f"finite-{uuid4()}@example.test",
                    password_hash="not-a-real-password-hash",
                )
                project = Project(user=user, project_name="Finite constraint project")
                session.add_all([user, project])
                session.flush()

                for invalid in (Decimal("NaN"), Decimal("Infinity"), Decimal("-Infinity")):
                    with self.subTest(container_length=invalid):
                        with self.assertRaises((DataError, IntegrityError)):
                            with session.begin_nested():
                                session.add(
                                    ContainerDefinition(
                                        project_id=project.id,
                                        container_name="Invalid finite dimension",
                                        length=invalid,
                                        width=Decimal("10"),
                                        height=Decimal("10"),
                                        unit="mm",
                                    )
                                )
                                session.flush()
                    with self.subTest(package_length=invalid):
                        with self.assertRaises((DataError, IntegrityError)):
                            with session.begin_nested():
                                session.add(
                                    PackageDefinition(
                                        project_id=project.id,
                                        package_name="Invalid finite dimension",
                                        length=invalid,
                                        width=Decimal("10"),
                                        height=Decimal("10"),
                                        unit="mm",
                                        quantity=1,
                                    )
                                )
                                session.flush()

                for invalid_weight in (Decimal("NaN"), Decimal("Infinity"), Decimal("-Infinity")):
                    with self.subTest(container_weight=invalid_weight):
                        with self.assertRaises((DataError, IntegrityError)):
                            with session.begin_nested():
                                session.add(
                                    ContainerDefinition(
                                        project_id=project.id,
                                        container_name="Invalid finite weight",
                                        length=Decimal("10"),
                                        width=Decimal("10"),
                                        height=Decimal("10"),
                                        unit="mm",
                                        max_weight=invalid_weight,
                                    )
                                )
                                session.flush()
                    with self.subTest(package_weight=invalid_weight):
                        with self.assertRaises((DataError, IntegrityError)):
                            with session.begin_nested():
                                session.add(
                                    PackageDefinition(
                                        project_id=project.id,
                                        package_name="Invalid finite weight",
                                        length=Decimal("10"),
                                        width=Decimal("10"),
                                        height=Decimal("10"),
                                        unit="mm",
                                        quantity=1,
                                        weight=invalid_weight,
                                    )
                                )
                                session.flush()
            finally:
                transaction.rollback()

    def test_database_rejects_inconsistent_volume_metrics(self) -> None:
        with Session(engine) as session:
            transaction = session.begin()
            try:
                user = User(name="Metrics Test", email=f"metrics-{uuid4()}@example.test", password_hash="not-a-real-password-hash")
                run = PackingRun(
                    owner=user,
                    project_name_snapshot="Metrics project snapshot",
                    algorithm_name="first_fit_decreasing",
                    algorithm_version="0.1.0",
                    input_snapshot={"packages": []},
                    status="completed",
                )
                metrics = PackingMetrics(
                    run=run,
                    container_volume=Decimal("100.000"),
                    occupied_volume=Decimal("60.000"),
                    unused_volume=Decimal("20.000"),
                    utilization_percentage=Decimal("60.00"),
                    packages_placed=1,
                    packages_unplaced=0,
                )
                session.add_all([user, run, metrics])
                with self.assertRaises(IntegrityError):
                    session.flush()
            finally:
                transaction.rollback()

    def test_database_rejects_packing_run_input_snapshot_changes(self) -> None:
        with Session(engine) as session:
            transaction = session.begin()
            try:
                user = User(name="Immutable Test", email=f"immutable-{uuid4()}@example.test", password_hash="not-a-real-password-hash")
                run = PackingRun(
                    owner=user,
                    project_name_snapshot="Immutable snapshot project",
                    algorithm_name="first_fit_decreasing",
                    algorithm_version="0.1.0",
                    algorithm_configuration={"ordering": "largest_first"},
                    input_snapshot={"container_length": "100.000"},
                )
                session.add_all([user, run])
                session.flush()
                run.input_snapshot = {"container_length": "1.000"}
                with self.assertRaises(IntegrityError):
                    session.flush()
            finally:
                transaction.rollback()

    def test_database_rejects_run_container_snapshot_changes(self) -> None:
        with Session(engine) as session:
            transaction = session.begin()
            try:
                user = User(name="Container Snapshot Test", email=f"container-snapshot-{uuid4()}@example.test", password_hash="not-a-real-password-hash")
                run = PackingRun(
                    owner=user,
                    project_name_snapshot="Container snapshot project",
                    algorithm_name="first_fit_decreasing",
                    algorithm_version="0.1.0",
                    input_snapshot={"container_length": "100.000"},
                )
                container = RunContainer(
                    run=run,
                    container_index=0,
                    container_name_snapshot="Original container snapshot",
                    length=Decimal("20.000"),
                    width=Decimal("20.000"),
                    height=Decimal("20.000"),
                    unit="cm",
                )
                session.add_all([user, run, container])
                session.flush()
                container.length = Decimal("10.000")
                with self.assertRaises(IntegrityError):
                    session.flush()
            finally:
                transaction.rollback()

    def test_database_rejects_run_item_snapshot_changes(self) -> None:
        with Session(engine) as session:
            transaction = session.begin()
            try:
                user = User(name="Item Snapshot Test", email=f"item-snapshot-{uuid4()}@example.test", password_hash="not-a-real-password-hash")
                run = PackingRun(
                    owner=user,
                    project_name_snapshot="Item snapshot project",
                    algorithm_name="first_fit_decreasing",
                    algorithm_version="0.1.0",
                    input_snapshot={"packages": 1},
                )
                item = RunItem(
                    run=run,
                    item_index=0,
                    package_name_snapshot="Original item snapshot",
                    source_quantity_snapshot=1,
                    length=Decimal("5.000"),
                    width=Decimal("5.000"),
                    height=Decimal("5.000"),
                    unit="cm",
                    rotation_allowed=True,
                )
                session.add_all([user, run, item])
                session.flush()
                item.length = Decimal("2.000")
                with self.assertRaises(IntegrityError):
                    session.flush()
            finally:
                transaction.rollback()

    def test_database_rejects_placement_for_unplaced_item(self) -> None:
        with Session(engine) as session:
            transaction = session.begin()
            try:
                user = User(name="Unplaced Test", email=f"unplaced-{uuid4()}@example.test", password_hash="not-a-real-password-hash")
                run = PackingRun(
                    owner=user,
                    project_name_snapshot="Unplaced snapshot project",
                    algorithm_name="first_fit_decreasing",
                    algorithm_version="0.1.0",
                    input_snapshot={"packages": 1},
                    status="running",
                )
                container = RunContainer(
                    run=run,
                    container_index=0,
                    container_name_snapshot="Run container",
                    length=Decimal("20.000"),
                    width=Decimal("20.000"),
                    height=Decimal("20.000"),
                    unit="cm",
                )
                item = RunItem(
                    run=run,
                    item_index=0,
                    package_name_snapshot="Unplaced item",
                    source_quantity_snapshot=1,
                    length=Decimal("5.000"),
                    width=Decimal("5.000"),
                    height=Decimal("5.000"),
                    unit="cm",
                    rotation_allowed=True,
                    unplaced_reason="No valid position found",
                )
                session.add_all([user, run, container, item])
                session.flush()
                placement = PackingPlacement(
                    run_item=item,
                    run_container=container,
                    position_x=Decimal("0.000"),
                    position_y=Decimal("0.000"),
                    position_z=Decimal("0.000"),
                    placed_length=Decimal("5.000"),
                    placed_width=Decimal("5.000"),
                    placed_height=Decimal("5.000"),
                    rotation_type="XYZ",
                )
                session.add(placement)
                with self.assertRaises(IntegrityError):
                    session.flush()
            finally:
                transaction.rollback()

    def test_database_rejects_unplaced_reason_for_placed_item(self) -> None:
        with Session(engine) as session:
            transaction = session.begin()
            try:
                user = User(name="Placed Test", email=f"placed-{uuid4()}@example.test", password_hash="not-a-real-password-hash")
                run = PackingRun(
                    owner=user,
                    project_name_snapshot="Placed snapshot project",
                    algorithm_name="first_fit_decreasing",
                    algorithm_version="0.1.0",
                    input_snapshot={"packages": 1},
                    status="running",
                )
                container = RunContainer(
                    run=run,
                    container_index=0,
                    container_name_snapshot="Run container",
                    length=Decimal("20.000"),
                    width=Decimal("20.000"),
                    height=Decimal("20.000"),
                    unit="cm",
                )
                item = RunItem(
                    run=run,
                    item_index=0,
                    package_name_snapshot="Placed item",
                    source_quantity_snapshot=1,
                    length=Decimal("5.000"),
                    width=Decimal("5.000"),
                    height=Decimal("5.000"),
                    unit="cm",
                    rotation_allowed=True,
                )
                placement = PackingPlacement(
                    run_item=item,
                    run_container=container,
                    position_x=Decimal("0.000"),
                    position_y=Decimal("0.000"),
                    position_z=Decimal("0.000"),
                    placed_length=Decimal("5.000"),
                    placed_width=Decimal("5.000"),
                    placed_height=Decimal("5.000"),
                    rotation_type="XYZ",
                )
                session.add_all([user, run, container, item, placement])
                session.flush()
                item.unplaced_reason = "No valid position found"
                with self.assertRaises(IntegrityError):
                    session.flush()
            finally:
                transaction.rollback()


if __name__ == "__main__":
    unittest.main()
