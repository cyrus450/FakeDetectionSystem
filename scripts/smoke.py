"""Exercise a disposable CI database and the four analysis routes."""
import io
import secrets
import subprocess
import tempfile
from pathlib import Path

import requests
from pypdf import PdfReader


def main():
    with requests.Session() as session, tempfile.TemporaryDirectory() as tmp:
        def request(path, method="GET", **kwargs):
            r = session.request(method, "http://127.0.0.1:8000" + path, timeout=300, **kwargs)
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
                request("/detect/text", "POST", data={"text": Path("README.md").read_text(encoding="utf8")[200:1900]})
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
