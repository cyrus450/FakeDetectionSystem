"""Exercise a disposable CI database and the four analysis routes."""
import argparse
import io
import secrets
import subprocess
import tempfile
from pathlib import Path

import requests
from pypdf import PdfReader


SAMPLE = """The carpenter brought a map of the old library with him on Tuesday. He spread it across my desk and placed a chipped coffee mug on each corner. The room marked as a kitchen was now full of travel books. Someone had drawn the old sink in pencil, right under the shelf where we keep the local bus schedules. I took a photograph so the volunteers could compare the pipes with the marks on the floor.

We spent the next morning moving the shelves a little further apart. A visitor left a folded note inside a copy of the town directory. She had written down the names of three families who lived above the shop before the council moved in. One of the names belonged to a woman I had met at the market the previous Saturday. I put the note in a clean envelope and added it to the box marked OrchardLane."""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api-port", type=int, default=8000)
    args = parser.parse_args()
    with requests.Session() as session, tempfile.TemporaryDirectory() as tmp:
        session.trust_env = False

        def request(path, method="GET", **kwargs):
            r = session.request(method, f"http://127.0.0.1:{args.api_port}" + path, timeout=300, **kwargs)
            r.raise_for_status()
            print(method, path, r.status_code)
            return r

        account = dict(email=secrets.token_hex(10) + "@example.com", password=secrets.token_urlsafe(20))
        request("/auth/register", "POST", json=dict(name="CI Demo", **account))
        token = request("/auth/login", "POST", json=account).json()["access_token"]
        session.headers.update(Authorization="Bearer " + token)
        request("/auth/me")
        request("/docs")
        for kind, source, filename in [
            ("audio", "sine=frequency=340:duration=3", "test.wav"),
            ("video", "testsrc2=duration=3:size=320x240:rate=24", "test.mp4"),
        ]:
            path = Path(tmp) / filename
            subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", source, str(path)], check=True)
            request("/detect/" + kind, "POST", files={"file": (filename, path.read_bytes())})
        for kind in ("image", "text"):
            if kind == "image":
                path = Path("frontend/public/auth/portrait.webp")
                request("/detect/image", "POST", files={"file": (path.name, path.read_bytes())})
            else:
                request("/detect/text", "POST", data={"text": SAMPLE})
            row = next(item for item in request("/history/").json() if item["media_type"] == kind)
            prefix = f"/detect/{kind}/{row['detection_id']}/report."
            if not PdfReader(io.BytesIO(request(prefix + "pdf").content)).pages or not request(prefix + "json").json():
                raise ValueError("Empty report")
        if len(request("/history/").json()) != 4:
            raise ValueError("Expected four saved analyses")
        request("/dashboard/")
        request("/models/")


if __name__ == "__main__":
    main()
