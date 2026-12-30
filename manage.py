"""Local setup and foreground supervisor. Run with Python 3.11."""
import argparse
import os
from pathlib import Path
import shutil
import signal
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parent
PY = ROOT / (".venv/Scripts/python.exe" if os.name == "nt" else ".venv/bin/python")
WEB = ROOT / "frontend"


def run(*args, cwd=ROOT):
    print("+", *args, flush=True)
    subprocess.run(args, cwd=cwd, check=True)


def module(*args):
    run(PY, "-m", *args)


def npm():
    path = shutil.which("npm")
    if not path:
        raise SystemExit("Install Node.js with npm and reopen the terminal.")
    return path


def database():
    if not os.getenv("DATABASE_URL"):
        # Only create the documented default database, never a custom target.
        import psycopg
        with psycopg.connect(host="localhost", dbname="postgres", autocommit=True,
                             connect_timeout=8) as conn:
            if not conn.execute("SELECT 1 FROM pg_database WHERE datname='fake_detection_db'").fetchone():
                conn.execute("CREATE DATABASE fake_detection_db")
    module("backend.database.init_db")


def models(repair=False):
    os.environ.pop("HF_HUB_OFFLINE", None)
    run("git", "lfs", "pull")
    run("git", "lfs", "fsck")
    run("git", "diff", "--exit-code", "--quiet", "HEAD", "--",
        "backend/weights/image/active_model/model.safetensors",
        "backend/weights/image/deepfake_detector_v1/model.safetensors")
    module("scripts.model_files", "--repair" if repair else "--preflight")
    for installer in ("backend.evaluation.vision.install", "scripts.install_faces",
                      "backend.evaluation.text.install"):
        module(installer)
    module("scripts.model_files")
    # Warm exactly the audio and video resources the normal API uses.
    run(PY, "-c", "from backend.ai.audio.preprocessing import AudioPreprocessor; "
        "from backend.ai.audio.model_loader import audio_loader; "
        "from backend.ai.video.model_loader import video_loader; "
        "AudioPreprocessor(); audio_loader.load(); video_loader.load()")


def setup():
    free = shutil.disk_usage(ROOT).free / 2**30
    if free < 15:
        print(f"Only {free:.1f} GiB available. A new install may need 15–20 GiB.", flush=True)
    run(PY, "-c", "import sys; sys.exit(0 if sys.version_info[:2] == (3, 11) else 'Expected Python 3.11 in .venv')")
    for tool in ("git", "node", "ffmpeg"):
        if not shutil.which(tool):
            raise SystemExit(f"Install {tool} first. See README.md.")
    run("git", "lfs", "version")
    run(npm(), "--version")
    run("node", "-e", "if (+process.versions.node.split('.')[0] < 22) throw Error('Use Node.js 26')")
    module("pip", "install", "--upgrade", "pip")
    module("pip", "install", "-r", "requirements.txt")
    module("pip", "check")
    run(npm(), "ci", cwd=WEB)
    module("manage", "database")
    models()
    module("scripts.check_setup", "--load-text")


def stop(child):
    if os.name == "nt":
        if child.poll() is None:
            subprocess.run(["taskkill", "/PID", str(child.pid), "/T", "/F"], check=False)
        return
    try:
        os.killpg(child.pid, signal.SIGTERM)
        child.wait(timeout=10)
    except ProcessLookupError:
        pass
    except subprocess.TimeoutExpired:
        os.killpg(child.pid, signal.SIGKILL)
        child.wait()


def start(api, web, online):
    if not 1 <= api <= 65535 or not 1 <= web <= 65535:
        raise SystemExit("Choose ports between 1 and 65535.")
    if api == web:
        raise SystemExit("Choose different API and frontend ports.")
    for port in (api, web):
        with socket.socket() as sock:
            try:
                sock.bind(("127.0.0.1", port))
            except OSError as exc:
                raise SystemExit(f"Cannot bind port {port}. See docs/operations.md.") from exc
    if not (WEB / "node_modules/next/package.json").exists():
        raise SystemExit("Run setup first. Next.js is missing.")
    module("scripts.check_setup")
    if online:
        os.environ.pop("HF_HUB_OFFLINE", None)
    else:
        os.environ["HF_HUB_OFFLINE"] = "1"
    base = f"http://127.0.0.1:{api}"
    site = f"http://127.0.0.1:{web}"
    os.environ["NEXT_PUBLIC_API_URL"] = base
    children = []

    def interrupt(*_):
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, interrupt)
    try:
        for command, cwd in [
            ([PY, "-m", "uvicorn", "backend.app.main:app", "--host", "127.0.0.1",
              "--port", str(api)], ROOT),
            ([npm(), "run", "dev", "--", "--hostname", "127.0.0.1", "--port", str(web)], WEB),
        ]:
            children.append(subprocess.Popen(command, cwd=cwd, start_new_session=os.name != "nt",
                                             creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0))
        pending = [base + "/openapi.json", site + "/login"]
        deadline = time.monotonic() + 600
        while all(p.poll() is None for p in children):
            if pending:
                if time.monotonic() >= deadline:
                    raise SystemExit(f"Timed out waiting for {pending[0]}")
                try:
                    with urllib.request.urlopen(pending[0], timeout=3):
                        pending.pop(0)
                except (urllib.error.URLError, TimeoutError, ConnectionError):
                    pass
                if not pending:
                    print(f"Ready   {site}   {base}/docs   Ctrl+C stops both servers", flush=True)
            time.sleep(1)
        raise SystemExit("A server stopped. Check the log above.")
    except KeyboardInterrupt:
        print("Stopping local servers")
    finally:
        for child in reversed(children):
            stop(child)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["setup", "database", "models", "repair", "check", "start"])
    parser.add_argument("--api-port", type=int, default=8000)
    parser.add_argument("--web-port", type=int, default=3000, help="Use 3000 for browser API access")
    parser.add_argument("--online", action="store_true", help="Allow Hugging Face downloads on start")
    args = parser.parse_args()
    os.chdir(ROOT)
    os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
    if args.action == "setup" and not PY.exists():
        if sys.version_info[:2] != (3, 11):
            parser.error("Use Python 3.11 to create .venv")
        run(sys.executable, "-m", "venv", ".venv")
    if not PY.exists():
        parser.error("Run setup first.")
    if args.action == "setup":
        setup()
    elif args.action == "database":
        if Path(sys.prefix).resolve() != ROOT / ".venv":
            module("manage", "database")
        else:
            database()
    elif args.action in ("models", "repair"):
        models(args.action == "repair")
    elif args.action == "check":
        module("scripts.model_files")
        module("scripts.check_setup", "--load-text")
    else:
        start(args.api_port, args.web_port, args.online)


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as exc:
        sys.exit(f"Step failed ({exc.returncode}). Fix the error above and retry. See docs/operations.md.")
