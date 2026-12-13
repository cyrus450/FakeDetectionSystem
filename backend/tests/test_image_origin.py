import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from PIL import Image, PngImagePlugin

from backend.ai.image.origin.policy import assess, dominant, policy
from backend.ai.image.origin.provenance import chain, inspect_origin
from backend.evaluation.vision.review import candidate


class OriginTests(unittest.TestCase):
    def test_unsigned_text_never_proves_origin(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "fake.png"
            tags = PngImagePlugin.PngInfo()
            tags.add_text("Software", "Google Generative AI")
            tags.add_text("prompt", "secret instructions")
            Image.new("RGB", (50, 50)).save(path, pnginfo=tags)
            result = inspect_origin(path)
            self.assertEqual(result["status"], "absent")
            self.assertIsNone(result["kind"])
            self.assertNotIn("secret instructions", str(result))

    def test_untrusted_and_unrelated_records_never_vote(self):
        valid = {
            "success": [
                {"code": k}
                for k in (
                    "claimSignature.validated",
                    "signingCredential.trusted",
                    "assertion.dataHash.match",
                )
            ]
        }
        action = {
            "action": "c2pa.created",
            "digitalSourceType": "http://cv.iptc.org/newscodes/digitalsourcetype/trainedAlgorithmicMedia",
        }
        parent = {
            "signature_info": {"issuer": "Example"},
            "assertions": [{"label": "c2pa.actions", "data": {"actions": [action]}}],
        }
        reference = {
            "active_manifest": "parent",
            "relationship": "componentOf",
            "validation_results": {"activeManifest": valid},
        }
        doc = {
            "validation_state": "Trusted",
            "active_manifest": "main",
            "validation_results": {"activeManifest": valid},
            "manifests": {"main": {"signature_info": {}, "ingredients": [reference]}, "parent": parent},
        }
        self.assertIsNone(chain(doc)["kind"])
        reference["relationship"] = "parentOf"
        self.assertEqual(chain(doc)["kind"], "generated")
        doc["validation_state"] = "Valid"
        self.assertEqual(chain(doc)["status"], "unverified")
        doc["validation_state"] = "Trusted"
        doc["validation_results"]["ingredientDeltas"] = [
            {"validationDeltas": {"failure": [{"code": "bad"}]}}
        ]
        self.assertEqual(chain(doc)["status"], "unverified")

    @unittest.skipUnless(os.getenv("IMAGE_CREDENTIAL_FIXTURE"), "Optional signed PNG")
    def test_credential_roundtrip_and_altered_pixels(self):
        path = Path(os.environ["IMAGE_CREDENTIAL_FIXTURE"])
        self.assertEqual(inspect_origin(path)["kind"], "generated")
        with tempfile.TemporaryDirectory() as tmp, Image.open(path) as im:
            raw = path.read_bytes()
            start = raw.index(b"caBX")
            length = int.from_bytes(raw[start - 4 : start], "big")
            tags = PngImagePlugin.PngInfo()
            tags.add(b"caBX", raw[start + 4 : start + 4 + length])
            target = Path(tmp) / "altered.png"
            im.putpixel((0, 0), 0)
            im.save(target, pnginfo=tags)
            self.assertIn(b"caBX", target.read_bytes())
            result = inspect_origin(target)
            self.assertIsNone(result["kind"])
            self.assertIn(result["status"], ["unverified", "unavailable"])

    def test_disagreement_and_dominant_subject(self):
        self.assertTrue(dominant([0.04, 0.3, 0.08]))
        self.assertFalse(dominant([0.22, 0.23]))
        r = dict(
            heights=[],
            swin=0.99,
            guard=0.01,
            tile_mean=0.8,
            features=[0.0] * 22,
            reference=0.97,
            generation=0.01,
        )
        self.assertTrue(assess(r, policy())["flags"])

    def test_calibration_requires_independent_samples(self):
        examples = [
            SimpleNamespace(
                sha256=f"{i:08x}" + ("a" * 56),
                policy_id=policy()["id"],
                score=0.55 if i % 8 < 4 else 0.45,
                label="generated" if i % 8 < 4 else "photograph",
            )
            for i in range(96)
        ]
        with self.assertRaises(ValueError):
            candidate([examples[0]] * 100)
        trained = candidate(examples + examples)
        self.assertEqual(trained["train"], 72)
        self.assertEqual(trained["holdout"], 24)
        self.assertTrue(trained["passed"])
        for row in examples:
            row.score = 1 - row.score
        self.assertFalse(candidate(examples)["passed"])

    def test_promote_withdraw_and_rollback(self):
        from sqlalchemy import create_engine
        from sqlalchemy.orm import Session
        from backend.database.base import Base
        from backend.evaluation.vision.review import promote
        from backend.services import image_review as svc

        engine = create_engine("sqlite://")
        self.addCleanup(engine.dispose)
        Base.metadata.create_all(engine)
        with Session(engine) as db:
            for i in range(96):
                db.add(
                    svc.Feedback(
                        detection_id=i + 1,
                        user_id=1,
                        revision=str(i),
                        sha256=f"{i:08x}" + "b" * 56,
                        label="generated" if i % 8 < 4 else "photograph",
                        source="",
                        note="",
                        consent=True,
                        state="approved",
                        policy_id=policy()["id"],
                        updated="test",
                        score=0.55 if i % 8 < 4 else 0.45,
                    )
                )
            db.flush()
            rows = svc.approved(db, 1)
            version = svc.Calibration(user_id=1, snapshot=svc.fingerprint(rows), data=candidate(rows))
            db.add(version)
            db.flush()
            key = rows[0].sha256
            self.assertIsNone(svc.learning(db, 1, key)[0])
            with self.assertRaises(ValueError):
                promote(db, 2, version.id)
            promote(db, 1, version.id)
            db.commit()
            self.assertEqual(svc.learning(db, 1, key)[0]["id"], version.id)
            self.assertEqual(svc.learning(db, 2, key), (None, None))
            svc.disable(db, 1)
            db.commit()
            self.assertIsNone(svc.learning(db, 1, key)[0])
            promote(db, 1, version.id)
            db.commit()
            rows[0].consent = False
            db.commit()
            self.assertEqual(svc.learning(db, 1, key), (None, None))
            with self.assertRaises(ValueError):
                promote(db, 1, version.id)
