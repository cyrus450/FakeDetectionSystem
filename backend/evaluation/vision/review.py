"""Local-only reviewer. Never train directly on unverified votes or raw uploads."""

import argparse
import json

from sqlalchemy import select

from backend.ai.image.origin.policy import linear, logit, policy
from backend.database.session import SessionLocal
from backend.models.user import User  # noqa: F401 - register users before resolving foreign keys
from backend.services import image_review as svc


def adjudicate(db, uid, did, revision, approve):
    row = svc.current(db, uid, did)
    if not row or revision != row.revision:
        raise ValueError("Feedback changed. Check the current revision.")
    if approve and (row.label == "unsure" or not row.consent):
        raise ValueError("Only explicit opt-ins with a label are eligible")
    if approve:
        _, upload = svc.owned(db, uid, did)
        payload = svc.prior(db, did)
        if svc.digest(svc.original(upload), payload) != row.sha256:
            raise ValueError("Original changed")
        if (
            payload
            and payload["report"].get("origin", {}).get("kind")
            and row.label in ("photograph", "conventional")
        ):
            raise ValueError("Conflicts with trusted signed declaration")
    svc.disable(db, uid)
    row.state = "approved" if approve else "rejected"
    db.flush()


def candidate(rows):
    from .train import fit, stats

    cfg = policy()
    by_key = {}
    for f in rows:
        if (
            f.policy_id != cfg["id"]
            or f.score is None
            or f.label not in ("generated", "facial_edit", "conventional", "photograph")
        ):
            continue
        if f.sha256 in by_key and by_key[f.sha256].label != f.label:
            raise ValueError("Resolve conflicting duplicate labels")
        by_key[f.sha256] = f
    train, test = [], []
    for key, f in sorted(by_key.items()):
        (test if int(key[:8], 16) % 4 == 0 else train).append(
            (f.score, int(f.label not in ("photograph", "conventional")))
        )
    for group, n in ((train, 30), (test, 10)):
        if any(sum(y == v for x, y in group) < n for v in (0, 1)):
            raise ValueError(
                "Need 30 unique examples per class for training and 10 per class in the stable hash holdout"
            )
    model = fit([[logit(x)] for x, y in train], [y for x, y in train], 0.25)
    before = stats([y for x, y in test], [x for x, y in test])
    after = stats([y for x, y in test], [linear([logit(x)], model) for x, y in test])
    passed = bool(
        model["weights"][0] > 0
        and after["brier"] < before["brier"]
        and all(after[k] >= before[k] for k in ("specificity", "recall", "accuracy"))
    )
    return dict(
        policy_id=cfg["id"],
        model=model,
        before=before,
        after=after,
        passed=passed,
        train=len(train),
        holdout=len(test),
    )


def promote(db, uid, number):
    model = db.get(svc.Calibration, number)
    if (
        not model
        or model.user_id != uid
        or not model.data["passed"]
        or model.data["policy_id"] != policy()["id"]
        or model.snapshot != svc.fingerprint(svc.approved(db, uid))
    ):
        raise ValueError("Candidate absent, stale or failed validation")
    svc.disable(db, uid)
    model.active = True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["list", "approve", "reject", "train", "promote", "rollback"])
    parser.add_argument("--user", type=int, required=True)
    parser.add_argument("--id", type=int)
    parser.add_argument("--revision")
    a = parser.parse_args()
    with SessionLocal.begin() as db:
        svc.tables(db)
        if a.action == "list":
            for f in db.scalars(select(svc.Feedback).where(svc.Feedback.user_id == a.user)):
                print(json.dumps(dict(id=f.detection_id, sha=f.sha256, **svc.serialize(f))))
            for m in db.scalars(select(svc.Calibration).where(svc.Calibration.user_id == a.user)):
                print(json.dumps(dict(version=m.id, active=m.active, **m.data)))
        elif a.action in ("approve", "reject"):
            adjudicate(db, a.user, a.id, a.revision, a.action == "approve")
        elif a.action == "train":
            rows = svc.approved(db, a.user)
            data = candidate(rows)
            model = svc.Calibration(user_id=a.user, data=data, snapshot=svc.fingerprint(rows))
            db.add(model)
            db.flush()
            print(json.dumps(dict(version=model.id, **data)))
        elif a.action == "promote":
            promote(db, a.user, a.id)
        else:
            svc.disable(db, a.user)


if __name__ == "__main__":
    main()
