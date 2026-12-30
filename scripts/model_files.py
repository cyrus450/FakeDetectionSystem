"""Verify installer-managed files without touching user-trained models."""
import argparse
import hashlib
import json
from pathlib import Path
from uuid import uuid4

from scripts.install_faces import DIRECTORY, DIGESTS


def inspect(files, *, repair=False, allow_missing=False):
    errors = []
    for path, digest in files.items():
        if not path.exists():
            if not allow_missing:
                errors.append(f"Missing {path}")
            continue
        with path.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() == digest:
                continue
        if repair and not path.is_symlink():
            backup = path.with_name(path.name + ".backup-" + uuid4().hex)
            path.rename(backup)
            print("Saved mismatched file as", backup)
        else:
            errors.append(f"Unexpected contents in {path}")
    if errors:
        raise ValueError("\n".join(errors))


def main():
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--preflight", action="store_true")
    mode.add_argument("--repair", action="store_true")
    args = parser.parse_args()
    manifest = json.loads(Path(__file__).with_name("model-files.json").read_text())
    files = {Path("backend/weights") / key: value for key, value in manifest.items()}
    files.update({DIRECTORY / key: value for key, value in DIGESTS.items()})
    try:
        inspect(files, repair=args.repair, allow_missing=args.preflight or args.repair)
    except ValueError as exc:
        raise SystemExit(f"{exc}\nCheck your files before running manage.py repair.") from exc
    print("Model file preflight complete" if args.preflight or args.repair else f"Verified {len(files)} files")


if __name__ == "__main__":
    main()
