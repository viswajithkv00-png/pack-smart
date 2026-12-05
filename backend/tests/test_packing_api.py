from __future__ import annotations

import unittest
from uuid import uuid4
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.session import engine, get_db_session
from app.main import app
from app.models import PackingRun, PackingPlacement, RunContainer, RunItem

VALID_PASSWORD = "correct-horse-battery-staple"


class PackingApiTests(unittest.TestCase):
    def setUp(self) -> None:
        self.connection = engine.connect()
        self.outer_transaction = self.connection.begin()
        self.session = Session(
            bind=self.connection,
            join_transaction_mode="create_savepoint",
            autoflush=False,
            expire_on_commit=False,
        )

        def override_db_session():
            with self.session.begin():
                yield self.session

        app.dependency_overrides[get_db_session] = override_db_session
        self.client = TestClient(app)
        email = f"phase5-{uuid4()}@example.com"
        registered = self.client.post(
            "/api/v1/auth/register",
            json={"name": "Phase Five", "email": email, "password": VALID_PASSWORD},
        )
        self.assertEqual(registered.status_code, 201, registered.text)
        login = self.client.post("/api/v1/auth/login", json={"email": email, "password": VALID_PASSWORD})
        self.assertEqual(login.status_code, 200, login.text)
        self.token = login.json()["access_token"]
        headers = {"Authorization": f"Bearer {self.token}"}
        project = self.client.post("/api/v1/projects", headers=headers, json={"project_name": "Phase Five Project"})
        self.assertEqual(project.status_code, 201, project.text)
        self.project_id = project.json()["id"]
        self.headers = headers

    def tearDown(self) -> None:
        self.client.close()
        app.dependency_overrides.clear()
        self.session.close()
        self.outer_transaction.rollback()
        self.connection.close()

    def create_container(self, *, name="Carton", length=10, quantity=1, limit=None, unit="cm"):
        payload = {"container_name": name, "length": length, "width": 10, "height": 10, "unit": unit}
        if quantity is not ...:
            payload["quantity_available"] = quantity
        if limit is not None:
            payload["max_weight"] = limit
        response = self.client.post(f"/api/v1/projects/{self.project_id}/containers", headers=self.headers, json=payload)
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()

    def create_package(self, *, name="Box", quantity=1, weight=1, length=2, width=2, height=2, unit="cm"):
        response = self.client.post(
            f"/api/v1/projects/{self.project_id}/packages",
            headers=self.headers,
            json={"package_name": name, "length": length, "width": width, "height": height, "unit": unit, "quantity": quantity, "weight": weight},
        )
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()

    def run_payload(self, container_ids, package_ids, strategy="first_fit_decreasing"):
        return {"container_definition_ids": container_ids, "package_definition_ids": package_ids, "strategy": strategy}

    def post_run(self, payload):
        return self.client.post(
            f"/api/v1/projects/{self.project_id}/packing-runs", headers=self.headers, json=payload
        )

    def test_multi_container_run_persists_each_instance_and_placement(self) -> None:
        container = self.create_container(quantity=2)
        package = self.create_package(quantity=2, length=6, width=6, height=6)
        response = self.post_run(self.run_payload([container["id"]], [package["id"]]))
        self.assertEqual(response.status_code, 201, response.text)
        result = response.json()
        self.assertEqual(result["total_package_instances"], 2)
        self.assertEqual(len(result["placements"]), 2)
        self.assertEqual(result["containers_used"], 2)
        run = self.session.get(PackingRun, result["id"])
        self.assertEqual(run.status, "completed")
        self.assertEqual(len(run.run_items), 2)
        self.assertEqual(len(run.run_containers), 2)
        self.assertEqual(len(self.session.scalars(select(PackingPlacement).where(PackingPlacement.run_id == run.id)).all()), 2)

    def test_unplaced_reasons_and_unknown_weight_are_persisted(self) -> None:
        container = self.create_container(name="Capped", limit=1)
        package = self.create_package(weight=2)
        response = self.post_run(self.run_payload([container["id"]], [package["id"]]))
        self.assertEqual(response.status_code, 201, response.text)
        self.assertEqual(response.json()["unplaced_packages"][0]["reason"], "WEIGHT_LIMIT_EXCEEDED")
        run = self.session.get(PackingRun, response.json()["id"])
        self.assertEqual(run.run_items[0].unplaced_reason, "WEIGHT_LIMIT_EXCEEDED")
        self.assertEqual(run.run_items[0].weight, 2)
        self.assertEqual(run.run_containers[0].unit, "cm")
        self.assertEqual(run.input_snapshot["weight_unit"], "kg")

    def test_unknown_weight_can_be_placed_but_weight_status_is_unknown(self) -> None:
        container = self.create_container(name="Capped", limit=1)
        package = self.create_package(weight=None)
        response = self.post_run(self.run_payload([container["id"]], [package["id"]]))
        self.assertEqual(response.status_code, 201, response.text)
        self.assertEqual(len(response.json()["placements"]), 1)
        self.assertEqual(response.json()["containers"][0]["weight_validation_status"], "unknown")
        self.assertIsNone(response.json()["containers"][0]["actual_weight_total_kg"])

    def test_mixed_source_units_are_normalized_and_original_values_are_snapshotted(self) -> None:
        container = self.create_container(length=10, unit="cm")
        package = self.create_package(length=20, width=20, height=20, unit="mm")
        response = self.post_run(self.run_payload([container["id"]], [package["id"]]))
        self.assertEqual(response.status_code, 201, response.text)
        self.assertEqual(response.json()["placements"][0]["oriented_dimensions_mm"], {
            "length": "20.000", "width": "20.000", "height": "20.000"
        })
        run = self.session.get(PackingRun, response.json()["id"])
        self.assertEqual(run.run_items[0].length, 20)
        self.assertEqual(run.run_items[0].unit, "mm")
        source_snapshot = run.input_snapshot["packages"][0]
        self.assertEqual(source_snapshot["source_unit"], "mm")
        self.assertEqual(source_snapshot["canonical_dimensions_mm"]["length"], "20.000")

    def test_api_rejects_physical_instance_limits_before_creating_a_run(self) -> None:
        container = self.create_container()
        package = self.create_package(quantity=1001)
        response = self.post_run(self.run_payload([container["id"]], [package["id"]]))
        self.assertEqual(response.status_code, 422, response.text)
        self.assertEqual(self.session.scalars(select(PackingRun)).all(), [])

    def test_api_rejects_mm_conversion_precision_that_schema_cannot_store_without_rounding(self) -> None:
        container = self.create_container(unit="mm")
        package = self.create_package(length="0.001", width=1, height=1, unit="in")
        response = self.post_run(self.run_payload([container["id"]], [package["id"]]))
        self.assertEqual(response.status_code, 422, response.text)
        self.assertIn("fractional", response.json()["detail"])

    def test_non_owned_project_and_foreign_definition_are_rejected(self) -> None:
        container = self.create_container()
        package = self.create_package()
        outsider_email = f"other-{uuid4()}@example.com"
        outsider = self.client.post("/api/v1/auth/register", json={"name": "Other", "email": outsider_email, "password": VALID_PASSWORD})
        self.assertEqual(outsider.status_code, 201, outsider.text)
        outsider_token = self.client.post("/api/v1/auth/login", json={"email": outsider_email, "password": VALID_PASSWORD}).json()["access_token"]
        response = self.client.post(
            f"/api/v1/projects/{self.project_id}/packing-runs",
            headers={"Authorization": f"Bearer {outsider_token}"},
            json=self.run_payload([container["id"]], [package["id"]]),
        )
        self.assertEqual(response.status_code, 404)

    def test_definitions_from_another_owned_project_are_rejected(self) -> None:
        package = self.create_package()
        second_project = self.client.post(
            "/api/v1/projects", headers=self.headers, json={"project_name": "Separate project"}
        )
        self.assertEqual(second_project.status_code, 201, second_project.text)
        foreign_container = self.client.post(
            f"/api/v1/projects/{second_project.json()['id']}/containers", headers=self.headers,
            json={"container_name": "Foreign", "length": 10, "width": 10, "height": 10, "unit": "cm"},
        )
        self.assertEqual(foreign_container.status_code, 201, foreign_container.text)
        response = self.post_run(self.run_payload([foreign_container.json()["id"]], [package["id"]]))
        self.assertEqual(response.status_code, 422, response.text)

    def test_historical_run_snapshots_survive_source_definition_deletion(self) -> None:
        container = self.create_container(name="Original Carton")
        package = self.create_package(name="Original Package")
        response = self.post_run(self.run_payload([container["id"]], [package["id"]]))
        self.assertEqual(response.status_code, 201, response.text)
        run_id = response.json()["id"]
        self.assertEqual(self.client.delete(f"/api/v1/projects/{self.project_id}/containers/{container['id']}", headers=self.headers).status_code, 204)
        self.assertEqual(self.client.delete(f"/api/v1/projects/{self.project_id}/packages/{package['id']}", headers=self.headers).status_code, 204)
        run = self.session.get(PackingRun, run_id)
        self.assertEqual(run.run_containers[0].container_name_snapshot, "Original Carton")
        self.assertIsNone(run.run_containers[0].source_container_definition_id)
        self.assertEqual(run.run_items[0].package_name_snapshot, "Original Package")
        self.assertIsNone(run.run_items[0].source_package_definition_id)
        self.assertIsNotNone(run.project_id)

    def test_engine_failure_rolls_back_the_entire_run(self) -> None:
        container = self.create_container()
        package = self.create_package()
        with patch("app.services.packing_service.pack", side_effect=RuntimeError("forced test failure")):
            with self.assertRaises(RuntimeError):
                self.post_run(self.run_payload([container["id"]], [package["id"]]))
        self.session.expire_all()
        self.assertEqual(self.session.scalars(select(PackingRun)).all(), [])
        self.assertEqual(self.session.scalars(select(RunItem)).all(), [])
        self.assertEqual(self.session.scalars(select(RunContainer)).all(), [])

    def test_persistence_failure_rolls_back_run_and_all_snapshots(self) -> None:
        container = self.create_container()
        package = self.create_package()
        original_flush = self.session.flush
        flush_count = 0

        def fail_after_snapshots(*args, **kwargs):
            nonlocal flush_count
            flush_count += 1
            if flush_count == 3:
                raise RuntimeError("forced persistence failure")
            return original_flush(*args, **kwargs)

        with patch.object(self.session, "flush", side_effect=fail_after_snapshots):
            with self.assertRaisesRegex(RuntimeError, "forced persistence failure"):
                self.post_run(self.run_payload([container["id"]], [package["id"]]))
        self.session.expire_all()
        self.assertEqual(self.session.scalars(select(PackingRun)).all(), [])
        self.assertEqual(self.session.scalars(select(RunItem)).all(), [])
        self.assertEqual(self.session.scalars(select(RunContainer)).all(), [])
        self.assertEqual(self.session.scalars(select(PackingPlacement)).all(), [])

    def test_endpoint_requires_authentication_and_valid_source_selection(self) -> None:
        path = f"/api/v1/projects/{self.project_id}/packing-runs"
        self.assertEqual(self.client.post(path, json={}).status_code, 401)
        self.assertEqual(self.post_run(self.run_payload([str(uuid4())], [str(uuid4())])).status_code, 422)


if __name__ == "__main__":
    unittest.main()
