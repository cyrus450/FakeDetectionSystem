"""Read embedded Content Credentials only. Never treat unsigned hints as proof."""

import hashlib
import json
import re
from pathlib import Path

from PIL import Image

ANCHORS = "62673a9e68e30f953eda65b4171e980ee111e1f12385989b1230fdfe787bfae8"
AI = "trainedAlgorithmicMedia"
EDIT = "compositeWithTrainedAlgorithmicMedia"


def clean(v):
    if isinstance(v, dict):
        v = v.get("name")
    if not isinstance(v, str):
        return ""
    return " ".join("".join(c if c.isprintable() else " " for c in v[:320]).split())[:180]


def hints(path):
    with Image.open(path) as im:
        exif = im.getexif()
        tags = {
            name: clean(exif.get(i))
            for i, name in [(271, "Make"), (272, "Camera"), (305, "Software"), (306, "Modified")]
        }
        keys = [
            k for k in ("workflow", "parameters", "prompt", "Dream", "XML:com.adobe.xmp") if k in im.info
        ]
        if keys:
            tags["Embedded fields"] = ", ".join(keys)
        if "Software" in im.info:
            tags["Export tool"] = clean(im.info["Software"])
        from .capture import camera_hints

        camera_hints(im, exif, tags)
        return {k: v for k, v in tags.items() if v}


def verified(result):
    codes = {s["code"] for s in result.get("success", [])}
    return (
        not result.get("failure")
        and {"claimSignature.validated", "signingCredential.trusted"} <= codes
        and bool(
            codes & {"assertion.dataHash.match", "assertion.bmffHash.match", "assertion.boxesHash.match"}
        )
    )


def chain(data):
    validation = data["validation_results"]
    active = validation["activeManifest"]
    diffs = [d["validationDeltas"] for d in validation.get("ingredientDeltas", [])]
    if (
        data.get("validation_state") != "Trusted"
        or data.get("validation_status")
        or not verified(active)
        or any(d.get("failure") for d in diffs)
    ):
        return {
            "status": "unverified",
            "note": "Embedded credentials failed integrity or trust checks. No source is confirmed.",
        }
    current = data["active_manifest"]
    seen = set()
    timeline = []
    while current:
        if current in seen or len(seen) >= 16:
            raise ValueError("Invalid lineage")
        seen.add(current)
        manifest = data["manifests"][current]
        sig = manifest["signature_info"]
        actions = []
        for a in manifest.get("assertions", []):
            if a["label"] not in ("c2pa.actions", "c2pa.actions.v2"):
                continue
            for step in a["data"]["actions"]:
                if step.get("action") == "c2pa.opened":
                    continue
                uri = step.get("digitalSourceType", "")
                kind = (
                    uri.rsplit("/", 1)[-1]
                    if re.fullmatch(r"https?://cv\.iptc\.org/newscodes/digitalsourcetype/[a-zA-Z]+", uri)
                    else ""
                )
                actions.append(
                    {
                        "action": clean(step["action"]),
                        "type": kind,
                        "description": clean(step.get("description")),
                        "signer": clean(sig.get("common_name")),
                        "issuer": clean(sig.get("issuer")),
                        "agent": clean(step.get("softwareAgent")),
                        "time": clean(sig.get("time")),
                        "algorithm": clean(sig.get("alg")),
                    }
                )
                if len(actions) > 32:
                    raise ValueError("Too many actions")
        timeline = actions + timeline
        parents = [i for i in manifest.get("ingredients", []) if i.get("relationship") == "parentOf"]
        current = None
        if len(parents) == 1 and parents[0].get("active_manifest"):
            parent = parents[0]
            if not verified(parent.get("validation_results", {}).get("activeManifest", {})) or parent.get(
                "validation_status"
            ):
                break
            current = parent["active_manifest"]
    created = next((a for a in timeline if a["action"] == "c2pa.created" and a["type"] == AI), None)
    edited = next(
        (
            a
            for a in timeline
            if a["type"] == EDIT and a["action"] in ("c2pa.created", "c2pa.edited", "c2pa.placed")
        ),
        None,
    )
    declaration = created or edited or {}
    return {
        "status": "trusted",
        "kind": "generated" if created else "edited" if edited else None,
        "composite": bool(edited and edited["action"] in ("c2pa.placed", "c2pa.created")),
        "issuer": declaration.get("issuer"),
        "signer": declaration.get("signer"),
        "agent": declaration.get("agent"),
        "timeline": timeline,
        "manifests": len(seen),
        "watermarks": [
            a["description"]
            for a in timeline
            if "watermark" in a["description"].lower() or "synthid" in a["description"].lower()
        ],
        "checks": sorted({s["code"] for s in active["success"]}),
        "notices": sorted({s["code"] for d in [active, *diffs] for s in d.get("informational", [])}),
        "note": "The C2PA signature, file binding and signing credential validated offline. Signed statements describe provenance. They cannot verify the scene or every timestamp.",
    }


def inspect_origin(path):
    out = {
        "timeline": [],
        "watermarks": [],
        "kind": None,
        "tags": {},
        "anchor_sha256": ANCHORS,
        "watermark_note": "Watermark entries are signed declarations. No proprietary watermark was independently decoded.",
    }
    try:
        out["tags"] = hints(path)
    except Exception:
        out["tags"] = {"Metadata": "Unreadable"}
    try:
        import c2pa

        pem = Path(__file__).with_name("trust.pem").read_bytes()
        if hashlib.sha256(pem).hexdigest() != ANCHORS:
            raise ValueError("Invalid trust store")
        settings = c2pa.Settings.from_dict(
            {
                "core": {"allowed_network_hosts": []},
                "trust": {"trust_anchors": pem.decode()},
                "verify": {"verify_trust": True, "remote_manifest_fetch": False, "ocsp_fetch": False},
            }
        )
        with c2pa.Context(settings) as ctx, c2pa.Reader(str(path), context=ctx) as reader:
            out.update(chain(json.loads(reader.json())))
    except Exception as exc:
        if "c2pa" in locals() and isinstance(exc, c2pa.C2paError.ManifestNotFound):
            out.update(
                status="absent",
                note="No embedded Content Credentials found. Exports and screenshots can lose credentials. Absence provides no evidence of camera capture.",
            )
        else:
            out.update(
                status="unavailable", note="Credentials could not be validated locally. Source unknown."
            )
    return out
