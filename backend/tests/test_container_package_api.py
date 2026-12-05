from __future__ import annotations

import unittest
from decimal import Decimal
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.database.session import engine, get_db_session
from app.main import app
from app.models import (
    ContainerDefinition,
    PackingRun,
    PackageDefinition,
    RunContainer,
    RunItem,
)

VALID_PASSWORD = "correct-horse-battery-staple"


class ContainerPackageApiTests(unittest.TestCase):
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

    def tearDown(self) -> None:
        self.client.close()
        app.dependency_overrides.clear()
        self.session.close()
        self.outer_transaction.rollback()
        self.connection.close()

    def create_account(self, email: str | None = None) -> tuple[str, str]:
        email = email or f"phase4-{uuid4()}@example.com"
        registered = self.client.post(
            "/api/v1/auth/register",
            json={"name": "Phase Four", "email": email, "password": VALID_PASSWORD},
        )
        self.assertEqual(registered.status_code, 201, registered.text)
        login = self.client.post(
            "/api/v1/auth/login", json={"email": email, "password": VALID_PASSWORD}
        )
        self.assertEqual(login.status_code, 200, login.text)
        project = self.client.post(
            "/api/v1/projects",
            headers={"Authorization": f"Bearer {login.json()['access_token']}"},
            json={"project_name": "Phase Four Project"},
        )
        self.assertEqual(project.status_code, 201, project.text)
        return login.json()["access_token"], project.json()["id"]

    @staticmethod
    def headers(token: str) -> dict[str, str]:
        return {"Authorization": f"Bearer {token}"}

    def test_container_crud_preserves_source_values_and_returns_canonical_mm(self) -> None:
        token, project_id = self.create_account()
        root = f"/api/v1/projects/{project_id}/containers"
        created = self.client.post(
            root,
            headers=self.headers(token),
            json={
                "container_name": "Pallet",
                "length": "100.000",
                "width": "50.000",
                "height": "30.000",
                "unit": "cm",
                "max_weight": "1200.500",
                "quantity_available": 3,
            },
        )
        self.assertEqual(created.status_code, 201, created.text)
        body = created.json()
        self.assertEqual(body["length"], "100.000")
        self.assertEqual(body["unit"], "cm")
        self.assertEqual(
            body["canonical_dimensions_mm"],
            {"length": "1000.000", "width": "500.000", "height": "300.000"},
        )

        container_id = body["id"]
        self.assertEqual(self.client.get(root, headers=self.headers(token)).status_code, 200)
        self.assertEqual(
            self.client.get(f"{root}/{container_id}", headers=self.headers(token)).status_code,
            200,
        )
        updated = self.client.patch(
            f"{root}/{container_id}",
            headers=self.headers(token),
            json={"length": "101.125", "max_weight": None, "quantity_available": None},
        )
        self.assertEqual(updated.status_code, 200, updated.text)
        self.assertEqual(updated.json()["length"], "101.125")
        self.assertIsNone(updated.json()["max_weight"])
        self.assertIsNone(updated.json()["quantity_available"])
        self.assertEqual(updated.json()["canonical_dimensions_mm"]["length"], "1011.250")
        unit_update = self.client.patch(
            f"{root}/{container_id}",
            headers=self.headers(token),
            json={"length": "1011.250", "width": "500.000", "height": "300.000", "unit": "mm"},
        )
        self.assertEqual(unit_update.status_code, 200, unit_update.text)
        self.assertEqual(unit_update.json()["canonical_dimensions_mm"]["length"], "1011.250")
        deleted = self.client.delete(f"{root}/{container_id}", headers=self.headers(token))
        self.assertEqual(deleted.status_code, 204)
        self.assertEqual(self.client.get(f"{root}/{container_id}", headers=self.headers(token)).status_code, 404)

    def test_package_crud_preserves_source_values_and_returns_canonical_mm(self) -> None:
        token, project_id = self.create_account()
        root = f"/api/v1/projects/{project_id}/packages"
        created = self.client.post(
            root,
            headers=self.headers(token),
            json={
                "package_name": "Box",
                "length": "10.000",
                "width": "8.000",
                "height": "6.000",
                "unit": "in",
                "quantity": 12,
                "weight": "1.250",
                "priority": 2,
                "rotation_allowed": False,
            },
        )
        self.assertEqual(created.status_code, 201, created.text)
        body = created.json()
        self.assertEqual(body["length"], "10.000")
        self.assertEqual(body["unit"], "in")
        self.assertEqual(body["canonical_dimensions_mm"]["length"], "254.0000")
        package_id = body["id"]
        self.assertEqual(self.client.get(root, headers=self.headers(token)).status_code, 200)
        self.assertEqual(
            self.client.get(f"{root}/{package_id}", headers=self.headers(token)).status_code,
            200,
        )
        unit_update = self.client.patch(
            f"{root}/{package_id}",
            headers=self.headers(token),
            json={"length": "25.400", "width": "20.320", "height": "15.240", "unit": "cm"},
        )
        self.assertEqual(unit_update.status_code, 200, unit_update.text)
        self.assertEqual(unit_update.json()["canonical_dimensions_mm"]["length"], "254.000")
        updated = self.client.patch(
            f"{root}/{package_id}",
            headers=self.headers(token),
            json={"quantity": 7, "weight": None, "priority": None},
        )
        self.assertEqual(updated.status_code, 200, updated.text)
        self.assertEqual(updated.json()["quantity"], 7)
        self.assertIsNone(updated.json()["weight"])
        self.assertIsNone(updated.json()["priority"])
        self.assertEqual(
            self.client.delete(f"{root}/{package_id}", headers=self.headers(token)).status_code,
            204,
        )

    def test_container_and_package_routes_require_authentication(self) -> None:
        for path in (
            "/api/v1/projects/00000000-0000-0000-0000-000000000001/containers",
            "/api/v1/projects/00000000-0000-0000-0000-000000000001/packages",
        ):
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 401)

    def test_nested_resource_access_is_scoped_to_owner_and_project(self) -> None:
        token_a, project_a = self.create_account()
        token_b, project_b = self.create_account()
        another_project = self.client.post(
            "/api/v1/projects",
            headers=self.headers(token_a),
            json={"project_name": "Another owned project"},
        )
        self.assertEqual(another_project.status_code, 201, another_project.text)
        another_project_id = another_project.json()["id"]
        first = self.client.post(
            f"/api/v1/projects/{project_a}/containers",
            headers=self.headers(token_a),
            json={"container_name": "A", "length": 1, "width": 1, "height": 1, "unit": "mm"},
        )
        self.assertEqual(first.status_code, 201, first.text)
        container_id = first.json()["id"]
        self.assertEqual(
            self.client.get(
                f"/api/v1/projects/{project_b}/containers/{container_id}",
                headers=self.headers(token_b),
            ).status_code,
            404,
        )
        self.assertEqual(
            self.client.get(
                f"/api/v1/projects/{project_a}/containers/{container_id}",
                headers=self.headers(token_b),
            ).status_code,
            404,
        )
        self.assertEqual(
            self.client.get(
                f"/api/v1/projects/{another_project_id}/containers/{container_id}",
                headers=self.headers(token_a),
            ).status_code,
            404,
        )
        package = self.client.post(
            f"/api/v1/projects/{project_a}/packages",
            headers=self.headers(token_a),
            json={"package_name": "Scoped package", "length": 1, "width": 1, "height": 1, "unit": "mm", "quantity": 1},
        )
        self.assertEqual(package.status_code, 201, package.text)
        self.assertEqual(
            self.client.get(
                f"/api/v1/projects/{project_b}/packages/{package.json()['id']}",
                headers=self.headers(token_b),
            ).status_code,
            404,
        )
        self.assertEqual(
            self.client.get(
                f"/api/v1/projects/{uuid4()}/containers", headers=self.headers(token_a)
            ).status_code,
            404,
        )
        self.assertEqual(
            self.client.get(
                f"/api/v1/projects/{project_a}/packages/not-a-uuid", headers=self.headers(token_a)
            ).status_code,
            422,
        )

    def test_invalid_values_and_precision_are_rejected_without_database_rounding(self) -> None:
        token, project_id = self.create_account()
        root = f"/api/v1/projects/{project_id}/containers"
        base = {"container_name": "Invalid candidate", "width": 1, "height": 1, "unit": "mm"}
        invalid_lengths = [0, -1, "NaN", "Infinity", "-Infinity", "1.2345", "1000000000"]
        for length in invalid_lengths:
            payload = {**base, "length": length}
            with self.subTest(length=length):
                response = self.client.post(root, headers=self.headers(token), json=payload)
                self.assertEqual(response.status_code, 422, response.text)
        maximum = self.client.post(
            root,
            headers=self.headers(token),
            json={**base, "length": "999999999.999"},
        )
        self.assertEqual(maximum.status_code, 201, maximum.text)

    def test_patch_null_rules_empty_body_and_unknown_fields(self) -> None:
        token, project_id = self.create_account()
        root = f"/api/v1/projects/{project_id}/packages"
        created = self.client.post(
            root,
            headers=self.headers(token),
            json={"package_name": "Box", "length": 1, "width": 1, "height": 1, "unit": "mm", "quantity": 1},
        )
        self.assertEqual(created.status_code, 201, created.text)
        url = f"{root}/{created.json()['id']}"
        for payload in ({}, {"package_name": None}, {"unit": "ft"}, {"user_id": str(uuid4())}):
            with self.subTest(payload=payload):
                self.assertEqual(
                    self.client.patch(url, headers=self.headers(token), json=payload).status_code,
                    422,
                )
        self.assertEqual(
            self.client.patch(url, headers=self.headers(token), json={"unit": "in"}).status_code,
            422,
        )

    def test_invalid_units_quantities_and_optional_weights_are_rejected(self) -> None:
        token, project_id = self.create_account()
        containers = f"/api/v1/projects/{project_id}/containers"
        packages = f"/api/v1/projects/{project_id}/packages"
        valid_container = {"container_name": "C", "length": 1, "width": 1, "height": 1, "unit": "mm"}
        for extra in (
            {"unit": "ft"},
            {"max_weight": 0},
            {"max_weight": "NaN"},
            {"quantity_available": 0},
            {"quantity_available": -1},
            {"quantity_available": True},
            {"project_id": str(uuid4())},
            {"user_id": str(uuid4())},
        ):
            response = self.client.post(
                containers, headers=self.headers(token), json={**valid_container, **extra}
            )
            self.assertEqual(response.status_code, 422, response.text)

        valid_package = {"package_name": "P", "length": 1, "width": 1, "height": 1, "unit": "mm", "quantity": 1}
        for extra in (
            {"unit": "ft"},
            {"quantity": 0},
            {"quantity": -1},
            {"quantity": 1.5},
            {"quantity": True},
            {"weight": 0},
            {"weight": "Infinity"},
            {"priority": -1},
        ):
            response = self.client.post(
                packages, headers=self.headers(token), json={**valid_package, **extra}
            )
            self.assertEqual(response.status_code, 422, response.text)

        for value in (0, -1, "NaN", "Infinity", "-Infinity", "1.2345", "1000000000"):
            response = self.client.post(
                packages,
                headers=self.headers(token),
                json={**valid_package, "length": value},
            )
            self.assertEqual(response.status_code, 422, response.text)

    def test_snapshot_values_survive_source_edits_and_deletions(self) -> None:
        token, project_id = self.create_account()
        headers = self.headers(token)
        container_response = self.client.post(
            f"/api/v1/projects/{project_id}/containers",
            headers=headers,
            json={"container_name": "Snapshot container", "length": 100, "width": 80, "height": 60, "unit": "cm"},
        )
        package_response = self.client.post(
            f"/api/v1/projects/{project_id}/packages",
            headers=headers,
            json={"package_name": "Snapshot package", "length": 10, "width": 8, "height": 6, "unit": "cm", "quantity": 2, "rotation_allowed": True},
        )
        self.assertEqual(container_response.status_code, 201, container_response.text)
        self.assertEqual(package_response.status_code, 201, package_response.text)
        container_id, package_id = container_response.json()["id"], package_response.json()["id"]

        source_container = self.session.get(ContainerDefinition, container_id)
        source_package = self.session.get(PackageDefinition, package_id)
        run = PackingRun(
            owner_user_id=source_container.project.user_id,
            project_id=source_container.project_id,
            source_container_definition_id=source_container.id,
            project_name_snapshot="Phase Four Project",
            algorithm_name="snapshot-test",
            algorithm_version="1",
            algorithm_configuration={},
            input_snapshot={"unit": "cm"},
            status="completed",
        )
        run_container = RunContainer(
            run=run,
            source_container_definition=source_container,
            container_index=0,
            container_name_snapshot=source_container.container_name,
            length=source_container.length,
            width=source_container.width,
            height=source_container.height,
            unit=source_container.unit,
            max_weight=source_container.max_weight,
        )
        run_item = RunItem(
            run=run,
            source_package_definition=source_package,
            item_index=0,
            package_name_snapshot=source_package.package_name,
            source_quantity_snapshot=source_package.quantity,
            length=source_package.length,
            width=source_package.width,
            height=source_package.height,
            unit=source_package.unit,
            weight=source_package.weight,
            priority=source_package.priority,
            rotation_allowed=source_package.rotation_allowed,
        )
        self.session.add_all([run_container, run_item])
        self.session.flush()
        self.session.commit()

        container_url = f"/api/v1/projects/{project_id}/containers/{container_id}"
        package_url = f"/api/v1/projects/{project_id}/packages/{package_id}"
        self.assertEqual(
            self.client.patch(container_url, headers=headers, json={"length": 200}).status_code,
            200,
        )
        self.assertEqual(
            self.client.patch(package_url, headers=headers, json={"length": 20, "quantity": 4}).status_code,
            200,
        )
        self.assertEqual(self.session.get(RunContainer, run_container.id).length, Decimal("100.000"))
        self.assertEqual(self.session.get(RunItem, run_item.id).length, Decimal("10.000"))
        self.assertEqual(self.session.get(RunItem, run_item.id).source_quantity_snapshot, 2)
        self.session.commit()

        self.assertEqual(self.client.delete(container_url, headers=headers).status_code, 204)
        self.assertEqual(self.client.delete(package_url, headers=headers).status_code, 204)
        self.session.expire_all()
        self.assertEqual(self.session.get(RunContainer, run_container.id).length, Decimal("100.000"))
        self.assertEqual(self.session.get(RunItem, run_item.id).length, Decimal("10.000"))
        self.assertIsNone(self.session.get(RunContainer, run_container.id).source_container_definition_id)
        self.assertIsNone(self.session.get(RunItem, run_item.id).source_package_definition_id)


if __name__ == "__main__":
    unittest.main()
