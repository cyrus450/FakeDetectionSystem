"""Password recovery integration with an isolated database and no external mail."""
import os
import tempfile
import unittest
from datetime import datetime, timedelta
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.api import auth
from backend.database.init_db import Base
from backend.database.session import get_db
from backend.models.password_reset import PasswordReset
from backend.models.user import User
from backend.services import password_reset as recovery


class RecoveryTests(unittest.TestCase):
    email = "Owner@example.com"
    original = "before-reset-123"
    replacement = "after-reset-123"

    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        engine = create_engine(f"sqlite:///{directory}/accounts.db")
        self.addCleanup(engine.dispose)
        Base.metadata.create_all(engine)
        self.sessions = sessionmaker(engine)
        self.enterContext(patch.object(recovery, "SessionLocal", self.sessions))
        self.enterContext(patch.object(auth, "_windows", {}))
        self.enterContext(patch.dict(os.environ, {"SMTP_HOST": ""}))
        app = FastAPI()
        app.include_router(auth.router)

        def database():
            with self.sessions() as session:
                yield session

        app.dependency_overrides[get_db] = database
        self.client = self.enterContext(TestClient(app))
        self.client.post("/auth/register", json={
            "name": "Owner", "email": self.email, "password": self.original
        }).raise_for_status()

    def login(self, password):
        return self.client.post("/auth/login", json={"email": self.email, "password": password})

    def reset(self, code, password=replacement, email=email):
        return self.client.post("/auth/reset-password", json={
            "email": email, "code": code, "password": password
        })

    def request(self, email=email):
        return self.client.post("/auth/forgot-password", json={"email": email})

    def test_offline_recovery_and_sessions(self):
        headers = {"Authorization": "Bearer " + self.login(self.original).json()["access_token"]}
        self.assertEqual(self.request().json(), {"delivery": "local"})
        with self.sessions.begin() as db:
            self.assertIsNone(db.get(PasswordReset, 1))
            code = recovery.issue_code(db, self.email)
        with self.sessions.begin() as db:
            self.assertNotEqual(db.get(PasswordReset, 1).digest, code)
        for password in ("too-short", "é" * 37, "invalid-password\x00"):
            self.assertEqual(self.reset(code, password).status_code, 400)
        self.assertEqual(self.reset("z" * 32).status_code, 400)
        self.assertEqual(self.reset(code, email="owner@example.com").status_code, 400)
        self.client.get("/auth/me", headers=headers).raise_for_status()
        self.reset(code).raise_for_status()
        self.assertEqual(self.reset(code).status_code, 400)
        self.assertEqual(self.client.get("/auth/me", headers=headers).status_code, 401)
        self.assertEqual(self.login(self.original).status_code, 401)
        self.login(self.replacement).raise_for_status()
        with self.sessions() as db:
            self.assertEqual(db.get(User, 1).email, self.email)
            self.assertIsNone(db.get(PasswordReset, 1))

    def test_email_cooldown_expiry_and_reissue(self):
        with patch.dict(os.environ, {"SMTP_HOST": "test.invalid", "SMTP_FROM": "app@example.com",
                                     "SMTP_USER": "", "SMTP_PASSWORD": "", "SMTP_PORT": "587"}), patch.object(recovery, "send_code") as send:
            self.assertEqual(self.request("missing@example.com").json(), self.request().json())
            self.assertEqual(self.request().json(), {"delivery": "email"})
            send.assert_called_once()
            recipient, code, _ = send.call_args.args
            self.assertEqual(recipient, self.email)
            with self.sessions.begin() as db:
                db.get(PasswordReset, 1).issued_at = datetime.utcnow() - timedelta(minutes=16)
            self.assertEqual(self.reset(code).status_code, 400)
            self.request().raise_for_status()
            self.assertEqual(self.reset(code).status_code, 400)
            self.reset(send.call_args.args[1]).raise_for_status()

    def test_rate_limit(self):
        for _ in range(20):
            self.assertEqual(self.request().status_code, 202)
        self.assertEqual(self.request().status_code, 429)
        self.assertEqual(self.reset("x" * 32).status_code, 429)
        self.login(self.original).raise_for_status()

    def test_invalid_mail_settings_never_fall_back_to_local_codes(self):
        with patch.dict(os.environ, {"SMTP_HOST": "smtp.example.com", "SMTP_USER": "sender",
                                     "SMTP_FROM": "sender@example.com", "SMTP_PASSWORD": ""}):
            self.assertEqual(self.request().status_code, 503)
            self.assertEqual(self.request("missing@example.com").status_code, 503)

    def test_smtp_message_and_redemption(self):
        with patch.dict(os.environ, {
            "SMTP_HOST": "smtp.example.com", "SMTP_PORT": "587", "SMTP_FROM": "sender@example.com",
            "SMTP_USER": "sender", "SMTP_PASSWORD": "test-only",
        }), patch("backend.services.recovery_mail.smtplib.SMTP") as smtp:
            result = self.request()
            self.assertEqual(result.json(), {"delivery": "email"})
            server = smtp.return_value
            self.assertEqual([call[0] for call in server.method_calls], ["starttls", "login", "send_message"])
            server.login.assert_called_once_with("sender", "test-only")
            message = server.send_message.call_args.args[0]
            self.assertEqual(message["To"], self.email)
            self.assertEqual(message["From"], "sender@example.com")
            self.assertNotIn("test-only", message.as_string())
            code = message.get_content().splitlines()[2]
            self.assertEqual(len(code), 32)
            self.assertNotIn(code, result.text)
            self.reset(code).raise_for_status()

    def test_implicit_tls_and_mail_failure_do_not_expose_secrets(self):
        with patch.dict(os.environ, {
            "SMTP_HOST": "smtp.example.com", "SMTP_PORT": "465", "SMTP_FROM": "sender@example.com",
            "SMTP_USER": "sender", "SMTP_PASSWORD": "test-only",
        }), patch("backend.services.recovery_mail.smtplib.SMTP_SSL") as smtp:
            server = smtp.return_value
            server.login.side_effect = OSError("private diagnostic test-only")
            with self.assertLogs(recovery.logger, "ERROR") as logs:
                response = self.request()
            smtp.assert_called_once()
            server.starttls.assert_not_called()
            server.send_message.assert_not_called()
            self.assertEqual(response.json(), self.request("missing@example.com").json())
            self.assertNotIn("test-only", response.text + str(logs.output))
            self.assertNotIn(self.email, str(logs.output))
