from __future__ import annotations

import time
import unittest
import secrets
from uuid import uuid4
from unittest.mock import patch

import jwt
from fastapi.testclient import TestClient
from sqlalchemy import insert, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import Settings, settings
from app.database.session import engine, get_db_session
from app.main import app
from app.models import User


VALID_PASSWORD = "correct-horse-battery-staple"


class PhaseThreeApiTests(unittest.TestCase):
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

    def register(self, email: str = "asha@example.com", name: str = "Asha") -> dict[str, object]:
        response = self.client.post(
            "/api/v1/auth/register",
            json={"name": name, "email": email, "password": VALID_PASSWORD},
        )
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()

    def login(self, email: str = "asha@example.com") -> str:
        response = self.client.post(
            "/api/v1/auth/login",
            json={"email": email, "password": VALID_PASSWORD},
        )
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()["access_token"]

    def bearer(self, token: str) -> dict[str, str]:
        return {"Authorization": f"Bearer {token}"}

    def test_registration_returns_normalized_public_user(self) -> None:
        body = self.register(email=" ASHA@Example.Com ")
        self.assertEqual(body["user"]["email"], "asha@example.com")
        self.assertNotIn("password_hash", body["user"])
        self.assertNotIn("password", body["user"])

    def test_registration_duplicate_email_is_conflict_even_with_case_variant(self) -> None:
        self.register(email="asha@example.com")
        response = self.client.post(
            "/api/v1/auth/register",
            json={"name": "Another Asha", "email": "ASHA@example.com", "password": VALID_PASSWORD},
        )
        self.assertEqual(response.status_code, 409)

    def test_registration_persists_argon2id_hash_not_plaintext(self) -> None:
        self.register()
        user = self.session.scalar(select(User).where(User.email == "asha@example.com"))
        self.assertIsNotNone(user)
        assert user is not None
        self.assertTrue(user.password_hash.startswith("$argon2id$"))
        self.assertNotEqual(user.password_hash, VALID_PASSWORD)

    def test_registration_validation_does_not_echo_short_password(self) -> None:
        password = "short"
        response = self.client.post(
            "/api/v1/auth/register",
            json={"name": "Asha", "email": "asha@example.com", "password": password},
        )
        self.assertEqual(response.status_code, 422)
        self.assertNotIn(password, response.text)

    def test_database_rejects_duplicate_normalized_email(self) -> None:
        self.register()
        with self.assertRaises(IntegrityError):
            self.session.execute(
                insert(User).values(
                    id=uuid4(),
                    name="Duplicate",
                    email="asha@example.com",
                    password_hash="$argon2id$test-only-placeholder",
                )
            )

    def test_login_returns_hs256_access_token_with_fifteen_minute_expiration(self) -> None:
        self.register()
        response = self.client.post(
            "/api/v1/auth/login",
            json={"email": "ASHA@example.com", "password": VALID_PASSWORD},
        )
        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        self.assertEqual(body["token_type"], "bearer")
        self.assertEqual(body["expires_in"], 900)
        header = jwt.get_unverified_header(body["access_token"])
        claims = jwt.decode(
            body["access_token"],
            settings.jwt_secret_key.get_secret_value(),
            algorithms=["HS256"],
            options={"verify_exp": False},
        )
        self.assertEqual(header["alg"], "HS256")
        self.assertIn("sub", claims)
        self.assertIn("iat", claims)
        self.assertIn("exp", claims)
        self.assertEqual(claims["exp"] - claims["iat"], 900)
        self.assertNotIn("password_hash", body["user"])

    def test_login_rejects_incorrect_password_with_generic_401(self) -> None:
        self.register()
        response = self.client.post(
            "/api/v1/auth/login",
            json={"email": "asha@example.com", "password": "incorrect-password"},
        )
        self.assertEqual(response.status_code, 401)

    def test_login_rejects_unknown_email_with_same_generic_response(self) -> None:
        self.register()
        wrong_password = self.client.post(
            "/api/v1/auth/login",
            json={"email": "asha@example.com", "password": "incorrect-password"},
        )
        unknown_email = self.client.post(
            "/api/v1/auth/login",
            json={"email": "unknown@example.com", "password": VALID_PASSWORD},
        )
        self.assertEqual(unknown_email.status_code, 401)
        self.assertEqual(unknown_email.json(), wrong_password.json())

    def test_login_fails_closed_when_jwt_secret_is_missing(self) -> None:
        self.register()
        with patch.object(settings, "jwt_secret_key", None):
            response = self.client.post(
                "/api/v1/auth/login",
                json={"email": "asha@example.com", "password": VALID_PASSWORD},
            )
        self.assertEqual(response.status_code, 503)
        self.assertNotIn("access_token", response.json())

    def test_current_user_accepts_valid_token_and_returns_public_profile(self) -> None:
        self.register()
        response = self.client.get("/api/v1/auth/me", headers=self.bearer(self.login()))
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["email"], "asha@example.com")
        self.assertNotIn("password_hash", response.json())

    def test_current_user_rejects_invalid_and_expired_tokens(self) -> None:
        invalid = self.client.get(
            "/api/v1/auth/me", headers=self.bearer("not.a.valid.jwt")
        )
        now = int(time.time())
        expired_token = jwt.encode(
            {"sub": str(uuid4()), "iat": now - 120, "exp": now - 60},
            settings.jwt_secret_key.get_secret_value(),
            algorithm="HS256",
        )
        expired = self.client.get(
            "/api/v1/auth/me", headers=self.bearer(expired_token)
        )
        self.assertEqual(invalid.status_code, 401)
        self.assertEqual(expired.status_code, 401)
        self.assertEqual(invalid.json(), expired.json())

    def test_current_user_rejects_missing_required_claims(self) -> None:
        token = jwt.encode(
            {"sub": str(uuid4()), "iat": int(time.time())},
            settings.jwt_secret_key.get_secret_value(),
            algorithm="HS256",
        )
        response = self.client.get("/api/v1/auth/me", headers=self.bearer(token))
        self.assertEqual(response.status_code, 401)

    def test_current_user_rejects_non_hs256_tokens_and_invalid_subjects(self) -> None:
        now = int(time.time())
        secret = settings.jwt_secret_key.get_secret_value()
        non_hs256_token = jwt.encode(
            {"sub": str(uuid4()), "iat": now, "exp": now + 60},
            secrets.token_urlsafe(48),
            algorithm="HS384",
        )
        invalid_subject_token = jwt.encode(
            {"sub": "not-a-uuid", "iat": now, "exp": now + 60},
            secret,
            algorithm="HS256",
        )
        for token in (non_hs256_token, invalid_subject_token):
            with self.subTest(token_type="invalid-claims-or-algorithm"):
                response = self.client.get("/api/v1/auth/me", headers=self.bearer(token))
                self.assertEqual(response.status_code, 401)

    def test_current_user_rejects_missing_bearer_header(self) -> None:
        response = self.client.get("/api/v1/auth/me")
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.headers.get("www-authenticate"), "Bearer")

    def test_production_settings_reject_missing_or_weak_jwt_secret(self) -> None:
        with self.assertRaises(ValueError):
            Settings(app_env="development", jwt_algorithm="HS384", _env_file=None)
        with self.assertRaises(ValueError):
            Settings(app_env="production", jwt_secret_key=None, _env_file=None)
        with self.assertRaises(ValueError):
            Settings(
                app_env="production",
                jwt_secret_key="not-a-cryptographic-signing-key",
                _env_file=None,
            )
        with self.assertRaises(ValueError):
            Settings(app_env="production", jwt_secret_key="A" * 43, _env_file=None)
        with self.assertRaises(ValueError):
            Settings(
                app_env="production",
                jwt_secret_key="replace-with-a-long-random-secret-before-authentication",
                _env_file=None,
            )
        Settings(app_env="production", jwt_secret_key=settings.jwt_secret_key, _env_file=None)

    def test_project_create_list_get_patch_and_delete(self) -> None:
        token = self.login_after_register()
        created = self.client.post(
            "/api/v1/projects",
            headers=self.bearer(token),
            json={"project_name": "Warehouse A", "description": "Initial"},
        )
        self.assertEqual(created.status_code, 201, created.text)
        project = created.json()
        project_id = project["id"]

        listed = self.client.get("/api/v1/projects", headers=self.bearer(token))
        self.assertEqual(listed.status_code, 200)
        self.assertEqual([item["id"] for item in listed.json()], [project_id])

        fetched = self.client.get(f"/api/v1/projects/{project_id}", headers=self.bearer(token))
        self.assertEqual(fetched.status_code, 200)

        updated = self.client.patch(
            f"/api/v1/projects/{project_id}",
            headers=self.bearer(token),
            json={"description": None, "status": "archived"},
        )
        self.assertEqual(updated.status_code, 200, updated.text)
        self.assertIsNone(updated.json()["description"])
        self.assertEqual(updated.json()["status"], "archived")

        other_project = self.client.post(
            "/api/v1/projects",
            headers=self.bearer(self.login_after_register("other@example.com")),
            json={"project_name": "Other user's project"},
        )
        self.assertEqual(other_project.status_code, 201, other_project.text)
        owner_list = self.client.get("/api/v1/projects", headers=self.bearer(token))
        self.assertEqual([item["id"] for item in owner_list.json()], [project_id])

        deleted = self.client.delete(f"/api/v1/projects/{project_id}", headers=self.bearer(token))
        self.assertEqual(deleted.status_code, 204)
        self.assertEqual(
            self.client.get(f"/api/v1/projects/{project_id}", headers=self.bearer(token)).status_code,
            404,
        )

    def test_projects_require_authentication(self) -> None:
        response = self.client.get("/api/v1/projects")
        self.assertEqual(response.status_code, 401)

    def test_project_access_is_hidden_from_another_user(self) -> None:
        owner_token = self.login_after_register("owner@example.com")
        other_token = self.login_after_register("other@example.com")
        created = self.client.post(
            "/api/v1/projects",
            headers=self.bearer(owner_token),
            json={"project_name": "Private project"},
        )
        self.assertEqual(created.status_code, 201, created.text)
        project_id = created.json()["id"]

        get_response = self.client.get(
            f"/api/v1/projects/{project_id}", headers=self.bearer(other_token)
        )
        patch_response = self.client.patch(
            f"/api/v1/projects/{project_id}",
            headers=self.bearer(other_token),
            json={"project_name": "Stolen"},
        )
        delete_response = self.client.delete(
            f"/api/v1/projects/{project_id}", headers=self.bearer(other_token)
        )
        self.assertEqual(get_response.status_code, 404)
        self.assertEqual(patch_response.status_code, 404)
        self.assertEqual(delete_response.status_code, 404)


    def test_project_owner_cannot_be_supplied_by_client(self) -> None:
        token = self.login_after_register()
        response = self.client.post(
            "/api/v1/projects",
            headers=self.bearer(token),
            json={"project_name": "Client owner attempt", "user_id": str(uuid4())},
        )
        self.assertEqual(response.status_code, 422)

    def test_project_patch_rejects_empty_or_invalid_fields(self) -> None:
        token = self.login_after_register()
        created = self.client.post(
            "/api/v1/projects",
            headers=self.bearer(token),
            json={"project_name": "Valid project"},
        )
        project_id = created.json()["id"]
        empty_patch = self.client.patch(
            f"/api/v1/projects/{project_id}", headers=self.bearer(token), json={}
        )
        blank_name = self.client.patch(
            f"/api/v1/projects/{project_id}",
            headers=self.bearer(token),
            json={"project_name": "   "},
        )
        self.assertEqual(empty_patch.status_code, 422)
        self.assertEqual(blank_name.status_code, 422)

    def test_project_missing_or_malformed_id_is_handled_consistently(self) -> None:
        token = self.login_after_register()
        missing = self.client.get(f"/api/v1/projects/{uuid4()}", headers=self.bearer(token))
        malformed = self.client.get("/api/v1/projects/not-a-uuid", headers=self.bearer(token))
        self.assertEqual(missing.status_code, 404)
        self.assertEqual(malformed.status_code, 422)

    def login_after_register(self, email: str = "owner@example.com") -> str:
        self.register(email=email, name="Project Owner")
        return self.login(email=email)


if __name__ == "__main__":
    unittest.main()
