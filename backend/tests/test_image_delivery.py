"""Authenticated image API integration. Defaults to a disposable SQLite file.

Set IMAGE_TEST_DATABASE_URL to an empty disposable PostgreSQL database to also
exercise its native schema and transaction semantics.
"""

import json
import os
import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

import numpy as np
from fastapi import FastAPI
from fastapi.testclient import TestClient
from PIL import Image
from pypdf import PdfReader
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session

from backend.api import auth, dashboard, history, image
from backend.ai.image.forensics.spatial import measure
from backend.ai.image.face.pipeline import face_pipeline, face_detector
from backend.ai.image.inference import image_inference
from backend.ai.image.specialists import Specialist
from backend.database.base import Base
from backend.database.session import get_db
from backend.models.upload import Upload
from backend.models.image_report import ImageReport
from backend.models.user import User
from backend.services.history_service import get_detection_history
from backend.models.detection_result import DetectionResult
from backend.services import image_detection_service as service


def image_bytes(fmt="PNG", size=(64, 64)):
    stream = BytesIO()
    Image.new("RGB", size, "black").save(stream, format=fmt)
    return stream.getvalue()


class ForensicTests(unittest.TestCase):
    @unittest.skipUnless((Path.home() / ".insightface/models/buffalo_l/det_10g.onnx").is_file(),
                         "Local InsightFace weights unavailable")
    def test_multiscale_close_up_and_group(self):
        from skimage.data import astronaut
        image = np.ascontiguousarray(astronaut()[:, :, ::-1])
        close_up = image[40:170, 155:285]
        group = np.concatenate([image, image], axis=1)
        self.assertEqual(face_pipeline.analyze(close_up)["faces_detected"], 1)
        self.assertEqual(face_pipeline.analyze(group)["faces_detected"], 2)

    def test_optional_detector_failure_is_not_no_faces(self):
        with patch.object(face_detector, "detect", side_effect=RuntimeError("unavailable")), self.assertLogs(level="WARNING"):
            report = face_pipeline.analyze(np.zeros((16, 16, 3), dtype=np.uint8))
        self.assertIsNone(report["faces_detected"])
        self.assertEqual(report["status"], "unavailable")

    def test_flat_and_tiny(self):
        for size in [(1, 1), (1, 32), (32, 1), (15, 17)]:
            result, _ = measure(Image.new("RGB", size), is_jpeg=False)
            self.assertEqual(result["ela"]["max_difference"], 0)
            self.assertEqual(result["noise"]["mean_noise"], 0)
            self.assertIsNone(result["jpeg"]["jpeg_artifact_score"])
            self.assertIsNone(result["spatial"]["fft_high_frequency_fraction"])
            json.dumps(result, allow_nan=False)

    def test_texture_grid_and_frequency(self):
        grid = np.tile(np.repeat([0, 255], 8), (32, 2)).astype(np.uint8)
        report, _ = measure(Image.fromarray(grid), is_jpeg=True)
        self.assertEqual(report["jpeg"]["vertical_block_score"], 255)
        self.assertGreater(report["spatial"]["edge_fraction"], 0)
        self.assertGreater(report["spatial"]["lbp_entropy_bits"], 0)
        self.assertGreater(report["spatial"]["dct_high_frequency_fraction"], 0)


class DeliveryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        directory = Path(cls.tmp.name)
        cls.storage = directory / "uploads"
        cls.storage.mkdir()
        cls.engine = create_engine(os.getenv("IMAGE_TEST_DATABASE_URL", f"sqlite:///{directory}/test.db"))
        cls.addClassCleanup(cls.engine.dispose)
        Base.metadata.create_all(cls.engine)
        cls.enterClassContext(patch.object(service, "IMAGE_DIR", cls.storage))
        app = FastAPI()
        for router in [auth.router, image.router, history.router, dashboard.router]:
            app.include_router(router)

        def database():
            with Session(cls.engine) as session:
                yield session
        app.dependency_overrides[get_db] = database
        cls.client = cls.enterClassContext(TestClient(app))
        cls.headers = []
        for _ in range(2):
            identity = {"email": f"{uuid4().hex}@example.com", "password": "test-pass-123"}
            cls.client.post("/auth/register", json={**identity, "name": "Image test"}).raise_for_status()
            login = cls.client.post("/auth/login", json=identity)
            login.raise_for_status()
            cls.headers.append({"Authorization": f"Bearer {login.json()['access_token']}"})

    def upload(self, name, content, headers=None):
        return self.client.post("/detect/image", headers=headers if headers is not None else self.headers[0],
                                files={"file": (name, content, "application/octet-stream")})

    def state(self):
        with Session(self.engine) as db:
            return (db.scalar(select(func.count()).select_from(Upload)),
                    db.scalar(select(func.count()).select_from(DetectionResult)),
                    db.scalar(select(func.count()).select_from(ImageReport)), set(self.storage.iterdir()))

    def test_multipicture_jpeg_preserves_upload_and_analyzes_primary_only(self):
        buf = BytesIO()
        Image.new("RGB", (112, 96), "blue").save(
            buf, "MPO", save_all=True,
            append_images=[Image.new("L", (32, 24), 80), Image.new("L", (56, 48), 120)],
        )
        content = buf.getvalue()
        service.validate_image(content, ".jpeg")
        self.assertEqual(self.upload("wrong.png", content).status_code, 400)
        with patch.object(service, "MAX_PIXELS", 10000):
            self.assertEqual(self.upload("photo.jpg", content).status_code, 413)
        response = self.upload("photo.JPG", content)
        self.assertEqual(response.status_code, 200, response.text[:200])
        result = response.json()
        report = result["report"]
        meta = report["metadata"]
        self.assertEqual((meta["format"], meta["container"], meta["image_count"]), ("JPEG", "MPO", 3))
        self.assertEqual((meta["width"], meta["height"], meta["analyzed_index"]), (112, 96, 0))
        self.assertEqual(report["jpeg"]["status"], "measured")
        self.assertEqual(Path(result["file_path"]).read_bytes(), content)
        path = f"/detect/image/{result['detection_id']}/report.pdf"
        pdf = self.client.get(path, headers=self.headers[0])
        self.assertIn("Only the primary photo", PdfReader(BytesIO(pdf.content)).pages[0].extract_text())

    @unittest.skipUnless(os.getenv("IMAGE_CREDENTIAL_FIXTURE"), "Signed test image not configured")
    def test_signed_report_includes_v3_details_and_no_false_confidence(self):
        response = self.upload("signed.png", Path(os.environ["IMAGE_CREDENTIAL_FIXTURE"]).read_bytes())
        response.raise_for_status()
        result = response.json()
        self.assertIsNone(result["confidence"])
        self.assertEqual(result["report"]["assessment"]["scope"], "signed")
        rows = self.client.get("/history/", headers=self.headers[0]).json()
        item = next(r for r in rows if r["detection_id"] == result["detection_id"])
        self.assertEqual(item["image_label"], "AI-generated origin")
        self.assertIsNone(item["confidence"])
        self.assertEqual(len(result["report"]["visual_analysis"]["scan"]), 9)
        url = f"/detect/image/{result['detection_id']}/report.pdf"
        pdf = self.client.get(url, headers=self.headers[0])
        pdf.raise_for_status()
        text = " ".join(page.extract_text() for page in PdfReader(BytesIO(pdf.content)).pages)
        for section in ("AI-generated origin", "Capture and processing", "Nine overlapping windows",
                        "Camera controls and calibration", "OpenFake final"):
            self.assertIn(section, text)

    def test_auth_and_invalid_files(self):
        before = self.state()
        animated = BytesIO()
        Image.new("RGB", (8, 8)).save(animated, "PNG", save_all=True,
                                     append_images=[Image.new("RGB", (8, 8), "white")])
        for headers in ({}, {"Authorization": "Bearer invalid"}):
            self.assertEqual(self.upload("photo.png", image_bytes(), headers).status_code, 401)
        for filename, content, status in [
            ("x.txt", image_bytes(), 400), ("x.png", b"oops", 400), ("x.jpg", image_bytes(), 400),
            ("animated.png", animated.getvalue(), 400),
            ("x.png", image_bytes()[:45], 400), ("x.png", b"0" * (service.MAX_IMAGE_SIZE + 1), 413)]:
            with self.subTest(filename=filename, status=status):
                self.assertEqual(self.upload(filename, content).status_code, status)
        with patch.object(service, "MAX_PIXELS", 100):
            self.assertEqual(self.upload("x.png", image_bytes()).status_code, 413)
        self.assertEqual(self.state(), before)

    def test_pipeline_and_database_failure_cleanup(self):
        before = self.state()
        with patch.object(service.image_pipeline, "analyze", side_effect=RuntimeError("test inference failure")):
            self.assertEqual(self.upload("x.png", image_bytes()).status_code, 500)
        with patch.object(service, "save_detection_result", side_effect=RuntimeError("test insert failure")):
            self.assertEqual(self.upload("x.png", image_bytes()).status_code, 500)
        self.assertEqual(self.state(), before)

    def test_authenticated_detection_and_private_history(self):
        from skimage.data import astronaut
        face = BytesIO()
        Image.fromarray(astronaut()).save(face, format="JPEG")
        initial = self.client.get("/dashboard/", headers=self.headers[0]).json()["image_count"]
        for filename, content, face_expected in [
            ("../portrait.jpg", face.getvalue(), True), ("flat.webp", image_bytes("WEBP"), False)]:
            with self.subTest(filename=filename):
                heads = tuple(Specialist(task, 3, np.zeros(1536), 0, "test")
                              for task in ("generation", "portrait"))
                with patch.object(service.image_pipeline, "specialists", heads):
                    response = self.upload(filename, content)
                self.assertEqual(response.status_code, 200, response.text[:400])
                result = response.json()
                report = result["report"]
                self.assertEqual(report["decision"]["prediction"], result["prediction"])
                self.assertEqual(report["decision"]["confidence"], result["confidence"])
                for key in ("explanation", "professional_report", "formatted_report"):
                    self.assertEqual(report[key]["prediction"], result["prediction"])
                    self.assertEqual(report[key]["confidence"], result["confidence"])
                    self.assertEqual(report[key]["confidence_percent"], round(result["confidence"] * 100, 2))
                self.assertEqual(Path(result["file_path"]).parent, self.storage)
                faces = report["face_analysis"]
                self.assertIn(report["decision"]["task"], ("generation", "portrait"))
                self.assertEqual(report["specialists"]["scores"]["generation"], 0.5)
                self.assertEqual("portrait" in report["specialists"]["scores"], report["decision"]["task"] == "portrait")
                self.assertNotIn("specialist_scores", report["ai_detector"])
                if (Path.home() / ".insightface/models/buffalo_l/det_10g.onnx").is_file():
                    self.assertEqual(faces["status"], "measured")
                if faces["status"] == "measured":
                    self.assertEqual(bool(faces["faces_detected"]), face_expected)
                    if face_expected:
                        self.assertGreater(faces["faces"][0]["landmarks"]["num_landmarks"], 0)
                else:
                    self.assertIsNone(faces["faces_detected"])
                self.assertTrue(report["visuals"]["files"]["ela"].startswith("data:image/jpeg;base64,"))
                own = self.client.get("/history/", headers=self.headers[0]).json()[0]
                self.assertEqual(own["detection_id"], result["detection_id"])
                self.assertEqual(own["confidence"], result["confidence"])
                self.assertTrue(own["report_available"])
                self.assertEqual(own["model_name"], report["decision"]["model"])
                url = "/detect/image/" + str(result["detection_id"])
                for endpoint in (url, url + "/report.pdf"):
                    self.assertEqual(self.client.get(endpoint).status_code, 401)
                    self.assertEqual(self.client.get(endpoint, headers=self.headers[1]).status_code, 404)
                with patch.object(service.image_pipeline, "analyze", side_effect=AssertionError("ran twice")):
                    saved = self.client.get(url, headers=self.headers[0]).json()
                    pdf = self.client.get(url + "/report.pdf", headers=self.headers[0])
                self.assertEqual(saved["report"], report)
                self.assertIsNone(saved["file_path"])
                self.assertEqual(pdf.headers["content-type"], "application/pdf")
                pages = PdfReader(BytesIO(pdf.content)).pages
                text = " ".join(page.extract_text() for page in pages)
                for token in (result["prediction"], report["metadata"]["filename"], "Residual detail",
                              "Texture diversity", "Model comparison", "Verification steps", "EXIF"):
                    self.assertIn(token, text)
                self.assertNotIn(str(self.storage), text)
                self.assertEqual(self.client.get("/history/", headers=self.headers[1]).json(), [])
        self.assertEqual(self.client.get("/dashboard/", headers=self.headers[0]).json()["image_count"], initial + 2)

    def test_hidden_pixels_do_not_become_evidence(self):
        hidden = BytesIO()
        rgba = Image.new("RGBA", (80, 80), (32, 169, 225, 0))
        rgba.putpixel((0, 0), (1, 1, 1, 0))
        rgba.save(hidden, format="PNG")
        response = self.upload("clear.png", hidden.getvalue())
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["prediction"], "Inconclusive")
        self.assertEqual(data["report"]["metadata"]["alpha_background"], "white")
        self.assertTrue(data["report"]["metadata"]["uniform"])
        self.assertEqual(data["report"]["noise"]["max_noise"], 0)

    def test_summary_only_installation(self):
        # Isolated legacy schema with no report table, even during PostgreSQL tests.
        engine = create_engine("sqlite://")
        self.addCleanup(engine.dispose)
        Base.metadata.create_all(engine, tables=[User.__table__, Upload.__table__, DetectionResult.__table__])
        with Session(engine) as db:
            row = Upload(user_id=37, filename="old.png", file_type="image", file_path="old.png")
            db.add(row)
            db.flush()
            saved = service.save_detection_result(db, "Real", 0.84, "legacy", "image", upload_id=row.id)
            summary = get_detection_history(db, 37)[0]
            self.assertFalse(summary["report_available"])
            self.assertEqual(summary["confidence"], .84)
            with self.assertRaises(service.HTTPException) as context:
                service.get_report(db, 37, saved.id)
            self.assertEqual(context.exception.status_code, 404)
            ImageReport.__table__.create(db.connection(), checkfirst=True)
            self.assertEqual(get_detection_history(db, 37)[0], summary)

    def test_rollback_after_snapshot_failure(self):
        before = self.state()
        with patch.object(Session, "commit", side_effect=RuntimeError("write failed")):
            response = self.upload("report.png", image_bytes())
        self.assertEqual(response.status_code, 500)
        self.assertEqual(before, self.state())

    def test_missing_specialist_forces_review(self):
        with patch.object(service.image_pipeline, "specialists", ()):
            result = self.upload("tiny.png", image_bytes(size=(16, 8))).json()
        self.assertEqual(result["prediction"], "Inconclusive")
        self.assertEqual(result["report"]["decision"]["task"], "fallback")
        self.assertEqual(result["report"]["evidence"]["benchmarks"], [])

    def test_manual_review_survives_persistence(self):
        prediction = {"prediction": "real", "prediction_index": 1, "model": "test",
                      "architecture": "test", "device": "cpu", "confidence": 0.54,
                      "confidence_percent": 54.0, "confidence_label": "Low",
                      "scores": {"real": 0.54, "fake": 0.46}, "sensitivity_map": None}
        with patch.object(image_inference, "predict", return_value=prediction):
            result = self.upload("review.png", image_bytes()).json()
        self.assertTrue(result["report"]["decision"]["manual_review"])
        self.assertIsNone(result["report"]["jpeg"]["jpeg_artifact_score"])
        self.assertNotIn("sensitivity", result["report"]["visuals"]["files"])
        for row in (result, self.client.get("/history/", headers=self.headers[0]).json()[0],
                    self.client.get("/dashboard/", headers=self.headers[0]).json()["recent_detections"][0]):
            self.assertEqual((row["prediction"], row["confidence"]), ("Inconclusive", 0.54))

    def test_review_ownership_revision_reanalysis_and_revocation(self):
        from backend.evaluation.vision.review import adjudicate
        from backend.services import image_review
        first = self.upload("first.png", image_bytes()).json()
        did = first["detection_id"]
        url = f"/detect/image/{did}"
        h, other = self.headers
        correction = {"label":"generated","source":"Example","note":"Created locally"}
        for method, suffix in [("get","/feedback"),("put","/feedback"),("delete","/feedback"),
                               ("get","/report.json"),("post","/reanalyze")]:
            response = self.client.request(method, url+suffix, headers=other,
                **({"json":correction} if method=="put" else {}))
            self.assertEqual(response.status_code,404)
        self.assertEqual(self.client.put(url+"/feedback",headers=h,json={**correction,"state":"approved"}).status_code,422)
        f=self.client.put(url+"/feedback",headers=h,json=correction).json()
        self.assertFalse(f["consent"])
        with Session(self.engine) as db:
            uid=db.get(Upload,first["upload_id"]).user_id
            with self.assertRaises(ValueError):
                adjudicate(db,uid,did,f["revision"],True)
        opted=self.client.put(url+"/feedback",headers=h,json={**correction,"consent":True}).json()
        self.assertEqual(opted["state"],"pending")
        with Session(self.engine) as db:
            with self.assertRaises(ValueError):
                adjudicate(db,uid,did,f["revision"],True)
            adjudicate(db,uid,did,opted["revision"],True)
            db.commit()
        exported=self.client.get(url+"/report.json",headers=h).json()
        self.assertEqual(exported["feedback"]["state"],"approved")
        self.assertEqual(exported["report"],first["report"])
        self.assertNotIn("file_path",exported)
        rerun=self.client.post(url+"/reanalyze",headers=h).json()
        self.assertNotEqual(rerun["detection_id"],did)
        self.assertEqual(rerun["report"]["previous"]["detection_id"],did)
        self.assertTrue(rerun["report"]["previous"]["hash_checked"])
        self.assertEqual(rerun["report"]["reviewed_copy"]["label"],"generated")
        self.assertEqual(self.client.delete(url+"/feedback",headers=h).status_code,204)
        with Session(self.engine) as db:
            self.assertEqual(image_review.learning(db,uid,first["report"]["metadata"]["sha256"]),(None,None))
        Path(first["file_path"]).write_bytes(image_bytes(size=(65,65)))
        self.assertEqual(self.client.post(url+"/reanalyze",headers=h).status_code,409)
        Path(first["file_path"]).unlink()
        self.assertEqual(self.client.post(url+"/reanalyze",headers=h).status_code,410)
