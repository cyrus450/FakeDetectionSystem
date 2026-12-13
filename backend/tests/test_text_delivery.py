"""Exercise private snapshots against disposable SQLite or a test-only Postgres."""

import os
import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from fastapi import FastAPI
from fastapi.testclient import TestClient
from pypdf import PdfReader
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session

from backend.ai.text.calibration import SIGNALS
from backend.api import auth, dashboard, history, text
from backend.database.base import Base
from backend.database.session import get_db
from backend.models.upload import Upload
from backend.services import text_detection_service as service
from backend.tests.test_text_inference import SAMPLE


class DeliveryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = cls.enterClassContext(tempfile.TemporaryDirectory())
        cls.storage = Path(tmp) / "documents"
        cls.storage.mkdir()
        cls.engine = create_engine(
            os.getenv("TEXT_TEST_DATABASE_URL", f"sqlite:///{tmp}/test.db")
        )
        cls.addClassCleanup(cls.engine.dispose)
        Base.metadata.create_all(cls.engine)
        cls.enterClassContext(patch.object(service, "TEXT_DIR", cls.storage))
        app = FastAPI()
        for router in (auth.router, text.router, dashboard.router, history.router):
            app.include_router(router)

        def database():
            with Session(cls.engine) as db:
                yield db

        app.dependency_overrides[get_db] = database
        cls.client = cls.enterClassContext(TestClient(app))
        cls.users = []
        for _ in range(2):
            identity = {
                "email": f"{uuid4().hex}@example.com",
                "password": "test-password-123",
            }
            cls.client.post(
                "/auth/register", json={**identity, "name": "Text test"}
            ).raise_for_status()
            token = cls.client.post("/auth/login", json=identity).json()["access_token"]
            cls.users.append({"Authorization": "Bearer " + token})

    def state(self):
        with Session(self.engine) as db:
            return db.scalar(select(func.count()).select_from(Upload)), set(
                self.storage.iterdir()
            )

    def test_bad_input_does_not_persist(self):
        before = self.state()
        self.assertEqual(
            self.client.post("/detect/text", data={"text": SAMPLE}).status_code, 401
        )
        for name, content, status in (
            ("bad.txt", b"\xff\xff", 400),
            ("test.txt", b"", 400),
            ("test.docx", b"broken", 400),
            ("x.bin", b"invalid", 400),
            ("test.pdf", b"text", 400),
            ("test.txt", b"a" * (service.MAX_SIZE + 1), 413),
            ("a.txt", b"too few words", 422),
        ):
            result = self.client.post(
                "/detect/text", files={"file": (name, content)}, headers=self.users[0]
            )
            self.assertEqual(result.status_code, status, name)
        both = self.client.post(
            "/detect/text",
            data={"text": SAMPLE},
            files={"file": ("test.txt", SAMPLE)},
            headers=self.users[0],
        )
        self.assertEqual(both.status_code, 400)
        self.assertEqual(self.state(), before)

    def test_failure_rolls_back_file_and_row(self):
        before = self.state()
        with (
            patch.object(
                service.text_inference,
                "analyze",
                return_value={
                    "metadata": {},
                    "version": "test",
                    "method": {"name": "demo"},
                    "prediction": "Inconclusive",
                    "confidence": 0.5,
                },
            ),
            patch.object(
                service, "save_detection_result", side_effect=RuntimeError("test")
            ),
            self.assertLogs(level="ERROR"),
        ):
            result = self.client.post(
                "/detect/text", data={"text": SAMPLE}, headers=self.users[0]
            )
            self.assertEqual(result.status_code, 503)
        self.assertEqual(self.state(), before)

    @unittest.skipUnless(SIGNALS.exists(), "Requires installed text weights")
    def test_private_snapshots_and_downloads(self):
        own, other = self.users
        response = self.client.post(
            "/detect/text",
            headers=own,
            files={"file": ("../private-story.txt", SAMPLE.encode(), "text/plain")},
        )
        self.assertEqual(response.status_code, 200, response.text[:200])
        out = response.json()
        self.assertIsNone(out["file_path"])
        report = out["report"]
        self.assertEqual(report["metadata"]["filename"], "private-story.txt")
        self.assertEqual(report["prediction"], out["prediction"])
        self.assertEqual(report["metadata"]["words"], len(SAMPLE.split()))
        self.assertAlmostEqual(
            out["confidence"],
            max(report["decision"]["ai_score"], report["decision"]["human_score"]),
        )
        doc_id = out["detection_id"]
        route = f"/detect/text/{doc_id}"
        for tail in ("", "/report.pdf", "/report.json?redact=true"):
            self.assertEqual(self.client.get(route + tail).status_code, 401)
            self.assertEqual(
                self.client.get(route + tail, headers=other).status_code, 404
            )
        self.assertEqual(self.client.get("/history/", headers=other).json(), [])
        for row in (
            self.client.get("/history/", headers=own).json()[0],
            self.client.get("/dashboard/", headers=own).json()["latest_detection"],
        ):
            self.assertTrue(row["report_available"])
            self.assertEqual(row["detection_id"], doc_id)
        with patch.object(
            service.text_inference, "analyze", side_effect=AssertionError("re-scored")
        ):
            self.assertEqual(self.client.get(route, headers=own).json(), out)
            for redacted in (False, True):
                suffix = "?redact=true" if redacted else ""
                data = self.client.get(route + "/report.json" + suffix, headers=own)
                if not redacted:
                    self.assertEqual(data.json(), out)
                pdf = self.client.get(route + "/report.pdf" + suffix, headers=own)
                self.assertEqual(pdf.headers["cache-control"], "private, no-store")
                content = " ".join(
                    p.extract_text() for p in PdfReader(BytesIO(pdf.content)).pages
                )
                for term in (
                    "Model comparison",
                    "Predictability",
                    "Measured performance",
                    "DetectRL-X",
                    "TextSight",
                    "Glossary",
                ):
                    self.assertIn(term, content)
                for term in (
                    "OrchardLane",
                    "private-story.txt",
                    report["metadata"]["sha256"][:20],
                ):
                    self.assertEqual(term in content, not redacted)
                    self.assertEqual(term in data.text, not redacted)
                self.assertNotIn(str(self.storage), data.text)
